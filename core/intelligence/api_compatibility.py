"""Separate observable API shape from a backward compatibility obligation."""
import ast

from core.intelligence.call_binding import compare_call_binding, source_bound_callable


def compatibility_facts(before, after, symbol, call, *, view):
    binding = compare_call_binding(before, after, symbol, call, view=view)
    result = {'binding': binding, 'internal_caller_demonstrated': False,
              'external_consumer_demonstrated': False, 'confirmed_violation': False,
              'authority': 'unestablished', 'public_api': 'unestablished',
              'counterevidence': [], 'remaining_uncertainty': ['consumer_usage', 'compatibility_requirement']}
    if binding.get('status') != 'conditional':
        return result
    signatures = []
    for observation in (before, after):
        try:
            target, _ = source_bound_callable(observation, view, symbol)
            signatures.append(ast.dump(target.node.args, include_attributes=False))
            if observation.status != 'success' or observation.scope != 'file':
                continue
            tree = ast.parse(observation.text)
        except (ValueError, SyntaxError, UnicodeError):
            return result
        exports = []
        for node in tree.body:
            if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == '__all__' for t in node.targets):
                try:
                    value = ast.literal_eval(node.value)
                except (ValueError, TypeError):
                    continue
                if isinstance(value, (list, tuple)) and all(type(v) is str for v in value):
                    exports.extend(value)
        if symbol.split('.')[0] in exports:
            result['public_api'] = 'explicit_export'
        docs = ast.get_docstring(target.node) or ''
        if 'Intentional incompatible change.' in docs:
            result['counterevidence'].append({'side': observation.revision_side,
                'observation_id': observation.id, 'kind': 'documented_intentional_break'})
    result['signature_change'] = len(signatures) == 2 and signatures[0] != signatures[1]
    result['positional_rebinding'] = binding.get('positional_rebindings', [])
    result['previously_accepted_invocation'] = binding['base'].get('binding') == 'compatible'
    result['external_consumer_risk'] = bool(result['positional_rebinding']) and result['public_api'] == 'explicit_export'
    return result
