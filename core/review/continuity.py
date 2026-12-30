"""Bundle-local memory of delivered source IDs. Slices are non-citable leads."""
import ast
import hashlib
import textwrap


class DiscoveryMemory:
    def __init__(self, view):
        self.view = view
        self.delivered = {}

    def remember(self, packet):
        if self.view is None:
            return
        for row in packet.get('changed_source') or ():
            obs = self.view.observations.get(row['id'])
            if (obs and obs.model_dump(mode='json') == row
                    and self.view.authenticate(obs, (obs.path,))):
                self.delivered[obs.id] = (obs.path, obs.scope_symbol, obs.revision_side)

    def producers(self, package):
        owner, _, method = package['symbol'].rpartition('.')
        if not owner or method == '__init__' or self.view is None:
            return []
        path = package['path']
        target = owner + '.__init__'
        admission = package['investigation']['evidence_admission']
        windows = {}
        for operation in admission['operations']:
            side = operation['side']
            ids = [key for key, identity in self.delivered.items()
                   if identity == (path, target, side)]
            if len(ids) != 1:
                return []
            source = self.view.observations.get(ids[0])
            consumer = self.view.observations.get(operation['observation_id'])
            if not source or not consumer or consumer.scope_symbol != package['symbol']:
                return []
            if any(o.scope != 'python_function' or o.revision_side != side
                   or o.snapshot_id != self.view.snapshot.id or not self.view.authenticate(o, (path,))
                   for o in (source, consumer)):
                return []
            window = producer_window(source, consumer)
            if not window:
                return []
            windows[side] = window
        if set(windows) != {'base', 'head'} or not (
                set(windows['base']['attributes']) & set(windows['head']['attributes'])):
            return []
        return [windows['base'], windows['head']]


def _method(text):
    try:
        node, = ast.parse(textwrap.dedent(text)).body
    except (SyntaxError, ValueError, RecursionError):
        return None
    if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) or node.decorator_list:
        return None
    args = node.args.posonlyargs + node.args.args
    for child in ast.walk(node):
        if child is node:
            continue
        if isinstance(child, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda,
                              ast.comprehension, ast.Global, ast.Nonlocal)):
            return None
        if isinstance(child, ast.Name) and child.id == 'self' and not isinstance(child.ctx, ast.Load):
            return None
        if isinstance(child, (ast.ExceptHandler, ast.MatchAs, ast.MatchStar)) and child.name == 'self':
            return None
        if isinstance(child, ast.MatchMapping) and child.rest == 'self':
            return None
        if isinstance(child, ast.alias) and (child.asname or child.name.split('.')[0]) == 'self':
            return None
    return node if args and args[0].arg == 'self' else None


def _attributes(statement, context):
    return {n.attr for n in ast.walk(statement)
            if isinstance(n, ast.Attribute) and isinstance(n.ctx, context)
            and isinstance(n.value, ast.Name) and n.value.id == 'self'}


def producer_window(source, consumer):
    """Contiguous top-level statements including guards and direct local writes."""
    producer, reader = _method(source.text), _method(consumer.text)
    if not producer or not reader:
        return None
    uses = _attributes(reader, ast.Load)
    stores = [(stmt, _attributes(stmt, ast.Store) & uses) for stmt in producer.body]
    names = set().union(*(attrs for _, attrs in stores))
    if not names:
        return None
    relevant = [stmt for stmt, attrs in stores if attrs]
    # Backwards may-dependence, retaining earlier terminal branches. No
    # inference about which branch executes or whether the receiver escapes.
    needed = set()
    for stmt in reversed(producer.body[:producer.body.index(relevant[-1]) + 1]):
        nodes = tuple(ast.walk(stmt))
        writes = {n.id for n in nodes if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
        if (stmt in relevant or writes & needed
                or any(isinstance(n, (ast.Return, ast.Raise)) for n in nodes)):
            if stmt not in relevant:
                relevant.append(stmt)
            needed.update(n.id for n in nodes if isinstance(n, ast.Name)
                          and isinstance(n.ctx, ast.Load) and n.id != 'self')
    start = min(stmt.lineno for stmt in relevant)
    end = max(stmt.end_lineno for stmt in relevant)
    first, last = source.start_line + start - 1, source.start_line + end - 1
    text = '\n'.join(source.text.splitlines()[start-1:end])
    omitted = [[a, b] for a, b in ((source.start_line, first-1), (last+1, source.end_line)) if a <= b]
    return dict(parent_id=source.id, consumer_id=consumer.id, path=source.path,
                revision_sha=source.revision_sha, snapshot_id=source.snapshot_id, side=source.revision_side,
                start_line=first, end_line=last, text=text, sha256=hashlib.sha256(text.encode()).hexdigest(),
                partial=True, omitted=omitted, attributes=sorted(names), dispatch='unresolved')
