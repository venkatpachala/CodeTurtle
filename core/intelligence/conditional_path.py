"""Analyze one bounded Python path under exact, explicit literal assumptions.

The caller supplies a complete, authenticated operation and established
argument binding. This models its selected body only. In particular, assuming
an attribute read yields a built-in dictionary neither proves receiver
feasibility nor resolves its initialization, descriptor, or public contract.
"""
from __future__ import annotations

import ast
import operator
import re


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

_INTEGER_OPERATIONS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: operator.pow,
    ast.LShift: operator.lshift, ast.RShift: operator.rshift,
}
_STATIC_BUILTINS = frozenset({"int", "str", "len", "hex", "sum", "enumerate", "reversed"})
_FORMAT_SPEC = re.compile(r"[<>^]?[0-9]{0,2}[bdxsX]?")


def _bounded_result(value):
    if (type(value) is int and value.bit_length() > 48) or (type(value) is str and len(value) > 256):
        raise _Unsupported("computed_value_limit")
    return value


def _binary(node, left, right):
    kind = type(node.op)
    if kind is ast.Add and type(left) is str and type(right) is str:
        return _bounded_result(left + right)
    if kind not in _INTEGER_OPERATIONS or type(left) is not int or type(right) is not int:
        raise _Unsupported("unsupported_binary_expression")
    if kind is ast.Pow and not 0 <= right <= 16:
        raise _Unsupported("exponent_outside_domain")
    if kind is ast.LShift or kind is ast.RShift:
        if right < 0:
            raise _KnownException("ValueError", node)
        if right > 32:
            raise _Unsupported("shift_outside_domain")
    try:
        return _bounded_result(_INTEGER_OPERATIONS[kind](left, right))
    except ZeroDivisionError:
        raise _KnownException("ZeroDivisionError", node) from None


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
    def __init__(self, bindings, receiver_name, state, builtin_names):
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
        self.builtin_names = builtin_names
        self.used_builtins = set()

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

    def assumed_builtin(self, name, node):
        if name not in self.builtin_names:
            raise _Unsupported("reachable_call_requires_external_semantics")
        self.used_builtins.add(name)
        self.event("builtin_assumption", node, name=name)

    def formatted(self, node, visit):
        spec = ""
        if node.format_spec is not None:
            parts = node.format_spec.values
            if len(parts) != 1 or not isinstance(parts[0], ast.Constant):
                raise _Unsupported("dynamic_format_spec")
            spec = parts[0].value
        if node.conversion != -1 or not _FORMAT_SPEC.fullmatch(spec):
            raise _Unsupported("unsupported_format_spec")
        value = visit(node.value)
        if type(value) not in (int, str):
            raise _Unsupported("unsupported_format_value")
        try:
            formatted = format(value, spec)
        except ValueError:
            raise _KnownException("ValueError", node) from None
        return _bounded_result(formatted)

    def enumerated(self, node, visit):
        """Produce only the bounded enumerate sequence admitted for a sum."""
        if (not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name)
                or node.func.id != "enumerate" or node.keywords or len(node.args) != 1):
            raise _Unsupported("unsupported_comprehension_iterable")
        self.assumed_builtin("enumerate", node)
        argument = node.args[0]
        reverse = (isinstance(argument, ast.Call) and isinstance(argument.func, ast.Name)
                   and argument.func.id == "reversed" and not argument.keywords and len(argument.args) == 1)
        if reverse:
            self.assumed_builtin("reversed", argument)
            argument = argument.args[0]
        items = visit(argument)
        if type(items) not in (list, tuple):
            raise _Unsupported("unsupported_comprehension_iterable")
        return enumerate(reversed(items) if reverse else items)

    def sum_generator(self, generator, visit):
        if len(generator.generators) != 1:
            raise _Unsupported("unsupported_comprehension")
        clause = generator.generators[0]
        if (clause.is_async or clause.ifs or not isinstance(clause.target, ast.Tuple)
                or len(clause.target.elts) != 2 or not all(isinstance(n, ast.Name) for n in clause.target.elts)):
            raise _Unsupported("unsupported_comprehension")
        names = [n.id for n in clause.target.elts]
        if len(set(names)) != 2 or self.receiver_name in names:
            raise _Unsupported("unsupported_comprehension_target")
        items = self.enumerated(clause.iter, visit)
        outer_values, outer_definitions = self.values, self.definitions
        self.values, self.definitions = outer_values.copy(), outer_definitions.copy()
        try:
            total = 0
            for index, item in items:
                self.step()
                self.values.update(zip(names, (index, item), strict=True))
                self.definitions.update(dict.fromkeys(names, clause.target.lineno))
                value = visit(generator.elt)
                if type(value) is not int:
                    raise _Unsupported("unsupported_sum_value")
                total = _bounded_result(total + value)
            return total
        finally:
            self.values, self.definitions = outer_values, outer_definitions

    def call(self, node, visit):
        if node.keywords:
            raise _Unsupported("reachable_call_requires_external_semantics")
        if isinstance(node.func, ast.Attribute) and node.func.attr == "upper" and not node.args:
            value = visit(node.func.value)
            if type(value) is str:
                return _bounded_result(value.upper())
        if not isinstance(node.func, ast.Name) or len(node.args) != 1:
            raise _Unsupported("reachable_call_requires_external_semantics")
        name = node.func.id
        self.assumed_builtin(name, node)
        arg = node.args[0]
        if name == "sum" and isinstance(arg, ast.GeneratorExp):
            return self.sum_generator(arg, visit)
        value = visit(arg)
        if name == "len" and type(value) in (str, tuple, list, dict):
            return len(value)
        if name == "hex" and type(value) is int:
            return hex(value)
        if name == "str" and type(value) in (str, int, bool, type(None)):
            return str(value)
        if name == "int" and type(value) in (int, bool, str):
            try:
                converted = int(value)
            except ValueError:
                raise _KnownException("ValueError", node) from None
            return _bounded_result(converted)
        raise _Unsupported("unsupported_builtin_input")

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
        if isinstance(node, ast.BinOp):
            return _binary(node, visit(node.left), visit(node.right))
        if isinstance(node, ast.JoinedStr):
            return _bounded_result("".join(visit(part) for part in node.values))
        if isinstance(node, ast.FormattedValue):
            return self.formatted(node, visit)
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
        if isinstance(node, ast.Slice):
            bounds = [visit(part) if part is not None else None for part in (node.lower, node.upper, node.step)]
            if any(part is not None and type(part) is not int for part in bounds):
                raise _Unsupported("unsupported_slice_bound")
            return slice(*bounds)
        if isinstance(node, ast.Subscript):
            body, key = visit(node.value), visit(node.slice)
            kind = type(body)
            if kind is not dict and kind is not list and kind is not tuple and kind is not str:
                raise _Unsupported("unsupported_subscript")
            try:
                return body[key]
            except (KeyError, IndexError, TypeError, ValueError) as exc:
                raise _KnownException(type(exc).__name__, node) from None
        if isinstance(node, ast.Call):
            return self.call(node, visit)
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


