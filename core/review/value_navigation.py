"""Directional Python value navigation over one authenticated source tree.

These records identify syntax to read. Branch feasibility, alias equivalence,
and runtime receiver identity remain unresolved.
"""

import ast
from bisect import bisect_left
from dataclasses import dataclass
from itertools import islice

from core.intelligence.python_symbols import DEFINITION, FUNCTION, definitions_by_name, first_line
from core.repository_knowledge.graph_artifacts import GraphUnavailable, check_deadline


_SCOPE_BOUNDARIES = (*DEFINITION, ast.Lambda, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)
_MAX_NODES = 4096
_MAX_OPERATIONS = 32
_MAX_SEEDS = 8
_MAX_LEADS = 16


@dataclass(frozen=True)
class ValueSeed:
    name: str
    kind: str
    anchor: int
    source_end_line: int
    via_line: int | None = None


@dataclass(frozen=True)
class ConsumerLead:
    symbol: str
    start_line: int
    end_line: int
    line: int
    seed: ValueSeed
    use: str
    runtime_dispatch: str = 'unestablished'


def _function(definitions, symbol):
    found = definitions.get(symbol, ())
    if len(found) == 1 and isinstance(found[0], FUNCTION):
        return found[0]
    return None


def _own_body(operation, deadline):
    """Return AST rows with parents, excluding separately scoped code."""
    pending = [(node, operation) for node in reversed(operation.body)]
    rows = []
    while pending and len(rows) < _MAX_NODES:
        check_deadline(deadline)
        node, parent = pending.pop()
        if isinstance(node, _SCOPE_BOUNDARIES):
            continue
        rows.append((node, parent))
        # Include non-positioned structural nodes, for example match_case.
        # Position checks below apply only to statements and reads.
        pending.extend((kid, node) for kid in reversed(list(ast.iter_child_nodes(node))))
    # A partial traversal cannot exclude rebindings later in the operation.
    return [] if pending else rows


def _receiver(operation, owner, *, deadline):
    if owner is None or operation not in owner.body or operation.decorator_list:
        return None
    positional = operation.args.posonlyargs + operation.args.args
    if not positional:
        return None
    receiver = positional[0].arg
    # Refuse a receiver that can mean a different local binding. A nested
    # definition can also bind this name even though its body is out of scope.
    for nr, node in enumerate(ast.walk(operation)):
        if nr >= _MAX_NODES:
            return None
        check_deadline(deadline)
        if ((isinstance(node, ast.Name) and node.id == receiver and isinstance(node.ctx, (ast.Store, ast.Del)))
                or (isinstance(node, DEFINITION) and node.name == receiver)
                or (isinstance(node, (ast.Global, ast.Nonlocal)) and receiver in node.names)
                or (isinstance(node, (ast.ExceptHandler, ast.MatchAs, ast.MatchStar)) and node.name == receiver)
                or (isinstance(node, ast.MatchMapping) and node.rest == receiver)
                or (isinstance(node, ast.alias) and (node.asname or node.name.split('.')[0]) == receiver)):
            return None
    return receiver


def _owner(definitions, symbol):
    owner_name = symbol.rpartition('.')[0]
    matches = definitions.get(owner_name, ())
    return matches[0] if len(matches) == 1 and isinstance(matches[0], ast.ClassDef) else None


def _attribute(node, receiver):
    return (receiver is not None and isinstance(node, ast.Attribute)
            and isinstance(node.value, ast.Name) and node.value.id == receiver)


def _line_matches(node, changed):
    index = bisect_left(changed, node.lineno)
    return index < len(changed) and changed[index] <= node.end_lineno


def _changed_guard(node, parents, changed):
    parent = parents.get(node)
    while parent is not None:
        if isinstance(parent, (ast.If, ast.While)) and _line_matches(parent.test, changed):
            return True
        parent = parents.get(parent)
    return False


