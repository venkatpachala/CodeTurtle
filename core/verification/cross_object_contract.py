"""Replay a bounded fresh-object registration and consumption contract.

Only complete authenticated source reaches the independent verifier. AST
relationships here identify one direct invocation, not arbitrary dispatch.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass

from core.domain.finding_verification import FindingDecision
from core.domain.observations import SourceCitation, SourceObservation
from core.intelligence.conditional_path import analyze_path
from core.verification.constructor_consumer_contract import _code


RULE_ID = 'python-cross-object-contract-v1'


@dataclass(frozen=True)
class CrossObjectPath:
    path: tuple[str, str, str, str]
    operations: tuple[ast.FunctionDef, ast.FunctionDef, ast.FunctionDef, ast.FunctionDef]
    origin: ast.Assign
    contract: str
    value: bool | int | str | None
    storage: str


def _body(node):
    return node.body[1:] if ast.get_docstring(node) is not None else node.body


def _method_map(cls, *, initializer_allowed=False):
    if cls.bases or cls.keywords or cls.decorator_list or getattr(cls, 'type_params', ()):
        raise ValueError('unsupported class construction')
    methods = {}
    for method in _body(cls):
        if (not isinstance(method, ast.FunctionDef) or method.name in methods
                or (method.name.startswith('__') and not (initializer_allowed and method.name == '__init__'))):
            raise ValueError('unsupported class body')
        args = method.args
        if (method.decorator_list or method.returns or getattr(method, 'type_params', ())
                or args.defaults or args.posonlyargs or args.kwonlyargs or args.vararg or args.kwarg
                or any(arg.annotation for arg in args.args)):
            raise ValueError('unsupported method signature')
        for node in ast.walk(method):
            name = node.arg if isinstance(node, ast.arg) else node.id if isinstance(node, ast.Name) else ''
            if name.startswith('__') and not name.endswith('__'):
                raise ValueError('class-private name mangling is outside the supported domain')
        methods[method.name] = method
    return methods


def _name(node, expected):
    return isinstance(node, ast.Name) and node.id == expected


def _field(node, receiver):
    if (not isinstance(node, ast.Attribute) or not _name(node.value, receiver)
            or node.attr.startswith('__')):
        raise ValueError('ordinary receiver field required')
    return node.attr


def _method_call(node, receiver):
    if not isinstance(node, ast.Call):
        raise ValueError('direct receiver call required')
    return _field(node.func, receiver)


def _scalar(node):
    # ast.literal_eval cannot invoke source code. Check exactly the declared
    # scalar types, including separating False from zero, before path replay.
    value = ast.literal_eval(node)
    if (type(value) not in {bool, int, str, type(None)}
            or (type(value) is int and abs(value) > 1_000_000)
            or (type(value) is str and len(value) > 256)):
        raise ValueError('constructor value outside scalar domain')
    return value


def _assignment(node):
    if not isinstance(node, ast.Assign) or len(node.targets) != 1:
        raise ValueError('one exact assignment required')
    return node.targets[0], node.value


def _resolve(source, initializer, entry):
    owner_name, member = initializer.split('.')
    entry_owner, entry_name = entry.split('.')
    if owner_name != entry_owner or member != '__init__' or entry_name.startswith('__') or len(source) > 64_000:
        raise ValueError('unsupported producer identity')
    tree = ast.parse(source)
    if sum(1 for _ in ast.walk(tree)) > 5000:
        raise ValueError('syntax node limit')
    # Validate compiler-level scoping and signature constraints without
    # executing the produced bytecode.
    compile(tree, '<pinned cross-object source>', 'exec', dont_inherit=True)
    classes = {node.name: node for node in _body(tree) if isinstance(node, ast.ClassDef)}
    if len(classes) != 2 or len(_body(tree)) != 2:
        raise ValueError('two unique inert local class declarations required')
    owner = classes[owner_name]
    producer_methods = _method_map(owner, initializer_allowed=True)
    init, start = producer_methods[member], producer_methods[entry_name]
    init_receiver, = init.args.args
    start_receiver, = start.args.args
    origin, = _body(init)
    target, value = _assignment(origin)
    field = _field(target, init_receiver.arg)
    if field in producer_methods:
        raise ValueError('constructor field shadows a method')

    construct, register, consume = _body(start)
    alias, creation = _assignment(construct)
    if (not isinstance(alias, ast.Name) or alias.id == start_receiver.arg
            or not isinstance(creation, ast.Call) or creation.args or creation.keywords
            or not isinstance(creation.func, ast.Name)
            or creation.func.id.startswith('__')
            or creation.func.id in {alias.id, start_receiver.arg, owner_name}):
        raise ValueError('explicit fresh local receiving object required')
    receiver_name = creation.func.id
    receiver_methods = _method_map(classes[receiver_name])

    if not isinstance(register, ast.Expr) or not isinstance(consume, ast.Return):
        raise ValueError('registration must precede the returned consumption')
    add, read = register.value, consume.value
    add_name = _method_call(add, alias.id)
    read_name = _method_call(read, alias.id)
    if add_name == read_name or read.args or read.keywords:
        raise ValueError('distinct exact registration and consumption required')
    add_method, read_method = receiver_methods[add_name], receiver_methods[read_name]
    add_receiver, parameter = add_method.args.args
    _, = read_method.args.args
    if len(add.args) == 1 and not add.keywords:
        forwarded = add.args[0]
    elif not add.args and len(add.keywords) == 1 and add.keywords[0].arg == parameter.arg:
        forwarded = add.keywords[0].value
    else:
        raise ValueError('registration argument does not bind its parameter')
    if _field(forwarded, start_receiver.arg) != field:
        raise ValueError('changed origin does not reach registration')
    write, = _body(add_method)
    destination, argument = _assignment(write)
    storage = _field(destination, add_receiver.arg)
    if storage in receiver_methods or not _name(argument, parameter.arg):
        raise ValueError('registration does not store the forwarded argument')

    return CrossObjectPath(
        (initializer, entry, f'{receiver_name}.{add_name}', f'{receiver_name}.{read_name}'),
        (init, start, add_method, read_method), origin, ast.get_docstring(owner) or '',
        _scalar(value), storage,
    )


def cross_object_path(source: str, initializer: str, entry: str) -> CrossObjectPath | None:
    """Recognize one exact local path for source acquisition or replay."""
    try:
        return _resolve(source, initializer, entry)
    except (AttributeError, KeyError, RecursionError, SyntaxError, TypeError, ValueError):
        return None


def _trigger_matches(trigger, initializer, entry):
    owner = initializer.split('.')[0]
    prefix = f'Construct {owner}(); call '
    if not trigger.startswith(prefix):
        return False
    call = ast.parse(trigger[len(prefix):].removesuffix('.'), mode='eval').body
    return (isinstance(call, ast.Call) and not call.args and not call.keywords
            and isinstance(call.func, ast.Attribute) and isinstance(call.func.value, ast.Name)
            and call.func.attr == entry.split('.')[-1])


def verify_cross_object(candidate, observations):
    """Prove a specific return transition from one changed scalar origin."""
    try:
        path = tuple(candidate.execution_path)
        if len(path) != 4 or path[0] != candidate.symbol:
            return None
        if not _trigger_matches(candidate.violating_condition, path[0], path[1]):
            return None
        pair = {}
        for side in ('base', 'head'):
            complete = {o.id: o for o in observations if o.path == candidate.file and o.revision_side == side
                        and o.status == 'success' and o.scope == 'file' and o.start_line == 1}
            if len(complete) != 1:
                return None
            pair[side] = SourceObservation.model_validate(next(iter(complete.values())))
        if pair['base'].snapshot_id != pair['head'].snapshot_id:
            return None
        contract = f'Compatibility contract: {candidate.violating_condition} returns {candidate.expected}.'
        if candidate.invariant != contract:
            return None

        untouched, citations = {}, []
        for side, observation in pair.items():
            flow = cross_object_path(observation.text, path[0], path[1])
            if flow is None or flow.path != path or flow.contract != contract:
                return None
            origin = flow.origin
            if (origin.lineno != origin.end_lineno or ast.get_source_segment(observation.text, origin)
                    != _code(observation, origin).strip()):
                return None
            if side == 'head' and (candidate.start_line != origin.lineno
                                    or candidate.existing_code != _code(observation, origin)):
                return None
            lines = observation.text.splitlines()
            untouched[side] = lines[:origin.lineno - 1] + lines[origin.end_lineno:]
            operation = flow.operations[-1]
            behavior = analyze_path(operation, {}, receiver_name=operation.args.args[0].arg,
                                    receiver_state={flow.storage: flow.value})
            expected = candidate.expected if side == 'base' else candidate.actual
            if (behavior['outcome'] != {'kind': 'return_value', 'value': expected}
                    or not behavior['receiver_assumptions']):
                return None
            for node in (origin, *flow.operations[1:]):
                citations.append(SourceCitation(observation_id=observation.id, start_line=node.lineno,
                    end_line=node.end_lineno, quote=_code(observation, node)))
        if untouched['base'] != untouched['head'] or candidate.expected == candidate.actual:
            return None
        return FindingDecision(verdict='supported', checked_trigger=candidate.violating_condition,
            rationale='The unchanged compatibility contract and paired source establish different returns for a fresh producer and registry.',
            path_analysis='The producer constructs a local receiving object, forwards its changed field to a single registration write, and returns the subsequent bounded consumer result.',
            supporting_citations=tuple(citations), counter_citations=(), missing_evidence=())
    except (AttributeError, RecursionError, SyntaxError, TypeError, ValueError):
        return None
