"""Bounded callback expressions for navigation only. No dynamic dispatch inference."""
import ast

from core.intelligence.call_binding import _scope_binds
from core.intelligence.python_symbols import FUNCTION
from core.repository_knowledge.graph_artifacts import check_deadline


def additional_references(scope, call, deadline):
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