def changed_value_seeds(tree, symbol, changed_lines, *, deadline=None):
    """Select changed assignment targets or targets under a changed guard."""
    check_deadline(deadline)
    changed = sorted(set(changed_lines))
    if not changed:
        return ()
    definitions, _ = definitions_by_name(tree)
    operation = _function(definitions, symbol)
    if operation is None:
        return ()
    rows = _own_body(operation, deadline)
    parents = dict(rows)
    receiver = _receiver(operation, _owner(definitions, symbol), deadline=deadline)
    seeds = []
    for node, _ in rows:
        check_deadline(deadline)
        if isinstance(node, ast.Assign):
            targets = node.targets
        elif isinstance(node, (ast.AnnAssign, ast.AugAssign)) and node.value is not None:
            targets = (node.target,)
        else:
            continue
        if not (_line_matches(node, changed) or _changed_guard(node, parents, changed)):
            continue
        for target in targets:
            if _attribute(target, receiver):
                seeds.append(ValueSeed(target.attr, 'receiver_attribute', node.lineno, node.end_lineno))
            elif isinstance(target, ast.Name) and target.id != receiver:
                seeds.append(ValueSeed(target.id, 'local', node.lineno, node.end_lineno))
            if len(seeds) == _MAX_SEEDS:
                return _receiver_seeds(seeds, operation, rows, receiver, deadline)
    return _receiver_seeds(seeds, operation, rows, receiver, deadline)


_USE_ORDER = {'receiver_and_value_forwarded': 0, 'condition': 1, 'return': 2, 'call_argument': 3, 'read': 4}


def _use(node, parents, receiver):
    current = node
    while (parent := parents.get(current)) is not None:
        if isinstance(parent, (ast.If, ast.While)) and parent.test is current:
            return 'condition'
        if isinstance(parent, ast.Return):
            return 'return'
        if isinstance(parent, ast.Call) and parent.func is not current:
            arguments = (*parent.args, *(item.value for item in parent.keywords))
            if receiver and any(isinstance(arg, ast.Name) and arg.id == receiver for arg in arguments):
                return 'receiver_and_value_forwarded'
            return 'call_argument'
        current = parent
    return 'read'


def _local_reads(seed, operation, rows, parents):
    # Limit an ordinary local value to subsequent loads before the next
    # unconditional direct write/delete. Branch-local writes remain uncertain.
    def matches(node):
        return isinstance(node, ast.Name) and node.id == seed.name

    stores = [node.lineno for node, parent in rows if matches(node)
                      and isinstance(node.ctx, (ast.Store, ast.Del))
                      and isinstance(parent, (ast.Assign, ast.AugAssign, ast.AnnAssign, ast.Delete))
                      and parents.get(parent) is operation
                      and node.lineno > seed.source_end_line]
    for node, parent in rows:
        if (matches(node) and node.lineno > seed.source_end_line
                and isinstance(node.ctx, (ast.Store, ast.Del))
                and isinstance(parent, (ast.Tuple, ast.List, ast.Starred, ast.For, ast.AsyncFor,
                                        ast.withitem, ast.NamedExpr))):
            stores.append(node.lineno)
    for statement in operation.body:
        if statement.lineno <= seed.source_end_line:
            continue
        if isinstance(statement, (ast.Import, ast.ImportFrom)):
            if any((alias.asname or (alias.name.split('.')[0] if isinstance(statement, ast.Import)
                                    else alias.name)) == seed.name or alias.name == '*'
                   for alias in statement.names):
                stores.append(statement.lineno)
        elif isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if statement.name == seed.name:
                stores.append(statement.lineno)
    next_store = min(stores, default=float('inf'))
    return (node for node, _ in rows if matches(node) and isinstance(node.ctx, ast.Load)
            and seed.source_end_line < node.lineno < next_store)


def _receiver_seeds(seeds, operation, rows, receiver, deadline):
    """Follow one direct local-to-receiver assignment within the operation."""
    if receiver is None:
        return tuple(seeds)
    parents = dict(rows)
    projected = [seed for seed in seeds if seed.kind == 'receiver_attribute']
    for seed in seeds:
        if seed.kind != 'local':
            continue
        for read in _local_reads(seed, operation, rows, parents):
            check_deadline(deadline)
            parent = parents[read]
            if isinstance(parent, (ast.Assign, ast.AnnAssign)) and parent.value is read:
                targets = parent.targets if isinstance(parent, ast.Assign) else (parent.target,)
                for target in targets:
                    if _attribute(target, receiver):
                        projected.append(ValueSeed(target.attr, 'receiver_attribute', seed.anchor,
                                                   seed.source_end_line, parent.lineno))
                    if len(projected) >= _MAX_SEEDS:
                        return tuple(projected[:_MAX_SEEDS])
    return tuple(dict.fromkeys(projected + seeds))[:_MAX_SEEDS]


