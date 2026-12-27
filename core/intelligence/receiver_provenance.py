"""Bounded constructor provenance from complete authenticated source records."""
import ast
import json
import re

from core.intelligence.call_binding import BindingUnsupported, bind_invocation, select_callable
from core.intelligence.conditional_path import analyze_path


def _literal(node):
    if sum(1 for _ in ast.walk(node)) > 100:
        raise ValueError('initializer limit')
    value = ast.literal_eval(node)
    encoded = json.dumps(value, allow_nan=False)
    if len(encoded) > 2000:
        raise ValueError('initializer limit')
    return value


def _trigger(trigger, symbol):
    prefix = 'Under the recorded receiver and dispatch assumptions ('
    proposed_state = None
    if trigger.startswith(prefix):
        encoded, separator, trigger = trigger[len(prefix):].partition('), ')
        proposed_state = json.loads(encoded)
        if not separator:
            raise ValueError('invalid conditional trigger')
    match = re.fullmatch(r'Construct ([A-Za-z_]\w*)\(\); call (.+?)\.?', trigger)
    if match is None or match[1] != symbol.split('.')[0]:
        raise ValueError('explicit constructor invocation required')
    call = ast.parse(match[2], mode='eval').body
    if not isinstance(call, ast.Call):
        raise ValueError('direct method call required')
    return call, trigger, proposed_state


def resolve_receiver(observation, symbol, trigger):
    """A static relationship for a fresh no-argument object, never arbitrary state."""
    if observation.status != 'success' or observation.scope != 'file':
        raise ValueError('complete directional source required')
    call, raw_trigger, proposed_state = _trigger(trigger, symbol)
    source = observation.text
    if len(source) > 64000:
        raise ValueError('source limit')
    tree = ast.parse(source)
    owner_name, method = symbol.split('.')
    classes = [node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == owner_name]
    if len(classes) != 1 or sum(isinstance(n, ast.ClassDef) for n in tree.body) != 1 or any(not isinstance(n, ast.ClassDef) and not (
            isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant) and type(n.value.value) is str)
            for n in tree.body):
        raise ValueError('module effects or ambiguous declaration')
    owner = classes[0]
    if owner.bases or owner.keywords or owner.decorator_list:
        raise ValueError('dynamic class construction')
    methods = [n for n in owner.body if isinstance(n, ast.FunctionDef)]
    if any(not isinstance(n, ast.FunctionDef) and not (isinstance(n, ast.Expr)
           and isinstance(n.value, ast.Constant) and type(n.value.value) is str) for n in owner.body):
        raise ValueError('class effects or descriptors')
    if any(n.decorator_list or n.returns is not None or any(a.annotation is not None for a in
           [*n.args.posonlyargs, *n.args.args, *n.args.kwonlyargs]) for n in methods):
        raise ValueError('decorator or annotation effects')
    for function in methods:
        for default in [*function.args.defaults, *(v for v in function.args.kw_defaults if v is not None)]:
            _literal(default)
    if any(n.name.startswith('__') and n.name not in {'__init__'} for n in methods):
        raise ValueError('custom object protocol')
    initializers = [n for n in methods if n.name == '__init__']
    if len(initializers) != 1:
        raise ValueError('unique constructor required')
    init = initializers[0]
    args = init.args
    if (len(args.args) != 1 or args.posonlyargs or args.kwonlyargs or args.defaults
            or args.vararg or args.kwarg):
        raise ValueError('no-argument constructor required')
    receiver = args.args[0].arg
    state, origins = {}, []
    for node in init.body:
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and type(node.value.value) is str:
            continue
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            raise ValueError('constructor effects')
        target = node.targets[0]
        if (not isinstance(target, ast.Attribute) or not isinstance(target.value, ast.Name)
                or target.value.id != receiver or target.attr.startswith('__')):
            raise ValueError('constructor assignment unsupported')
        state[target.attr] = _literal(node.value)
        origins.append({'attribute': target.attr, 'line': node.lineno, 'end_line': node.end_lineno})
    if proposed_state is not None and (type(proposed_state) is not dict
            or proposed_state.get(observation.revision_side) != state):
        raise ValueError('recorded receiver assumptions conflict with constructor')
    # Every other method must preserve state. Reachable calls are rejected by path analysis.
    for function in methods:
        if function is init:
            continue
        for node in ast.walk(function):
            if isinstance(node, (ast.Delete, ast.AugAssign, ast.NamedExpr)):
                raise ValueError('runtime state mutation')
            if isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Store):
                raise ValueError('runtime state mutation')
    selected = select_callable(source, symbol)
    binding = bind_invocation(selected, call)
    path = analyze_path(selected.node, binding.values, receiver_name=binding.receiver, receiver_state=state)
    if path['status'] != 'evaluated':
        raise ValueError(path['reason'])
    return {'status': 'confirmed_static_relationship', 'scope': 'fresh_explicit_constructor',
            'class': owner_name, 'symbol': symbol, 'path': observation.path,
            'observation_id': observation.id, 'revision_sha': observation.revision_sha,
            'constructor_range': [init.lineno, init.end_lineno], 'attribute_origins': origins,
            'receiver_state': state, 'operation_range': [selected.node.lineno, selected.node.end_lineno],
            'outcome': path['outcome'], 'trace': path['trace'], 'trigger': raw_trigger,
            'contract': ast.get_docstring(owner) or '', 'remaining_uncertainty': []}


