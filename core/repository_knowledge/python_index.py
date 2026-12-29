"""Review-scoped Python syntax and references over authenticated Git snapshots."""
from __future__ import annotations

import ast
from collections import OrderedDict, defaultdict
from dataclasses import dataclass
from functools import cached_property
from itertools import chain
import hashlib
from pathlib import PurePosixPath
from threading import RLock

from core.input.impact import context_path
from core.input.snapshot import InputError, SourceRead
from core.intelligence.python_symbols import FUNCTION, definitions_by_name
from core.repository_knowledge.graph_artifacts import GraphUnavailable, check_deadline, inventory_paths


@dataclass(frozen=True)
class PythonSyntax:
    tree: ast.Module

    @cached_property
    def definitions(self):
        return definitions_by_name(self.tree)

    @cached_property
    def call_sites(self):
        """File-local call syntax. Bind imports only when querying a revision."""
        result = []
        scopes = [(node.name, node) for node in self.tree.body if isinstance(node, FUNCTION)]
        scopes.extend((f'{owner.name}.{node.name}', node)
                      for owner in self.tree.body if isinstance(owner, ast.ClassDef)
                      for node in owner.body if isinstance(node, FUNCTION))
        for name, scope in sorted(scopes, key=lambda item: item[1].lineno):
            direct = {
                stmt.value for stmt in scope.body
                if isinstance(stmt, (ast.Assign, ast.AnnAssign, ast.Return))
            }
            nodes = list(reversed(scope.body))
            while nodes:
                node = nodes.pop()
                if isinstance(node, (ast.ClassDef, ast.Lambda, *FUNCTION)):
                    continue
                if isinstance(node, ast.Call):
                    result.append((name, scope, node, node in direct))
                nodes.extend(reversed(list(ast.iter_child_nodes(node))))
        return tuple(result)

    def binding_sites(self, qualified_name, deadline):
        from core.intelligence.call_binding import _scope_nodes
        from core.review.context_selection import _call_name

        definitions, _ = self.definitions
        parts = qualified_name.split('.')
        scope = self.tree
        scope_name = ''
        for n in range(len(parts)-1, 0, -1):
            prefix = '.'.join(parts[:n])
            matches = definitions.get(prefix, ())
            if matches:
                if len(matches) != 1:
                    return None, []
                scope, scope_name = matches[0], prefix
                break
        leaf = qualified_name[len(scope_name)+1:] if scope_name else qualified_name
        sites = []
        if isinstance(scope, FUNCTION):
            args = scope.args
            parameters = (*args.posonlyargs, *args.args, *args.kwonlyargs, args.vararg, args.kwarg)
            sites.extend(('parameter', arg) for arg in parameters if arg and arg.arg == leaf)
        for count, node in enumerate(_scope_nodes(scope.body)):
            check_deadline(deadline)
            if count >= 2500:
                return None, []
            if isinstance(node, (ast.Name, ast.Attribute)) and _call_name(node) == leaf:
                role = 'reference' if isinstance(node.ctx, ast.Load) else 'write' if isinstance(node.ctx, ast.Store) else 'delete'
                sites.append((role, node))
            elif isinstance(node, (ast.Import, ast.ImportFrom)) and any(
                (alias.asname or alias.name.split('.')[0]) == leaf for alias in node.names
            ):
                sites.append(('import', node))
        sites.sort(key=lambda record: (record[1].lineno, record[1].col_offset, record[0]))
        return scope, sites


@dataclass(frozen=True)
class PythonFile:
    source: SourceRead
    syntax: PythonSyntax


@dataclass(frozen=True)
class PythonReference:
    source: SourceRead
    first: int
    last: int
    line: int
    column: int
    scope: str
    target_path: str
    target_symbol: str
    kind: str


def authenticated_source(provider, snapshot, path, side):
    source = provider.read(snapshot, path, side)
    if (source.path != path or source.side != side or source.snapshot_id != snapshot.id
            or source.revision_sha != snapshot.revision(side)
            or hashlib.sha256(source.content).hexdigest() != source.content_sha256):
        raise ValueError('foreign source')
    return source