def receiver_anchors(tree, symbol, changed, requested, *, deadline=None):
    """Bind an unchanged assignment only through a changed guard or def-use link.

    A direct receiver write under a changed guard is its own seed. A local
    projected onto the receiver records the exact assignment in via_line.
    Do not infer uniqueness from a truncated seed catalog.
    """
    seeds = changed_value_seeds(tree, symbol, changed, deadline=deadline)
    if len(seeds) >= _MAX_SEEDS:
        raise GraphUnavailable('value_navigation_operation_limit')
    return tuple(sorted((seed for seed in seeds if seed.kind == 'receiver_attribute'
                         and requested == (seed.via_line or seed.anchor)),
                        key=lambda seed: (seed.anchor, seed.name)))


def receiver_field_operation(tree, field, changed, line, deadline):
    """Resolve a field query only at the authenticated write of that field."""
    owner, _, attribute = field.rpartition('.')
    definitions, _ = definitions_by_name(tree)
    possible = []
    for symbol in definitions:
        check_deadline(deadline)
        if symbol.rpartition('.')[0] != owner:
            continue
        function = _function(definitions, symbol)
        if function is None or not function.lineno <= line <= function.end_lineno:
            continue
        anchored = receiver_anchors(tree, symbol, changed, line, deadline=deadline)
        if len(anchored) == 1 and anchored[0].name == attribute:
            possible.append((symbol, anchored))
    return possible[0] if len(possible) == 1 else None


def consumer_leads(tree, symbol, seeds, *, deadline=None):
    """Find distinct local or same-class operation windows on the seed's side.

    Callers must use exactly the source tree used to derive the seeds. They
    still authenticate every returned operation window through EvidenceView.
    """
    check_deadline(deadline)
    definitions, _ = definitions_by_name(tree)
    operation = _function(definitions, symbol)
    seeds = tuple(islice(seeds, _MAX_SEEDS))
    if operation is None or not seeds:
        return ()
    owner = _owner(definitions, symbol)
    targets = [(symbol, operation)]
    operations_omitted = False
    if owner is not None and any(seed.kind == 'receiver_attribute' for seed in seeds):
        prefix = symbol.rpartition('.')[0]
        for node in owner.body:
            check_deadline(deadline)
            if isinstance(node, FUNCTION) and node is not operation:
                name = prefix + '.' + node.name
                if _function(definitions, name) is node:
                    if len(targets) >= _MAX_OPERATIONS:
                        operations_omitted = True
                        break
                    targets.append((name, node))
    leads = []
    for name, target in targets:
        rows = _own_body(target, deadline)
        if not rows:
            continue
        parents = dict(rows)
        receiver = _receiver(target, owner, deadline=deadline)
        for seed in seeds:
            check_deadline(deadline)
            if seed.kind == 'local' and target is operation:
                readings = _local_reads(seed, operation, rows, parents)
            elif seed.kind == 'receiver_attribute' and receiver is not None:
                readings = (node for node, _ in rows if _attribute(node, receiver)
                            and node.attr == seed.name and isinstance(node.ctx, ast.Load)
                            and (target is not operation or node.lineno > (seed.via_line or seed.source_end_line)))
            else:
                continue
            ranked = ((_use(node, parents, receiver), node.lineno) for node in readings)
            best = min(ranked, key=lambda row: (_USE_ORDER[row[0]], row[1]), default=None)
            if best is not None:
                use, line = best
                leads.append(ConsumerLead(name, first_line(target), target.end_lineno, line, seed, use))
    leads.sort(key=lambda lead: (lead.symbol == symbol, _USE_ORDER[lead.use], lead.start_line, lead.seed.anchor))
    if not leads and operations_omitted:
        raise GraphUnavailable('value_navigation_operation_limit')
    return tuple(leads[:_MAX_LEADS])
