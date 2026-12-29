"""Independent source rule for a literal default forwarded by a direct import."""
import ast
from io import BytesIO
import sys
import tokenize

from core.domain.finding_verification import FindingDecision
from core.domain.observations import SourceCitation
from core.intelligence.behavior import compare_invocation
from core.intelligence.call_binding import _arrange
from core.intelligence.conditional_path import analyze_path
from core.repository_knowledge.python_index import explicit_import
from core.review.context_selection import _call_name

RULE_ID = 'python-default-consumer-contract-v1'


def target_path(candidate):
    """Identify the supported top-level module form without consulting claim prose."""
    execution = candidate.execution_path
    if len(execution) != 2 or not candidate.symbol.isidentifier() or execution[0] != candidate.symbol:
        return None
    module, separator, name = execution[1].partition('.')
    if not separator or not module.isidentifier() or not name.isidentifier():
        return None
    return f'{module}.py'


def _body(operation):
    return operation.body[1:] if ast.get_docstring(operation, clean=False) is not None else operation.body


def _guarded_returns(body, parameter):
    """Admit a single absence check and two explicit, effect-free return paths."""
    if not body or not isinstance(body[0], ast.If):
        return False
    guard = body[0]
    test = guard.test
    if not (isinstance(test, ast.Compare) and isinstance(test.left, ast.Name)
            and test.left.id == parameter and len(test.ops) == 1
            and isinstance(test.ops[0], (ast.Is, ast.IsNot))
            and isinstance(test.comparators[0], ast.Constant) and test.comparators[0].value is None):
        return False
    if guard.orelse and len(body) != 1:
        return False
    for branch in (guard.body, guard.orelse or body[1:]):
        if len(branch) != 1 or not isinstance(branch[0], ast.Return):
            return False
        for node in ast.walk(branch[0]):
            if isinstance(node, ast.Name):
                if node.id != parameter:
                    return False
            elif not isinstance(node, (ast.Return, ast.Load, ast.Constant, ast.BinOp, ast.UnaryOp,
                                       ast.Add, ast.Sub, ast.Mult, ast.Not, ast.USub)):
                return False
    return True


def _direct_operation(text, symbol, *, origin=False):
    if len(text) > 4000:
        return None
    encoding, _ = tokenize.detect_encoding(BytesIO(text.encode('utf-8')).readline)
    if encoding != 'utf-8':
        return None
    # Parsing alone accepts constructs rejected by Python's compiler.
    compile(text, '<snapshot source>', 'exec', dont_inherit=True)
    tree = ast.parse(text)
    module_body = _body(tree)
    if origin:
        # An additional imported name may fail before the caller is defined.
        if (len(module_body) != 2 or not isinstance(module_body[0], ast.ImportFrom)
                or module_body[0].level or len(module_body[0].names) != 1):
            return None
    elif len(module_body) != 1:
        return None
    operation = module_body[-1]
    if not isinstance(operation, ast.FunctionDef) or operation.name != symbol or operation.decorator_list:
        return None
    args = operation.args
    parameters = [*args.posonlyargs, *args.args]
    body = _body(operation)
    if (len(parameters) != 1 or parameters[0].annotation or operation.returns or getattr(operation, 'type_params', ())
            or args.kwonlyargs or args.vararg or args.kwarg or len(args.defaults) != int(origin)):
        return None
    if not origin and _guarded_returns(body, parameters[0].arg):
        return tree, operation, None
    if len(body) != 1 or not isinstance(body[0], ast.Return):
        return None
    if origin and (not isinstance(args.defaults[0], ast.Constant)
                   or not isinstance(body[0].value, ast.Call)):
        return None
    return tree, operation, body[0].value


def _complete(observations, path, side):
    matches = {o.id: o for o in observations if o.path == path and o.revision_side == side
               and o.start_line == 1 and o.status == 'success' and o.scope == 'file'}
    return next(iter(matches.values())) if len(matches) == 1 else None