def analyze_path(operation, bindings, *, receiver_name=None, receiver_state=None, builtin_names=()):
    """Return a conditional outcome, its path trace, or an explicit abstention.

    Named built-ins are disabled by default. An offline caller may assume
    specific built-in identities after inspecting the enclosing module.
    """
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
        builtin_names = frozenset(builtin_names)
        if builtin_names - _STATIC_BUILTINS:
            raise _Unsupported("unsupported_builtin_assumption")
        shadowed = {arg.arg for arg in ast.walk(operation.args) if isinstance(arg, ast.arg)}
        # Some nodes change the scope or callable kind even on an unselected branch.
        for index, node in enumerate(ast.walk(operation)):
            if index >= _MAX_AST_NODES:
                raise _Unsupported("syntax_node_limit")
            if isinstance(node, (ast.Global, ast.Nonlocal, ast.Yield, ast.YieldFrom)):
                raise _Unsupported("unsupported_function_scope")
            if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
                shadowed.add(node.id)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                shadowed.add(node.name)
            elif isinstance(node, ast.alias):
                shadowed.add(node.asname or node.name.split(".")[0])
            elif isinstance(node, ast.ExceptHandler):
                shadowed.add(node.name)
            elif isinstance(node, (ast.MatchAs, ast.MatchStar)):
                shadowed.add(node.name)
            elif isinstance(node, ast.MatchMapping):
                shadowed.add(node.rest)
        path = _Path(bindings, receiver_name, {} if receiver_state is None else receiver_state,
                     builtin_names - shadowed)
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
        "builtin_assumptions": sorted(path.used_builtins) if path else [],
    }
