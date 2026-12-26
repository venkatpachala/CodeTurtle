"""Syntactic Python definition identities for navigation, never dispatch proof."""
import ast
from collections import defaultdict

FUNCTION = (ast.FunctionDef, ast.AsyncFunctionDef)
DEFINITION = (*FUNCTION, ast.ClassDef)


def first_line(node):
    return min([node.lineno, *(d.lineno for d in node.decorator_list)])


def overloads(tree):
    """Recognize imported, unshadowed typing markers on declaration stubs only."""
    aliases = {}
    bindings = defaultdict(list)
    for item in ast.walk(tree):
        if isinstance(item, (ast.ImportFrom, ast.Import)):
            for alias in item.names:
                name = alias.asname or alias.name.split('.')[0]
                bindings[name].append(item)
                if item not in tree.body:
                    continue
                if isinstance(item, ast.ImportFrom):
                    if alias.name == '*':
                        return set()
                    if not item.level and item.module in ('typing', 'typing_extensions') and alias.name == 'overload':
                        aliases[name] = name
                elif alias.name in ('typing', 'typing_extensions'):
                    aliases[name + '.overload'] = name
        elif isinstance(item, ast.Name) and isinstance(item.ctx, (ast.Store, ast.Del)):
            bindings[item.id].append(item)
        elif isinstance(item, DEFINITION):
            bindings[item.name].append(item)
        elif isinstance(item, ast.arg):
            bindings[item.arg].append(item)
        elif isinstance(item, ast.ExceptHandler) and item.name:
            bindings[item.name].append(item)
    declarations = set()
    for node in ast.walk(tree):
        if not isinstance(node, FUNCTION) or len(node.body) != 1:
            continue
        body = node.body[0]
        if not (isinstance(body, ast.Pass) or isinstance(body, ast.Expr)
                and isinstance(body.value, ast.Constant) and body.value.value is Ellipsis):
            continue
        for decorator in node.decorator_list:
            key = decorator.id if isinstance(decorator, ast.Name) else (
                decorator.value.id + '.' + decorator.attr if isinstance(decorator, ast.Attribute)
                and isinstance(decorator.value, ast.Name) else '')
            root = aliases.get(key)
            if root and len(bindings[root]) == 1 and bindings[root][0].lineno < node.lineno:
                declarations.add(node)
    return declarations


def definitions_by_name(tree):
    """Keep exact lexical scope, recording declarations separately from bodies."""
    stubs = overloads(tree)
    runtime, declarations = defaultdict(list), defaultdict(list)

    def walk(parent, prefix):
        for child in ast.iter_child_nodes(parent):
            if isinstance(child, DEFINITION):
                name = prefix + child.name
                (declarations if child in stubs else runtime)[name].append(child)
                walk(child, name + '.')
            else:
                walk(child, prefix)
    walk(tree, '')
    for name, nodes in declarations.items():
        # A declaration after the implementation replaces its runtime binding.
        if runtime.get(name) and nodes[-1].lineno > runtime[name][-1].lineno:
            runtime[name] = []
    return runtime, declarations


def signature(node):
    """Ordered parameter names, binding kind and default syntax, never evaluated."""
    if not isinstance(node, FUNCTION):
        return []
    args = node.args
    positional = [*args.posonlyargs, *args.args]
    defaults = [None] * (len(positional) - len(args.defaults)) + args.defaults
    rows = [(arg, 'posonly' if arg in args.posonlyargs else 'positional', default)
            for arg, default in zip(positional, defaults)]
    if args.vararg:
        rows.append((args.vararg, 'varargs', None))
    rows.extend((arg, 'keyword', default) for arg, default in zip(args.kwonlyargs, args.kw_defaults))
    if args.kwarg:
        rows.append((args.kwarg, 'kwargs', None))
    return [{'name': arg.arg, 'kind': kind,
             'default': ast.unparse(default) if default is not None else None}
            for arg, kind, default in rows]


def signature_delta(before, after):
    old, new = ({p['name']: p for p in signature(node)} for node in (before, after))
    positional = lambda items: [k for k,v in items.items() if v['kind'] in ('positional','posonly')]
    return {'added': [k for k in new if k not in old], 'removed': [k for k in old if k not in new],
            'changed_defaults': [k for k in new if k in old and old[k]['default'] != new[k]['default']],
            'kind_changes': [k for k in new if k in old and old[k]['kind'] != new[k]['kind']],
            'positional_rebinding': [[a,b] for a,b in zip(positional(old), positional(new)) if a != b]}


def symbol_identity(snapshot, source, name, node, declaration='implementation'):
    import hashlib
    import json
    if (source.snapshot_id != snapshot.id or source.revision_sha != snapshot.revision(source.side)
            or hashlib.sha256(source.content).hexdigest() != source.content_sha256):
        raise ValueError('invalid operation source')
    group = [snapshot.repository_identity, source.revision_sha, source.side, source.path, name,
             source.content_sha256]
    def digest(fields):
        return hashlib.sha256(json.dumps(fields, sort_keys=True).encode()).hexdigest()
    signature_hash = digest(ast.dump(node.args) if isinstance(node, FUNCTION) else signature(node))
    detail = [type(node).__name__, declaration, first_line(node), node.end_lineno, signature_hash]
    return dict(id=digest(group + detail), group=digest(group), scope=name.rpartition('.')[0],
                symbol=name, kind=detail[0], declaration=declaration, first=detail[2], last=detail[3],
                signature_hash=signature_hash, file_hash=source.content_sha256, side=source.side,
                path=source.path, revision=source.revision_sha, repository=snapshot.repository_identity)
