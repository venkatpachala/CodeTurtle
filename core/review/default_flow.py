"""Navigation across one explicit import for a changed Python default."""
import ast

from core.input.snapshot import SourceNotFound
from core.intelligence.call_binding import (
    BindingUnsupported,
    _arrange,
    _explicit_member_write,
    _scope_binds,
    select_callable_from_tree,
)
from core.repository_knowledge.graph_artifacts import check_deadline
from core.review.context_selection import _call_name, _imports, _module, _shadowed


def _defaults(operation):
    arguments = operation.args
    positional = [*arguments.posonlyargs, *arguments.args]
    if arguments.defaults:
        positional = positional[-len(arguments.defaults):]
    else:
        positional = []
    return {
        argument.arg: value
        for argument, value in zip([*positional, *arguments.kwonlyargs],
                                   [*arguments.defaults, *arguments.kw_defaults])
        if isinstance(value, ast.Constant)
    }


def _return_expression(operation):
    body = operation.body[1:] if ast.get_docstring(operation, clean=False) is not None else operation.body
    if len(body) == 1 and isinstance(body[0], ast.Return):
        return body[0].value
    return None


def _explicit_import(tree, path, call_name, operation):
    root, *members = call_name.split('.')
    imports = _imports(tree, path)
    if not root or len(members) > 1 or not imports.get(root, (None, None))[0] or _shadowed(operation, root):
        return False
    declarations = [
        statement for statement in tree.body
        if isinstance(statement, (ast.Import, ast.ImportFrom))
        and any((alias.asname or alias.name.split('.')[0]) == root for alias in statement.names)
    ]
    if len(declarations) != 1 or _scope_binds(tree.body, root, allowed=declarations):
        return False
    declaration = declarations[0]
    if isinstance(declaration, ast.ImportFrom) and declaration.level:
        package = _module(path) if path.endswith('/__init__.py') else _module(path).rpartition('.')[0]
        if not package or declaration.level > len(package.split('.')):
            return False
    module, imported_member = imports[root]
    member = members[0] if members else imported_member
    return not any(
        _explicit_member_write(tree, alias, member)
        for alias, binding in imports.items() if binding == (module, '')
    )


def forwarded_default(tools, retrieval, origin, tree, paths, symbol, changed_lines, deadline):
    """Return one source-backed continuation. Never assert dispatch or a call trigger."""
    from core.review.navigation import destination, source_tree

    if getattr(tools.provider, 'context_inventory_limited', False):
        return None
    try:
        operation = select_callable_from_tree(tree, symbol).node
        call = _return_expression(operation)
        if not isinstance(call, ast.Call):
            return None
        direct_arguments = {node.id for node in [*call.args, *(kw.value for kw in call.keywords)]
                            if isinstance(node, ast.Name)}
        defaults = _defaults(operation)
        seeds = {
            name for name in direct_arguments & defaults.keys()
            if any(defaults[name].lineno <= line <= defaults[name].end_lineno for line in changed_lines)
        }
        if not seeds:
            return None

        check_deadline(deadline)
        opposite = 'base' if origin.side == 'head' else 'head'
        _, previous_tree = source_tree(tools, origin.path, opposite, syntax_cache=retrieval.python_syntax)
        previous = _defaults(select_callable_from_tree(previous_tree, symbol).node)
        seeds = {name for name in seeds & previous.keys() if ast.dump(defaults[name]) != ast.dump(previous[name])}
        if not seeds:
            return None

        call_name = _call_name(call.func)
        if not _explicit_import(tree, origin.path, call_name, operation):
            return None
        targets = destination(tree, origin.path, call_name, paths)
        if len(targets) != 1:
            return None
        path, consumer = targets[0]
        if path == origin.path or not consumer.isidentifier():
            return None

        check_deadline(deadline)
        source, target_tree = source_tree(tools, path, origin.side, syntax_cache=retrieval.python_syntax)
        target = select_callable_from_tree(target_tree, consumer).node
        returned = _return_expression(target)
        if returned is None:
            return None
        # Nested calls, closures and conditional reads need a richer model.
        reads = set()
        for node in ast.walk(returned):
            if isinstance(node, ast.Name):
                reads.add(node.id)
            elif not isinstance(node, (ast.BinOp, ast.UnaryOp, ast.Constant, ast.Load,
                                       ast.operator, ast.unaryop)):
                return None

        shape = _arrange(target.args, call)
        bindings = [
            (argument.id, parameter) for parameter, argument in shape.expressions.items()
            if parameter in reads and isinstance(argument, ast.Name) and argument.id in seeds
            and shape.origins[parameter].kind in {'positional', 'keyword'}
        ]
    except (BindingUnsupported, SourceNotFound):
        return None
    if len(bindings) != 1:
        return None
    seed, parameter = bindings[0]
    return source, target, dict(
        origin_path=origin.path, origin_symbol=symbol, default_line=defaults[seed].lineno,
        call_line=call.lineno, forwarded_name=seed, symbol=consumer, parameter=parameter,
        line=returned.lineno, trigger_requirement='argument_omitted', runtime_dispatch='unestablished',
    )