def explicit_import(tree, path, call_name, operation=None, *, qualified=False):
    """Return a module/member pair only for a uniquely declared lexical import."""
    from core.intelligence.call_binding import _explicit_member_write, _scope_binds
    from core.review.context_selection import _imports, _module, _shadowed

    root, *members = call_name.split('.')
    if not root or len(members) > (4 if qualified else 1):
        return None
    imports = _imports(tree, path)
    module, imported = imports.get(root, (None, None))
    if not module or (imported and members and not qualified):
        return None
    if operation is not None and (_shadowed(operation, root) or _scope_binds(operation.body, root)):
        return None
    declarations = [
        statement for statement in tree.body
        if isinstance(statement, (ast.Import, ast.ImportFrom))
        and any((alias.asname or alias.name.split('.')[0]) == root for alias in statement.names)
    ]
    if len(declarations) != 1 or _scope_binds(tree.body, root, allowed=declarations):
        return None
    declaration = declarations[0]
    if isinstance(declaration, ast.ImportFrom) and declaration.level:
        package = _module(path) if PurePosixPath(path).name == '__init__.py' else _module(path).rpartition('.')[0]
        if not package or declaration.level > len(package.split('.')):
            return None
    member_parts = ([imported] if imported else []) + members
    if not member_parts or any(
        _explicit_member_write(tree, alias, member_parts[0])
        for alias, binding in imports.items() if binding == (module, '')
    ):
        return None
    return module, '.'.join(member_parts)


