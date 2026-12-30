"""Bounded source navigation for straight-line values and cross-file consumers."""
from __future__ import annotations

import ast
from dataclasses import dataclass

from core.intelligence.call_binding import BindingUnsupported, _arrange, select_callable_from_tree
from core.intelligence.python_symbols import FUNCTION, first_line
from core.repository_knowledge.graph_artifacts import check_deadline
from core.repository_knowledge.python_index import PythonFile
from core.review.context_selection import _call_name
from core.review.default_flow import _defaults


@dataclass(frozen=True)
class Endpoint:
    file: PythonFile
    name: str
    operation: ast.AST
    line: int


def _location(endpoint, node):
    source = endpoint.file.source
    return dict(path=source.path, symbol=endpoint.name, revision_sha=source.revision_sha,
                file_sha256=source.content_sha256, line=node.lineno, end_line=node.end_lineno,
                column=node.col_offset, end_column=node.end_col_offset)


def _reads(expression, names, receiver, attribute):
    """Return a direct syntactic dependency only for supported value expressions."""
    if isinstance(expression, ast.Name):
        return expression.id in names
    if isinstance(expression, ast.Attribute):
        return (attribute is not None and expression.attr == attribute and isinstance(expression.value, ast.Name)
                and expression.value.id == receiver)
    if isinstance(expression, ast.IfExp):
        return any(_reads(branch, names, receiver, attribute) for branch in (expression.body, expression.orelse))
    if isinstance(expression, (ast.BoolOp, ast.BinOp, ast.UnaryOp, ast.Compare, ast.Tuple, ast.List, ast.Subscript)):
        return any(_reads(child, names, receiver, attribute) for child in ast.iter_child_nodes(expression))
    return False


def _direct_body(operation):
    body = operation.body[1:] if ast.get_docstring(operation, clean=False) is not None else operation.body
    if len(body) > 32 or not all(isinstance(stmt, (ast.Assign, ast.AnnAssign, ast.Return)) for stmt in body):
        return ()
    for position, statement in enumerate(body):
        if isinstance(statement, ast.Return):
            return body[:position + 1]
    return body


@dataclass
class SliceBudget:
    """Shared across branches of a single navigation request."""
    depth: int = 5
    remaining: int = 160
    omitted: bool = False


def _validation_body(operation):
    """Accept a terminal guard only. Never merge bindings across its branches."""
    body = operation.body[1:] if ast.get_docstring(operation, clean=False) is not None else operation.body
    if len(body) > 32 or operation.decorator_list:
        return ()
    for i, stmt in enumerate(body):
        if isinstance(stmt, ast.If):
            if (not stmt.orelse and len(stmt.body) == 1
                    and isinstance(stmt.body[0], (ast.Raise, ast.Return))):
                return body[:i + 1]
            break
        if not isinstance(stmt, (ast.Assign, ast.AnnAssign)):
            break
    return ()


