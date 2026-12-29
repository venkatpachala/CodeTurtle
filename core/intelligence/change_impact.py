"""Directional, structural change leads for explicit investigation queries."""
import ast

from core.intelligence.call_binding import _scope_nodes
from core.intelligence.python_symbols import DEFINITION, FUNCTION, signature_delta


def _node_role(node, *, module=False):
    if module and isinstance(node, DEFINITION):
        return 'definition'
    if isinstance(node, ast.Return):
        return 'return_value'
    if isinstance(node, (ast.If, ast.IfExp, ast.Match, ast.While)):
        return 'condition'
    if isinstance(node, ast.Assert):
        return 'validation'
    if isinstance(node, (ast.Raise, ast.ExceptHandler)):
        return 'exception'
    if isinstance(node, (ast.Import, ast.ImportFrom)):
        return 'import'
    if isinstance(node, ast.Call):
        return 'invocation'
    if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign, ast.Delete)):
        targets = node.targets if isinstance(node, (ast.Assign, ast.Delete)) else (node.target,)
        if any(isinstance(target, ast.Attribute) for target in targets):
            return 'attribute_write'
        return 'configuration_binding' if module else 'local_binding'
    return None


def _events(operation, deadline_check):
    events = {}
    for i, node in enumerate(_scope_nodes(operation.body)):
        deadline_check()
        if i >= 2500:
            return None
        role = _node_role(node, module=isinstance(operation, ast.Module))
        if role is not None:
            if role == 'definition':
                match = (type(node).__name__, node.name)
            else:
                match = ast.dump(node.test if isinstance(node, (ast.If, ast.IfExp, ast.While)) else node)
            events.setdefault((role, match), []).append([node.lineno, node.end_lineno])
    return events


_QUESTIONS = {
    'definition': 'Which callers use the added or removed declaration?',
    'configuration_binding': 'Which operations read the changed configuration binding?',
    'return_value': 'Which unchanged caller uses the changed result?',
    'condition': 'Which inputs select a different branch on HEAD?',
    'validation': 'Which inputs change validity under the original contract?',
    'exception': 'Which callers handle or propagate the changed failure?',
    'import': 'Which revision-specific import binding reaches this operation?',
    'attribute_write': 'Which operations consume the changed field on the same receiver?',
    'invocation': 'Which arguments and callable references now reach a different destination?',
    'local_binding': 'Which uses observe the changed local binding?',
}


def operation_impact(before, after, *, deadline_check):
    """Compare supported syntax without attributing identity by text across files."""
    if before is None or after is None:
        return dict(status='added' if before is None else 'removed',
                    questions=['Which callers and compatibility requirements apply to this operation?'])
    if not (isinstance(before, FUNCTION) and isinstance(after, FUNCTION)
            or isinstance(before, ast.Module) and isinstance(after, ast.Module)):
        return dict(status='unsupported_operation')
    groups = {'base': _events(before, deadline_check), 'head': _events(after, deadline_check)}
    signatures = signature_delta(before, after)
    if any(group is None for group in groups.values()):
        return dict(status='partial', signature_delta=signatures, omitted=True, reason='operation_node_limit')
    changes = {}
    omitted = False
    for side, other in (('base', 'head'), ('head', 'base')):
        entries = []
        for key, lines in groups[side].items():
            excess = len(lines) - len(groups[other].get(key, ()))
            if excess > 0:
                entries.append(dict(kind=key[0], ranges=lines[:4], count=excess,
                                    range_ambiguous=0 < excess < len(lines)))
                omitted |= len(lines) > 4
        entries.sort(key=lambda entry: (entry['ranges'][0], entry['kind']))
        changes[side] = entries[:8]
        omitted |= len(entries) > 8
    questions = list(dict.fromkeys(_QUESTIONS[event['kind']] for entries in changes.values() for event in entries))
    if any(signatures.values()):
        questions.insert(0, 'Which unchanged invocations bind affected parameters on BASE and HEAD?')
    if not any(changes.values()) and ast.dump(before) != ast.dump(after) and not questions:
        return dict(status='partial', signature_delta=signatures, changes=changes, omitted=True,
                    reason='unclassified_operation_change', authority='navigation_only',
                    questions=['Which behavior depends on the changed placement or syntax?'])
    return dict(status='partial' if omitted else 'compared', signature_delta=signatures,
                changes=changes, questions=questions[:6], omitted=omitted, authority='navigation_only')
