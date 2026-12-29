"""Navigation across one explicit import for a changed Python default."""
import ast

from core.input.snapshot import SourceNotFound
from core.intelligence.call_binding import (
    BindingUnsupported,
    _arrange,
    select_callable_from_tree,
)
from core.repository_knowledge.graph_artifacts import check_deadline
from core.review.context_selection import _call_name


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


def forwarded_default(index, origin, symbol, changed_lines, deadline):
    """Return one source-backed continuation. Never assert dispatch or a call trigger."""
    if getattr(index.provider, 'context_inventory_limited', False):
        return None
    try:
        operation = select_callable_from_tree(origin.syntax.tree, symbol).node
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
        opposite = 'base' if origin.source.side == 'head' else 'head'
        previous_file = index.read(origin.source.path, opposite, deadline=deadline, bounded=True)
        previous = _defaults(select_callable_from_tree(previous_file.syntax.tree, symbol).node)
        seeds = {name for name in seeds & previous.keys() if ast.dump(defaults[name]) != ast.dump(previous[name])}
        if not seeds:
            return None

        destination = index.resolve_import(origin, _call_name(call.func), deadline, operation=operation)
        if destination is None:
            return None
        target_file, consumer = destination
        if target_file.source.path == origin.source.path or not consumer.isidentifier():
            return None
        target = select_callable_from_tree(target_file.syntax.tree, consumer).node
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
    return target_file.source, target, dict(
        origin_path=origin.source.path, origin_symbol=symbol, default_line=defaults[seed].lineno,
        call_line=call.lineno, forwarded_name=seed, symbol=consumer, parameter=parameter,
        line=returned.lineno, trigger_requirement='argument_omitted', runtime_dispatch='unestablished',
    )
