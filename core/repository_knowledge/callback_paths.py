"""Bounded callback expressions for navigation only. No dynamic dispatch inference."""
import ast

from core.intelligence.call_binding import _scope_binds
from core.intelligence.python_symbols import FUNCTION
from core.repository_knowledge.graph_artifacts import check_deadline


def additional_references(scope, call, deadline, imports):
    """Find a direct local definition before a registration or literal dispatch."""
    from core.review.navigation import literal_dispatch_hint

    def value(name):
        check_deadline(deadline)
        if not isinstance(name, ast.Name):
            return None
        matches = [stmt for stmt in scope.body if isinstance(stmt, ast.Assign)
                   and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name)
                   and stmt.targets[0].id == name.id and stmt.end_lineno < call.lineno]
        if (len(matches) == 1 and not _scope_binds(scope.body, name.id, allowed=matches[0].targets)
                and not any(isinstance(node, ast.Name) and node.id == name.id
                            and isinstance(node.ctx, (ast.Store, ast.Del)) and node is not matches[0].targets[0]
                            for node in ast.walk(scope))):
            return matches[0].value
        return None

    # An explicit partial application binds arguments without calling the
    # supplied function. Keep the construction separate from invocation.
    from core.review.context_selection import _call_name, _shadowed
    root, _, attr = _call_name(call.func).partition('.')
    if (call.args and ((imports.get(root) == ('functools', '') and attr == 'partial')
                       or (imports.get(root) == ('functools', 'partial') and not attr))
            and not _shadowed(scope, root)):
        yield call.args[0], 'partial_application_reference'

    # A local one-element registry has two independently visible sites.
    # Other reads or writes could mutate it, so require the exact spelling
    # and order of both operations and retain only a possible route.
    if (isinstance(call.func, ast.Attribute) and call.func.attr == 'append'
            and isinstance(call.func.value, ast.Name) and len(call.args) == 1 and not call.keywords):
        registry = call.func.value
        initial = value(registry)
        if isinstance(initial, ast.List) and not initial.elts:
            reads = [node for node in ast.walk(scope) if isinstance(node, ast.Name)
                     and node.id == registry.id and isinstance(node.ctx, ast.Load)]
            if len(reads) == 2 and any(isinstance(s, ast.Expr) and s.value is call for s in scope.body):
                for stmt in scope.body:
                    check_deadline(deadline)
                    if not isinstance(stmt, (ast.Expr, ast.Return)) or stmt.lineno <= call.end_lineno:
                        continue
                    dispatch = stmt.value.func if isinstance(stmt.value, ast.Call) else None
                    if (isinstance(dispatch, ast.Subscript) and isinstance(dispatch.value, ast.Name)
                            and dispatch.value.id == registry.id and isinstance(dispatch.slice, ast.Constant)
                            and type(dispatch.slice.value) is int and dispatch.slice.value == 0):
                        yield call.args[0], 'registration_with_possible_dispatch'

    for arg in (*call.args, *(kw.value for kw in call.keywords)):
        item = value(arg) if isinstance(arg, ast.Name) else arg
        if isinstance(item, (ast.Name, ast.Attribute)) and item is not arg:
            yield item, 'stored_callback_reference'
        if isinstance(item, (ast.List, ast.Tuple)) and len(item.elts) <= 24:
            for element in item.elts:
                if isinstance(element, (ast.Name, ast.Attribute)):
                    yield element, 'callback_collection_reference'

    if isinstance(call.func, ast.Subscript):
        name = call.func.value
        table = value(name)
        if isinstance(table, ast.Dict) and any(
                isinstance(node, ast.Name) and node.id == name.id and isinstance(node.ctx, ast.Load)
                and node is not name for node in ast.walk(scope)):
            return
        if isinstance(table, ast.Dict) and all(
                isinstance(k, ast.Constant) and type(k.value) is str for k in table.keys):
            hint = literal_dispatch_hint(call, {name.id: table})
            if hint:
                for key, target in zip(table.keys, table.values):
                    if key.value == hint['key']:
                        yield target, 'literal_dispatch_reference'


def nested_references(tree, deadline):
    """One nested lexical level, retaining the parent operation as context."""
    from core.review.context_selection import _call_name, _shadowed

    for outer in tree.body:
        if not isinstance(outer, FUNCTION):
            continue
        for nested in outer.body:
            if not isinstance(nested, FUNCTION):
                continue
            nodes = list(reversed(nested.body))
            while nodes:
                check_deadline(deadline)
                node = nodes.pop()
                if isinstance(node, (*FUNCTION, ast.ClassDef, ast.Lambda, ast.ListComp,
                                     ast.DictComp, ast.SetComp, ast.GeneratorExp)):
                    continue
                if isinstance(node, ast.Call):
                    name = _call_name(node.func)
                    if name and not _shadowed(nested, name.split('.')[0]):
                        yield f'{outer.name}.{nested.name}', outer, node, None
                nodes.extend(reversed(list(ast.iter_child_nodes(node))))


def command_key(operation):
    """An explicit decorator spelling is only a search anchor."""
    if not isinstance(operation, FUNCTION):
        return None
    keys = []
    for dec in operation.decorator_list:
        if (not isinstance(dec, ast.Call) or not isinstance(dec.func, ast.Attribute)
                or dec.func.attr != 'command'):
            continue
        values = [*dec.args, *(kw.value for kw in dec.keywords if kw.arg == 'name')]
        if (len(values) == 1 and isinstance(values[0], ast.Constant)
                and type(values[0].value) is str and 0 < len(values[0].value) <= 80):
            keys.append(values[0].value)
    return keys[0] if len(keys) == 1 else None


def command_match(call, scope, imports, target_path, key):
    from core.review.context_selection import _call_name, _module, _shadowed

    if not key or not call.args or not isinstance(call.args[0], (ast.Tuple, ast.List)):
        return False
    root, _, op = _call_name(call.func).partition('.')
    if (op not in {'run', 'Popen', 'call', 'check_call', 'check_output'}
            or imports.get(root) != ('subprocess', '') or _shadowed(scope, root)):
        return False
    argv = [v.value if isinstance(v, ast.Constant) and type(v.value) is str else None
            for v in call.args[0].elts[:4]]
    return (argv in (['python', '-m', _module(target_path), key],
                     ['python3', '-m', _module(target_path), key])
            or argv[:3] in (['python', target_path, key], ['python3', target_path, key]))