def _forward(index, endpoint, names, *, receiver=None, attribute=None, source_statement=None,
             deadline=None, visited=(), budget):
    """Follow bounded argument bindings and stop at the first validation guard."""
    edges = []
    names = set(names)
    file, operation = endpoint.file, endpoint.operation
    for statement in _direct_body(operation) or _validation_body(operation):
        check_deadline(deadline)
        if budget.remaining <= 0:
            budget.omitted = True
            break
        budget.remaining -= 1
        if isinstance(statement, ast.If):
            if _reads(statement.test, names, receiver, attribute):
                terminal = statement.body[0]
                edge = dict(kind='validation_guard', source=_location(endpoint, statement.test))
                edge['exception' if isinstance(terminal, ast.Raise) else 'branch_return'] = _location(endpoint, terminal)
                edges.append((Endpoint(file, endpoint.name, operation, statement.lineno), edge, ()))
            break
        expression = statement.value
        if expression is None:
            continue
        if isinstance(statement, ast.Return):
            targets = ()
        else:
            targets = statement.targets if isinstance(statement, ast.Assign) else (statement.target,)
            if any(not isinstance(target, ast.Name) or target.id == receiver for target in targets):
                return ()
        seeded = statement is source_statement
        reads = _reads(expression, names, receiver, attribute)
        if isinstance(expression, ast.Call) and len(visited) >= budget.depth:
            budget.omitted = True
        elif isinstance(expression, ast.Call):
            arguments = [*expression.args, *(kw.value for kw in expression.keywords)]
            forwarded = [argument for argument in arguments if _reads(argument, names, receiver, attribute)]
            if forwarded:
                call_name = _call_name(expression.func)
                resolved = index.resolve_import(file, call_name, deadline, operation=operation)
                if resolved is not None:
                    target_file, name = resolved
                    key = (target_file.source.path, name)
                    if key not in visited and key != (file.source.path, endpoint.name):
                        try:
                            target = select_callable_from_tree(target_file.syntax.tree, name).node
                            shape = _arrange(target.args, expression)
                        except BindingUnsupported:
                            break
                        parameters = {param for param, expr in shape.expressions.items()
                                      if expr in forwarded and shape.origins[param].kind in {'keyword', 'positional'}}
                        if parameters:
                            next_endpoint = Endpoint(target_file, name, target, target.lineno)
                            continuation = _forward(index, next_endpoint, parameters, deadline=deadline,
                                budget=budget, visited=(*visited, (file.source.path, endpoint.name)))
                            if continuation:
                                edges.append((next_endpoint, dict(kind='argument_binding',
                                    source=_location(endpoint, expression),
                                    destination=_location(next_endpoint, target),
                                    parameters=sorted(parameters)), continuation))
        for target in targets:
            if seeded or reads:
                names.add(target.id)
            else:
                names.discard(target.id)
        if isinstance(statement, ast.Return):
            if reads:
                edges.append((Endpoint(file, endpoint.name, operation, statement.lineno),
                              dict(kind='return_use', source=_location(endpoint, expression)), ()))
            break
    return tuple(edges)


def _deepest(edges):
    if not edges:
        return ()
    paths = [(entry, *_deepest(entry[2])) for entry in edges]
    return max(paths, key=len)