class SnapshotPythonIndex:
    """Share file-local syntax by blob digest, scope all resolved facts to a side.

    The review coordinator serializes access through its retrieval lock.
    The index keeps a bounded hot set. It does not persist code or import modules.
    """

    def __init__(self, provider, snapshot, changed_paths=(), *, cache_size=16, scan_limit=48):
        self.provider = provider
        self.snapshot = snapshot
        self.changed_paths = frozenset(changed_paths)
        self.cache_size = cache_size
        self.scan_limit = scan_limit
        self.syntax = OrderedDict()
        self._lock = RLock()
        self._inventories = {}
        self.parsed = 0
        self.reused = 0

    def read(self, path, side, *, deadline=None, bounded=False):
        check_deadline(deadline)
        source = authenticated_source(self.provider, self.snapshot, path, side)
        return PythonFile(source, self.parse(source, deadline=deadline, bounded=bounded))

    def parse(self, source, *, deadline=None, bounded=False):
        """Accept only source already authenticated by read or the caller."""
        check_deadline(deadline)
        if len(source.content) > 64_000:
            if bounded:
                raise GraphUnavailable('value_navigation_source_limit')
            return PythonSyntax(ast.parse(source.content.decode('utf-8')))
        key = source.content_sha256
        with self._lock:
            check_deadline(deadline)
            if key in self.syntax:
                syntax = self.syntax[key]
                self.syntax.move_to_end(key)
                self.reused += 1
                return syntax
            syntax = PythonSyntax(ast.parse(source.content.decode('utf-8')))
            check_deadline(deadline)
            self.parsed += 1
            if self.cache_size:
                if len(self.syntax) >= self.cache_size:
                    self.syntax.popitem(last=False)
                self.syntax[key] = syntax
            return syntax

    def inventory(self, side, deadline=None):
        from core.review.context_selection import _module

        check_deadline(deadline)
        with self._lock:
            check_deadline(deadline)
            if side not in self._inventories:
                paths = inventory_paths(self.provider, self.snapshot, side)
                modules = defaultdict(list)
                for path in paths:
                    check_deadline(deadline)
                    if path.endswith('.py') and context_path(path):
                        modules[_module(path)].append(path)
                self._inventories[side] = (tuple(paths), dict(modules))
            return self._inventories[side]

    def unique_source_module(self, path, side, deadline=None):
        """Require an unambiguous top-level local Python source for bounded replay."""
        if getattr(self.provider, 'context_inventory_limited', False):
            return False
        module = path.removesuffix('.py')
        paths, modules = self.inventory(side, deadline)
        if modules.get(module) != [path]:
            return False
        for entry in paths:
            check_deadline(deadline)
            parts = PurePosixPath(entry).parts
            if parts[0] == 'src':
                parts = parts[1:]
            if not parts:
                continue
            root = parts[0]
            if root == module and (len(parts) == 1 or (
                len(parts) == 2 and parts[1].startswith('__init__.')
                and parts[1].endswith(('.so', '.pyd', '.pyc'))
            )):
                return False
            if len(parts) == 1 and root.startswith(f'{module}.') and root.endswith(('.so', '.pyd', '.pyc')):
                return False
        return True

    def resolve_import(self, origin, expression, deadline, *, operation=None, qualified=False):
        """Follow an explicit import and bounded package re-exports on one revision."""
        from core.intelligence.call_binding import _scope_binds

        if getattr(self.provider, 'context_inventory_limited', False):
            return None
        _, modules = self.inventory(origin.source.side, deadline)
        seen = set()
        for _ in range(4):
            binding = explicit_import(origin.syntax.tree, origin.source.path, expression, operation, qualified=qualified)
            if binding is None:
                return None
            module, symbol = binding
            matches = modules.get(module, ())
            if len(matches) != 1 or (matches[0], symbol) in seen:
                return None
            path = matches[0]
            seen.add((path, symbol))
            target = self.read(path, origin.source.side, deadline=deadline, bounded=True)
            definitions, declarations = target.syntax.definitions
            if symbol in definitions or symbol in declarations:
                body = target.syntax.tree.body
                prefix = []
                parts = symbol.split('.')
                for position, part in enumerate(parts):
                    prefix.append(part)
                    key = '.'.join(prefix)
                    nodes = definitions.get(key, ())
                    if (len(nodes) != 1 or nodes[0] not in body
                            or _scope_binds(body, part, allowed=(*nodes, *declarations.get(key, ())))):
                        return None
                    if position < len(parts) - 1 and not isinstance(nodes[0], ast.ClassDef):
                        return None
                    body = nodes[0].body
                return target, symbol
            if PurePosixPath(path).name != '__init__.py':
                return None
            origin, expression, operation = target, symbol, None
        return None

    def callers(self, target_path, target_symbol, side, deadline, *, direct_values=False):
        return self.references(target_path, target_symbol, side, deadline, direct_values=direct_values)

    def references(self, target_path, target_symbol, side, deadline, *, direct_values=False, callbacks=False, tests_only=False, command=None):
        """Find imported calls and, when requested, callable arguments on this side."""
        from core.change_units import unit_kind
        from core.repository_knowledge.callback_paths import additional_references, command_match, nested_references
        from core.review.context_selection import _call_name, _caller_span, _imports

        _, modules = self.inventory(side, deadline)
        paths = sorted((p for paths in modules.values() for p in paths
                        if p != target_path and (not tests_only or unit_kind(p) == 'test')),
                       key=lambda p: (unit_kind(p) == 'test', p in self.changed_paths, p))
        results = []
        locations = set()
        omitted = (len(paths) > self.scan_limit
                   or getattr(self.provider, 'context_inventory_limited', False))
        used = 0
        attempted = 0
        for path in paths[:self.scan_limit]:
            check_deadline(deadline)
            try:
                source = authenticated_source(self.provider, self.snapshot, path, side)
                used += len(source.content)
                if used > 2_000_000:
                    return results, True
                if b'import ' not in source.content:
                    continue
                syntax = self.parse(source, deadline=deadline, bounded=True)
                origin = PythonFile(source, syntax)
                text = source.content.decode('utf-8')
                imports = _imports(syntax.tree, path)
                destinations = {}
                sites = syntax.call_sites
                if callbacks and not direct_values:
                    sites = chain(sites, nested_references(syntax.tree, deadline))
                for scope_name, scope, node, direct in sites:
                    check_deadline(deadline)
                    if direct_values and not direct:
                        continue
                    expressions = [(node.func, 'nested_call_reference' if direct is None else 'call')]
                    if callbacks and direct is not None:
                        specific = list(additional_references(scope, node, deadline, imports))
                        expressions.extend(specific)
                        classified = {expr for expr, _ in specific}
                        expressions.extend((arg, 'callback_reference')
                                           for arg in (*node.args, *(kw.value for kw in node.keywords))
                                           if isinstance(arg, (ast.Name, ast.Attribute)) and arg not in classified)
                    if callbacks and direct is not None and command_match(node, scope, imports, target_path, command):
                        expressions.append((node, 'possible_command_dispatch'))
                    for expression, kind in expressions:
                        if kind != 'possible_command_dispatch':
                            name = _call_name(expression)
                            if name.split('.')[0] not in imports:
                                continue
                            key = (scope, name)
                            if key not in destinations:
                                attempted += 1
                                if attempted > 128:
                                    return results, True
                                destinations[key] = self.resolve_import(origin, name, deadline, operation=scope,
                                                                       qualified=callbacks)
                            destination = destinations[key]
                            if destination is None:
                                continue
                            target, symbol = destination
                            if target.source.path != target_path or symbol != target_symbol:
                                continue
                        first, last = _caller_span(syntax.tree, path, text, scope, node)
                        anchor = node if kind == 'call' else expression
                        key = (path, first, last, kind)
                        if direct_values:
                            key += (anchor.lineno, anchor.col_offset)
                        if key in locations:
                            continue
                        if last - first < 100 and len('\n'.join(text.splitlines()[first-1:last])) <= 4000:
                            locations.add(key)
                            results.append(PythonReference(source, first, last, anchor.lineno,
                                                               anchor.col_offset, scope_name,
                                                               target_path, target_symbol, kind))
                            if len(results) >= 8:
                                return results, True
                        else:
                            omitted = True
            except GraphUnavailable as exc:
                if str(exc) == 'retrieval_deadline':
                    raise
                omitted = True
            except (InputError, UnicodeError, ValueError, SyntaxError, RecursionError):
                omitted = True
        return results, omitted
