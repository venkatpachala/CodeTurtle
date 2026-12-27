"""Analyze one bounded Python path under exact, explicit literal assumptions.

The caller supplies a complete, authenticated operation and established
argument binding. This models its selected body only. In particular, assuming
an attribute read yields a built-in dictionary neither proves receiver
feasibility nor resolves its initialization, descriptor, or public contract.
"""
from __future__ import annotations

import ast
import operator


_MAX_LITERAL_DEPTH = 12
_MAX_LITERAL_NODES = 256
_MAX_CONTAINER = 16
_MAX_AST_NODES = 5000
_MAX_PATH_STEPS = 256


class _Unsupported(ValueError):
    pass


class _KnownException(Exception):
    def __init__(self, name, node):
        self.name = name
        self.node = node


def _scalar(value):
    kind = type(value)
    return value is None or kind is bool or kind is int or kind is str


def _literal(value, remaining, depth=0):
    """Copy bounded built-ins without invoking any custom object protocol."""
    remaining[0] -= 1
    if remaining[0] < 0 or depth > _MAX_LITERAL_DEPTH:
        raise _Unsupported("literal_state_limit")
    kind = type(value)
    if _scalar(value):
        if (kind is int and abs(value) > 1_000_000) or (kind is str and len(value) > 256):
            raise _Unsupported("literal_state_limit")
        return value
    if kind is list or kind is tuple:
        if len(value) > _MAX_CONTAINER:
            raise _Unsupported("literal_state_limit")
        items = [_literal(child, remaining, depth + 1) for child in value]
        return tuple(items) if kind is tuple else items
    if kind is dict:
        if len(value) > _MAX_CONTAINER or not all(_scalar(key) for key in value):
            raise _Unsupported("unsupported_literal_state")
        return {
            _literal(key, remaining, depth + 1): _literal(child, remaining, depth + 1)
            for key, child in value.items()
        }
    raise _Unsupported("unsupported_literal_state")


def _namespace(values, remaining):
    if type(values) is not dict or len(values) > 32:
        raise _Unsupported("unsupported_literal_state")
    if any(type(name) is not str or len(name) > 128 or not name.isidentifier() for name in values):
        raise _Unsupported("unsupported_literal_state")
    return {name: _literal(value, remaining) for name, value in values.items()}


def _span(node):
    return {"line": node.lineno, "end_line": node.end_lineno}


_ORDERED = {ast.Lt: operator.lt, ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge}


def _comparison(op, left, right, node):
    kind = type(op)
    if kind is ast.In or kind is ast.NotIn:
        if type(right) is not dict:
            raise _Unsupported("membership_requires_exact_dict")
        if not _scalar(left):
            raise _Unsupported("membership_key_outside_scalar_domain")
        result = left in right
        return result if kind is ast.In else not result
    if kind is ast.Is or kind is ast.IsNot:
        if right is not None and type(right) is not bool:
            raise _Unsupported("identity_requires_singleton")
        return (left is right) if kind is ast.Is else (left is not right)
    if kind is ast.Eq or kind is ast.NotEq:
        result = left == right
        return result if kind is ast.Eq else not result
    if kind in _ORDERED and type(left) is type(right) and (type(left) is int or type(left) is str):
        return _ORDERED[kind](left, right)
    raise _Unsupported("unsupported_comparison")