def trace_forward(index, origin, name, changed, deadline, *, attribute_leads=()):
    """Produce one directional path for a changed default, assignment, or receiver field."""
    runtime, _ = origin.syntax.definitions
    operations = runtime.get(name, ())
    if len(operations) != 1 or not isinstance(operations[0], FUNCTION):
        return None
    operation = operations[0]
    start = Endpoint(origin, name, operation, first_line(operation))
    budget = SliceBudget()
    paths = []
    if attribute_leads:
        from core.review.value_navigation import _owner, _receiver

        for lead in attribute_leads:
            if lead.seed.kind != 'receiver_attribute':
                continue
            consumers = runtime.get(lead.symbol, ())
            if len(consumers) != 1:
                continue
            consumer = consumers[0]
            receiver = _receiver(consumer, _owner(runtime, lead.symbol), deadline=deadline)
            if receiver is None:
                continue
            endpoint = Endpoint(origin, lead.symbol, consumer, lead.line)
            chain = _deepest(_forward(index, endpoint, (), receiver=receiver,
                                      attribute=lead.seed.name, budget=budget, deadline=deadline))
            if chain and chain[0][1]['kind'] == 'argument_binding':
                first_edge = dict(kind='receiver_attribute_read', path=origin.source.path,
                                  revision_sha=origin.source.revision_sha, file_sha256=origin.source.content_sha256,
                                  source_symbol=name, source_line=lead.seed.anchor, destination_symbol=lead.symbol,
                                  destination_line=lead.line, attribute=lead.seed.name)
                paths.append((chain, first_edge))
    elif name.isidentifier():
        from core.input.snapshot import SourceNotFound

        opposite = 'base' if origin.source.side == 'head' else 'head'
        try:
            historical = index.read(origin.source.path, opposite, deadline=deadline, bounded=True)
        except SourceNotFound:
            return None
        previous = historical.syntax.definitions[0].get(name, ())
        if len(previous) != 1 or not isinstance(previous[0], FUNCTION):
            return None
        defaults, old_defaults = _defaults(operation), _defaults(previous[0])
        names = {key for key, value in defaults.items() if key in old_defaults
                 and any(value.lineno <= line <= value.end_lineno for line in changed)
                 and ast.dump(value) != ast.dump(old_defaults[key])}
        if names:
            chain = _deepest(_forward(index, start, names, budget=budget, deadline=deadline))
            if chain:
                paths.append((chain, dict(kind='changed_default', parameters=sorted(names), path=origin.source.path,
                                          revision_sha=origin.source.revision_sha, symbol=name)))
        for stmt in _direct_body(operation):
            if (not isinstance(stmt, (ast.Assign, ast.AnnAssign)) or stmt.value is None
                    or not (isinstance(stmt.value, ast.Constant) or (isinstance(stmt.value, ast.IfExp)
                        and isinstance(stmt.value.body, ast.Constant) and isinstance(stmt.value.orelse, ast.Constant)))
                    or not any(stmt.lineno <= line <= stmt.end_lineno for line in changed)):
                continue
            chain = _deepest(_forward(index, start, (), source_statement=stmt, budget=budget, deadline=deadline))
            if chain:
                paths.append((chain, dict(kind='changed_assignment', source=_location(start, stmt))))
    if not paths:
        return None
    chain, first_edge = max(paths, key=lambda pair: len(pair[0]))
    if not any(edge['kind'] == 'argument_binding' for _, edge, _ in chain):
        return None
    endpoint = chain[-1][0]
    return endpoint.file.source, endpoint.operation, dict(
        origin_path=origin.source.path, origin_symbol=name, symbol=endpoint.name, line=endpoint.line,
        omitted=budget.omitted, path=[first_edge, *(edge for _, edge, _ in chain)], runtime_dispatch='unestablished',
        assumptions=['ordinary_import_binding', 'straight_line_operations',
                     'conditional_expression_paths_unestablished',
                     {'changed_default': 'origin_argument_omitted',
                      'receiver_attribute_read': 'same_receiver_and_no_intervening_attribute_write',
                      'changed_assignment': 'reaches_changed_assignment'}[first_edge['kind']]],
    )


def trace_return(index, origin, name, changed, deadline):
    """Locate uses of an edited direct return in unchanged or updated callers."""
    runtime, _ = origin.syntax.definitions
    operations = runtime.get(name, ())
    if len(operations) != 1 or not isinstance(operations[0], FUNCTION):
        return None
    operation = operations[0]
    body = _direct_body(operation)
    if not body or not isinstance(body[-1], ast.Return):
        return None
    returned = body[-1]
    if not any(returned.lineno <= line <= returned.end_lineno for line in changed):
        return None
    callers, omitted = index.callers(origin.source.path, name, origin.source.side, deadline, direct_values=True)
    for reference in callers:
        caller = index.read(reference.source.path, reference.source.side, deadline=deadline, bounded=True)
        matches = caller.syntax.definitions[0].get(reference.scope, ())
        if len(matches) != 1 or not isinstance(matches[0], FUNCTION):
            continue
        target = matches[0]
        for statement in _direct_body(target):
            call = statement.value
            if not isinstance(call, ast.Call) or (call.lineno, call.col_offset) != (reference.line, reference.column):
                continue
            endpoint = Endpoint(caller, reference.scope, target, reference.line)
            edge = dict(kind='return_to_call_site',
                        source=_location(Endpoint(origin, name, operation, returned.lineno), returned),
                        destination=_location(endpoint, call))
            budget = SliceBudget()
            continuation = _deepest(_forward(index, endpoint, (), source_statement=statement, budget=budget, deadline=deadline))
            selected = continuation[-1][0] if continuation else endpoint
            return selected.file.source, selected.operation, dict(
                origin_path=origin.source.path, origin_symbol=name, symbol=selected.name,
                line=selected.line, omitted=omitted or budget.omitted, runtime_dispatch='unestablished',
                assumptions=['ordinary_import_binding', 'conditional_expression_paths_unestablished'],
                path=[edge, *(next_edge for _, next_edge, _ in continuation)],
            )
    return None


