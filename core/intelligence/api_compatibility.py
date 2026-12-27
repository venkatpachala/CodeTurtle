"""Separate observable API shape from a backward compatibility obligation."""
import ast

from core.intelligence.call_binding import compare_call_binding, source_bound_callable


def declares_intentional_break(operation):
    return 'Intentional incompatible change.' in (ast.get_docstring(operation) or '')


def _declares_export(tree, name):
    declarations = [
        node.value for node in tree.body
        if isinstance(node, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == '__all__' for t in node.targets)
    ]
    if len(declarations) != 1 or not isinstance(declarations[0], (ast.List, ast.Tuple)):
        return False
    elements = declarations[0].elts
    return (all(isinstance(item, ast.Constant) and type(item.value) is str for item in elements)
            and any(item.value == name for item in elements))


def compatibility_facts(before, after, symbol, call, *, view, binding=None):
    if binding is None:
        binding = compare_call_binding(before, after, symbol, call, view=view)
    result = {'binding': binding, 'internal_caller_demonstrated': False,
              'external_consumer_demonstrated': False, 'confirmed_violation': False,
              'authority': 'unestablished', 'public_api': 'unestablished',
              'counterevidence': [], 'declared_exports': {}, 'remaining_uncertainty': ['consumer_usage', 'runtime_export_and_dispatch', 'compatibility_requirement']}
    if binding.get('status') != 'conditional':
        return result
    signatures = []
    for observation in (before, after):
        try:
            target, _ = source_bound_callable(observation, view, symbol)
            signatures.append(ast.dump(target.node.args, include_attributes=False))
            if declares_intentional_break(target.node):
                result['counterevidence'].append({'side': observation.revision_side,
                    'observation_id': observation.id, 'kind': 'documented_intentional_break'})
            if observation.status != 'success' or observation.scope != 'file':
                continue
            tree = ast.parse(observation.text)
        except (ValueError, SyntaxError, UnicodeError, RecursionError):
            return result
        declared_export = _declares_export(tree, symbol.split('.')[0])
        result['declared_exports'][observation.revision_side] = declared_export
        if observation.revision_side == 'base' and declared_export:
            result['public_api'] = 'explicit_export'
    result['signature_change'] = len(signatures) == 2 and signatures[0] != signatures[1]
    result['positional_rebinding'] = binding.get('positional_rebindings', [])
    result['previously_accepted_invocation'] = binding['base'].get('binding') == 'compatible'
    result['external_consumer_risk'] = (result['previously_accepted_invocation'] and result['public_api'] == 'explicit_export'
        and binding['consequence'] in {'changed_parameter_binding', 'head_call_shape_incompatible'})
    return result