def method_comparison(observations, path, symbol, trigger):
    try:
        pair = {side: next(o for o in observations if o.path == path and o.revision_side == side)
                for side in ('base', 'head')}
        if pair['base'].snapshot_id != pair['head'].snapshot_id:
            raise ValueError('source snapshot mismatch')
        return {'status': 'evaluated', **{side: resolve_receiver(pair[side], symbol, trigger)
                                        for side in ('base', 'head')}}
    except (ValueError, SyntaxError, TypeError, StopIteration, RecursionError, BindingUnsupported):
        return {'status': 'unsupported', 'reason': 'receiver_provenance_unestablished'}


def receiver_leads(observations, *, view, max_leads=32):
    """Locate constructor/fixture relationships without asserting runtime values."""
    from pathlib import PurePosixPath

    parsed = {}
    for observation in observations:
        if (observation.path.endswith('.py') and observation.status == 'success'
                and observation.scope == 'file' and len(observation.text) <= 64000
                and view.authenticate(observation, (observation.path,))):
            try:
                parsed[(observation.revision_side, observation.path)] = (observation, ast.parse(observation.text))
            except (SyntaxError, ValueError, RecursionError):
                continue
    classes = {}
    for (side, path), (_, tree) in parsed.items():
        module = str(PurePosixPath(path).with_suffix('')).replace('/', '.')
        if module.endswith('.__init__'):
            module = module[:-9]
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                classes.setdefault((side, module, node.name), []).append((path, node))
    leads = []
    for (side, path), (observation, tree) in parsed.items():
        module = str(PurePosixPath(path).with_suffix('')).replace('/', '.')
        aliases = {}
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                aliases.setdefault(node.name, []).extend(classes.get((side, module, node.name), ()))
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                for alias in node.names:
                    aliases.setdefault(alias.asname or alias.name, []).extend(
                        classes.get((side, node.module, alias.name), ()))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Assign) or len(node.targets) != 1 or not isinstance(node.value, ast.Call):
                continue
            call = node.value
            if not isinstance(call.func, ast.Name):
                continue
            targets = aliases.get(call.func.id, ())
            if not targets:
                continue
            assigned = node.targets[0]
            if not isinstance(assigned, (ast.Name, ast.Attribute)):
                continue
            # Reassignments and injection keep the relationship ambiguous.
            spelling = ast.unparse(assigned)
            writes = sum(isinstance(n, ast.Assign) and any(ast.unparse(t) == spelling for t in n.targets)
                         for n in ast.walk(tree))
            status = 'source_supported_possibility' if len(targets) == writes == 1 else 'ambiguous'
            for definition_path, owner in targets:
                leads.append({'status': status, 'receiver_expression': spelling,
                    'candidate_class': owner.name, 'definition_path': definition_path,
                    'definition_range': [owner.lineno, owner.end_lineno], 'assignment_path': path,
                    'assignment_range': [node.lineno, node.end_lineno], 'side': side,
                    'observation_refs': [observation.id, parsed[(side, definition_path)][0].id],
                    'relationship': 'constructor_assignment', 'possible_receiver_state': None,
                    'remaining_uncertainty': ['constructor_effects', 'runtime_dispatch', 'later_mutation']})
                if len(leads) >= max_leads:
                    return leads
    return leads