def trace_origin(index, origin, query, line, deadline):
    """Walk a local use back through its preceding definitions on one straight-line path."""
    symbol, separator, name = query.rpartition('.')
    matches = origin.syntax.definitions[0].get(symbol, ()) if separator else ()
    if len(matches) != 1 or not isinstance(matches[0], FUNCTION):
        return None
    operation = matches[0]
    body = _direct_body(operation) or _validation_body(operation)
    uses = [stmt for stmt in body for expr in [stmt.test if isinstance(stmt, ast.If) else stmt.value]
            if expr is not None and expr.lineno <= line <= expr.end_lineno
            and any(isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load)
                    and node.id == name for node in ast.walk(expr))]
    if len(uses) != 1:
        return None
    use = uses[0]
    end = body.index(use)
    endpoint = Endpoint(origin, symbol, operation, line)
    edges = []
    for position in range(end - 1, -1, -1):
        check_deadline(deadline)
        stmt = body[position]
        targets = stmt.targets if isinstance(stmt, ast.Assign) else (stmt.target,)
        if any(not isinstance(target, ast.Name) for target in targets):
            return None
        if not any(target.id == name for target in targets):
            continue
        if stmt.value is None:
            continue
        edges.append(dict(kind='local_definition', source=_location(endpoint, stmt),
                          destination=_location(endpoint, use), name=name))
        if isinstance(stmt.value, ast.Name):
            name, use = stmt.value.id, stmt
            continue
        if isinstance(stmt.value, ast.Call):
            result = index.resolve_import(origin, _call_name(stmt.value.func), deadline, operation=operation)
            if result is not None:
                target, target_name = result
                try:
                    callee = select_callable_from_tree(target.syntax.tree, target_name).node
                    _arrange(callee.args, stmt.value)
                except BindingUnsupported:
                    pass
                else:
                    callee_body = _direct_body(callee)
                    if callee_body and isinstance(callee_body[-1], ast.Return):
                        returned = callee_body[-1]
                        source = Endpoint(target, target_name, callee, returned.lineno)
                        edges.append(dict(kind='return_to_call_site', source=_location(source, returned),
                                          destination=_location(endpoint, stmt.value)))
                        return source, edges
        return Endpoint(origin, symbol, operation, stmt.lineno), edges
    args = operation.args
    parameters = (*args.posonlyargs, *args.args, *args.kwonlyargs, args.vararg, args.kwarg)
    parameter = next((arg for arg in parameters if arg is not None and arg.arg == name), None)
    if parameter is not None:
        edges.append(dict(kind='parameter_binding', source=_location(endpoint, parameter),
                          destination=_location(endpoint, use), name=name))
    return (Endpoint(origin, symbol, operation, parameter.lineno), edges) if parameter is not None else None