def compare_default_consumer(observations, path, symbol, consumer_path, consumer):
    """Compare two modeled calls after validating their exact operations and bindings."""
    if consumer_path == path or '/' in consumer_path or not consumer_path.endswith('.py'):
        return None
    module = consumer_path.removesuffix('.py')
    if module in sys.stdlib_module_names or module in sys.builtin_module_names:
        return None
    try:
        origin = {side: _complete(observations, path, side) for side in ('base', 'head')}
        downstream = {side: _complete(observations, consumer_path, side) for side in ('base', 'head')}
        if not all((*origin.values(), *downstream.values())):
            return None
        if len({o.snapshot_id for o in (*origin.values(), *downstream.values())}) != 1:
            return None
        if downstream['base'].file_sha256 != downstream['head'].file_sha256:
            return None
        if downstream['base'].text != downstream['head'].text:
            return None
        target = _direct_operation(downstream['head'].text, consumer)
        if target is None:
            return None
        _, callee, _ = target
        facts = {}
        shapes = {}
        for side in ('base', 'head'):
            selected = _direct_operation(origin[side].text, symbol, origin=True)
            if selected is None:
                return None
            tree, operation, call = selected
            if explicit_import(tree, path, _call_name(call.func), operation) != (module, consumer):
                return None
            parameter = (operation.args.posonlyargs + operation.args.args)[0].arg
            shape = _arrange(callee.args, call)
            if any(not isinstance(argument, ast.Name) or argument.id != parameter
                   for argument in shape.expressions.values()):
                return None
            default = operation.args.defaults[0]
            inputs = {name: default.value for name in shape.expressions}
            if isinstance(_body(callee)[0], ast.If):
                outcome = analyze_path(callee, inputs)['outcome']
            else:
                transition = compare_invocation(downstream[side].text, downstream[side].text, consumer, inputs)
                outcome = transition['base'] if transition else None
            if outcome is None or outcome['kind'] != 'return_value':
                return None
            facts[side] = dict(outcome=outcome, contract=ast.get_docstring(operation),
                              origin=origin[side], downstream=downstream[side], line=default.lineno,
                              contract_range=(operation.body[0].lineno, operation.body[0].end_lineno),
                              consumer_range=(callee.lineno, callee.end_lineno),
                              default=ast.dump(default))
            # Compare structure apart from the default and the independently checked contract.
            operation.args.defaults = []
            operation.body = _body(operation)
            shapes[side] = (ast.dump(tree), operation.lineno == default.lineno)
        if shapes['base'] != shapes['head'] or not shapes['head'][1]:
            return None
        if facts['base']['default'] == facts['head']['default']:
            return None
        return facts
    except (SyntaxError, TypeError, ValueError, RecursionError):
        return None


def verify_default_consumer(candidate, observations):
    path = target_path(candidate)
    if path is None or candidate.violating_condition != f'{candidate.symbol}()':
        return None
    facts = compare_default_consumer(observations, candidate.file, candidate.symbol,
                                     path, candidate.execution_path[1].split('.')[1])
    if facts is None:
        return None
    requirement = f'Compatibility contract: {candidate.symbol}() returns {candidate.expected}.'
    if candidate.invariant != requirement or any(row['contract'] != requirement for row in facts.values()):
        return None
    expected = {'kind': 'return_value', 'value': candidate.expected}
    actual = {'kind': 'return_value', 'value': candidate.actual}
    if expected == actual or facts['base']['outcome'] != expected or facts['head']['outcome'] != actual:
        return None
    head = facts['head']
    if candidate.start_line != head['line'] or candidate.existing_code != head['origin'].text.splitlines()[head['line'] - 1]:
        return None
    citations = []
    for side in ('base', 'head'):
        row = facts[side]
        first, last = row['consumer_range']
        for observation, start, end in ((row['origin'], row['line'], row['line']),
                                        (row['origin'], *row['contract_range']),
                                        (row['downstream'], first, last)):
            citations.append(SourceCitation(observation_id=observation.id, start_line=start, end_line=end,
                quote='\n'.join(observation.text.splitlines()[start-1:end])))
    return FindingDecision(verdict='supported', checked_trigger=candidate.violating_condition,
        rationale='An unchanged compatibility contract and consumer establish a different return value when the caller omits the argument.',
        path_analysis='Bounded replay of the pinned direct import, literal default and downstream expression for this invocation.',
        supporting_citations=tuple(citations), counter_citations=(), missing_evidence=())