class _Path:
    def __init__(self, bindings, receiver_name, state):
        remaining = [_MAX_LITERAL_NODES]
        self.values = _namespace(bindings, remaining)
        self.definitions = {name: None for name in self.values}
        self.receiver_name = receiver_name
        if receiver_name in self.values:
            raise _Unsupported("receiver_binding_conflict")
        self.state = _namespace(state, remaining)
        self.steps = _MAX_PATH_STEPS
        self.trace = []
        self.skipped = []
        self.used_attrs = {}

    def step(self):
        self.steps -= 1
        if self.steps < 0:
            raise _Unsupported("path_step_limit")

    def event(self, kind, node, **details):
        self.trace.append({"kind": kind, **_span(node), **details})

    def skip(self, nodes, reason):
        if nodes:
            self.skipped.append({
                "line": nodes[0].lineno, "end_line": nodes[-1].end_lineno, "reason": reason,
            })

    def value(self, node, depth=0):
        self.step()
        if depth > _MAX_LITERAL_DEPTH:
            raise _Unsupported("expression_depth_limit")
        def visit(inner):
            return self.value(inner, depth + 1)

        if isinstance(node, ast.Constant):
            return _literal(node.value, [_MAX_LITERAL_NODES])
        if isinstance(node, ast.Name):
            if node.id not in self.values:
                raise _Unsupported("name_binding_unavailable")
            self.event("name_read", node, name=node.id, definition_line=self.definitions[node.id])
            return self.values[node.id]
        if isinstance(node, ast.Attribute):
            if (not isinstance(node.value, ast.Name) or node.value.id != self.receiver_name
                    or node.attr.startswith("__")):
                raise _Unsupported("dynamic_attribute")
            if node.attr not in self.state:
                raise _Unsupported("receiver_attribute_unavailable")
            value = self.state[node.attr]
            if node.attr not in self.used_attrs:
                self.used_attrs[node.attr] = repr(value)
            self.event("receiver_read", node, attribute=node.attr)
            return value
        if isinstance(node, (ast.List, ast.Tuple)) and len(node.elts) <= _MAX_CONTAINER:
            items = [visit(item) for item in node.elts]
            # Recheck expanded literal size even when local aliases were reused.
            return _literal(tuple(items) if isinstance(node, ast.Tuple) else items, [_MAX_LITERAL_NODES])
        if isinstance(node, ast.Dict) and len(node.keys) <= _MAX_CONTAINER:
            values = {}
            for key_node, value_node in zip(node.keys, node.values, strict=True):
                if key_node is None:
                    raise _Unsupported("dynamic_mapping_expansion")
                key = visit(key_node)
                value = visit(value_node)
                if not _scalar(key):
                    raise _Unsupported("mapping_key_outside_scalar_domain")
                values[key] = value
            return _literal(values, [_MAX_LITERAL_NODES])
        if isinstance(node, ast.UnaryOp):
            value = visit(node.operand)
            if isinstance(node.op, ast.Not):
                return not value
            if isinstance(node.op, ast.USub) and type(value) is int:
                return -value
            raise _Unsupported("unsupported_unary_expression")
        if isinstance(node, ast.BoolOp):
            for index, item in enumerate(node.values):
                value = visit(item)
                if bool(value) != isinstance(node.op, ast.And):
                    self.skip(node.values[index + 1:], "short_circuit")
                    return value
            return value
        if isinstance(node, ast.IfExp):
            choice = bool(visit(node.test))
            self.event("predicate", node.test, passed=choice)
            self.skip([node.orelse if choice else node.body], "unselected_expression")
            return visit(node.body if choice else node.orelse)
        if isinstance(node, ast.Compare) and len(node.ops) == len(node.comparators) == 1:
            return _comparison(node.ops[0], visit(node.left), visit(node.comparators[0]), node)
        if isinstance(node, ast.Subscript):
            body, key = visit(node.value), visit(node.slice)
            kind = type(body)
            if kind is not dict and kind is not list and kind is not tuple and kind is not str:
                raise _Unsupported("unsupported_subscript")
            try:
                return body[key]
            except (KeyError, IndexError, TypeError) as exc:
                raise _KnownException(type(exc).__name__, node) from None
        if isinstance(node, ast.Call):
            raise _Unsupported("reachable_call_requires_external_semantics")
        raise _Unsupported("unsupported_reachable_expression")

    def body(self, statements, depth=0):
        if depth > _MAX_LITERAL_DEPTH:
            raise _Unsupported("statement_depth_limit")
        for index, node in enumerate(statements):
            self.step()
            if isinstance(node, ast.Assign):
                if (len(node.targets) != 1 or not isinstance(node.targets[0], ast.Name)
                        or node.targets[0].id == self.receiver_name):
                    raise _Unsupported("unsupported_assignment_target")
                name = node.targets[0].id
                self.values[name] = self.value(node.value)
                self.definitions[name] = node.lineno
                self.event("assignment", node, name=name)
            elif isinstance(node, ast.If):
                choice = bool(self.value(node.test))
                self.event("predicate", node.test, passed=choice)
                self.skip(node.orelse if choice else node.body, "unselected_branch")
                outcome = self.body(node.body if choice else node.orelse, depth + 1)
                if outcome is not None:
                    self.skip(statements[index + 1:], "after_return")
                    return outcome
            elif isinstance(node, ast.Return):
                value = repr(self.value(node.value)) if node.value is not None else "None"
                if len(value) > 120:
                    raise _Unsupported("outcome_size_limit")
                self.event("return", node)
                self.skip(statements[index + 1:], "after_return")
                return {"kind": "return_value", "value": value}
            elif isinstance(node, ast.Raise):
                raise _Unsupported("reachable_raise_requires_exception_semantics")
            elif not isinstance(node, ast.Pass):
                raise _Unsupported("unsupported_reachable_statement")
        return None


def analyze_path(operation, bindings, *, receiver_name=None, receiver_state=None):
    """Return a conditional outcome, its path trace, or an explicit abstention."""
    path = None
    outcome = None
    reason = ""
    try:
        if not isinstance(operation, ast.FunctionDef):
            raise _Unsupported("ordinary_function_required")
        positional = [*operation.args.posonlyargs, *operation.args.args]
        if receiver_name is not None and (type(receiver_name) is not str or not positional
                                          or receiver_name != positional[0].arg):
            raise _Unsupported("invalid_receiver_name")
        # Some nodes change the scope or callable kind even on an unselected branch.
        for index, node in enumerate(ast.walk(operation)):
            if index >= _MAX_AST_NODES:
                raise _Unsupported("syntax_node_limit")
            if isinstance(node, (ast.Global, ast.Nonlocal, ast.Yield, ast.YieldFrom)):
                raise _Unsupported("unsupported_function_scope")
        path = _Path(bindings, receiver_name, {} if receiver_state is None else receiver_state)
        parameters = {argument.arg for argument in (*positional, *operation.args.kwonlyargs)}
        parameters.update(arg.arg for arg in (operation.args.vararg, operation.args.kwarg) if arg is not None)
        if path.values.keys() - parameters:
            raise _Unsupported("binding_outside_parameters")
        body = operation.body[1:] if ast.get_docstring(operation) is not None else operation.body
        try:
            outcome = path.body(body)
        except _KnownException as exc:
            path.event("raises", exc.node, exception=exc.name)
            outcome = {"kind": "raises", "value": exc.name}
        if outcome is None:
            raise _Unsupported("implicit_return_not_modeled")
    except _Unsupported as exc:
        reason = str(exc)
    return {
        "status": "evaluated" if outcome is not None else "unsupported",
        "reason": reason,
        "outcome": outcome,
        "trace": path.trace if path else [],
        "receiver_assumptions": [
            {"attribute": name, "value": value} for name, value in path.used_attrs.items()
        ] if path else [],
        "skipped_ranges": path.skipped if path else [],
    }