def trace_registration(origin, name, leads, deadline):
    """Locate a later literal-key validation on a same-class registration record.

    These are source links. The caller still needs construction, method ordering,
    receiver continuity and a mapping whose behavior matches the assumed reads.
    """
    from core.review.value_navigation import _attribute, _function, _own_body, _owner, _receiver

    definitions, _ = origin.syntax.definitions
    owner = _owner(definitions, name)
    if owner is None or owner.decorator_list or len(owner.body) > 32:
        return None
    prefix = name.rpartition('.')[0]
    methods = {}
    for operation in owner.body:
        if not isinstance(operation, FUNCTION):
            continue
        check_deadline(deadline)
        symbol = f'{prefix}.{operation.name}'
        rows = _own_body(operation, deadline)
        receiver = _receiver(operation, owner, deadline=deadline)
        if _function(definitions, symbol) is not operation or not rows or receiver is None:
            return None
        methods[symbol] = (operation, receiver, rows)

    if name not in methods:
        return None
    for lead in leads:
        if lead.seed.kind != 'receiver_attribute' or lead.symbol not in methods:
            continue
        producer, producer_receiver, _ = methods[name]
        origin_line = lead.seed.via_line or lead.seed.source_end_line
        overwritten = any(
            isinstance(stmt, (ast.Assign, ast.AnnAssign, ast.AugAssign))
            and stmt.lineno > origin_line
            and any(_attribute(target, producer_receiver) and target.attr == lead.seed.name
                    for target in (stmt.targets if isinstance(stmt, ast.Assign) else (stmt.target,)))
            for stmt in producer.body
        )
        if overwritten:
            continue
        operation, receiver, _ = methods[lead.symbol]
        for statement in _direct_body(operation):
            if not (isinstance(statement, ast.Assign) and len(statement.targets) == 1
                    and _attribute(statement.value, receiver) and statement.value.attr == lead.seed.name):
                continue
            write = statement.targets[0]
            if not (isinstance(write, ast.Subscript) and _attribute(write.value, receiver)
                    and isinstance(write.slice, ast.Constant) and isinstance(write.slice.value, str)):
                continue
            reads = _record_reads(methods, write, deadline)
            for symbol, consumer, read in reads:
                if symbol in {name, lead.symbol}:
                    continue
                guard = next((node for node in _validation_body(consumer) if isinstance(node, ast.If)), None)
                if guard is None or not any(node is read for node in ast.walk(guard.test)):
                    continue
                register = Endpoint(origin, lead.symbol, operation, statement.lineno)
                validate = Endpoint(origin, symbol, consumer, guard.lineno)
                terminal = guard.body[0]
                return origin.source, consumer, dict(
                    symbol=symbol, line=guard.lineno, runtime_dispatch='unestablished',
                    assumptions=['same_receiver', 'registration_precedes_validation', 'ordinary_mapping_access'],
                    path=[
                        dict(kind='receiver_attribute_read', source=_location(register, statement.value),
                             origin_symbol=name, origin_line=lead.seed.anchor),
                        dict(kind='literal_key_write', source=_location(register, write), key=write.slice.value),
                        dict(kind='literal_key_read', source=_location(validate, read), key=write.slice.value),
                        dict(kind='validation_guard', source=_location(validate, guard.test),
                             terminal=_location(validate, terminal)),
                    ],
                )
    return None


def _record_reads(methods, write, deadline):
    """Reject visible escapes, nonliteral access and competing writes to the key."""
    from core.review.value_navigation import _attribute

    reads = []
    for symbol, (operation, receiver, rows) in methods.items():
        parents = dict(rows)
        for node, parent in rows:
            check_deadline(deadline)
            if not _attribute(node, receiver) or node.attr != write.value.attr:
                continue
            # Permit direct initialization from an empty dict in the constructor.
            if (symbol.endswith('.__init__') and isinstance(node.ctx, ast.Store)
                    and isinstance(parent, ast.Assign) and parent in operation.body
                    and len(parent.targets) == 1 and isinstance(parent.value, ast.Dict)
                    and not parent.value.keys):
                continue
            if (not isinstance(parent, ast.Subscript) or parent.value is not node
                    or not isinstance(parent.slice, ast.Constant)
                    or not isinstance(parent.slice.value, str)):
                return ()
            if parent is write:
                continue
            if isinstance(parent.ctx, ast.Load) and isinstance(parents.get(parent), ast.AugAssign):
                return ()
            if parent.slice.value == write.slice.value:
                if not isinstance(parent.ctx, ast.Load):
                    return ()
                reads.append((symbol, operation, parent))
    return tuple(reads)
