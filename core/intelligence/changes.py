"""Compare Python syntax trees across revisions without importing source code."""
from __future__ import annotations

import ast
import hashlib
from collections import Counter
from typing import Literal

from pydantic import BaseModel, ConfigDict

from core.input.snapshot import GitSnapshotProvider, InputError, ReviewSnapshot, SourceNotFound


class SymbolChange(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    path: str
    symbol: str
    kind: Literal["function", "async_function", "class", "module"]
    status: Literal["added", "removed", "modified"]
    base_line: int | None = None
    head_line: int | None = None
    signature_changed: bool = False
    base_declarations: tuple[tuple[int, int], ...] = ()
    head_declarations: tuple[tuple[int, int], ...] = ()
    base_end_line: int | None = None
    head_end_line: int | None = None
    changed_calls: tuple[tuple[str, int, int, str], ...] = ()


class ChangeContext(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    snapshot_id: str
    changes: tuple[SymbolChange, ...] = ()
    source_refs: tuple[str, ...] = ()
    unresolved_context: tuple[str, ...] = ()
    limitations: tuple[str, ...] = (
        "Structural changes guide investigation; they do not prove changed runtime behavior.",
        "Symbol renames appear as removal/addition; dynamic dispatch is not resolved.",
    )


def _symbols(content: bytes | None, ambiguous=None) -> dict[str, tuple[ast.AST, str, str, tuple]]:
    if content is None:
        return {}
    tree = ast.parse(content)
    symbols = {}
    from core.intelligence.python_symbols import definitions_by_name, first_line
    runtime, stubs = definitions_by_name(tree)
    for name in runtime.keys() | stubs.keys():
        nodes = runtime.get(name, [])
        if len(nodes) > 1 and ambiguous is not None:
            ambiguous.add(name)
            continue
        if len(nodes) > 1:
            raise ValueError("duplicate symbol definitions require separate investigation")
        if not nodes:
            # Declaration-only groups must never supply an implementation.
            for index, declaration in enumerate(stubs[name]):
                symbols[f"{name}@overload{index}"] = (
                    declaration, ast.dump(declaration), "", ())
            continue
        node = nodes[0]
        declarations = stubs.get(name, ())
        fingerprint = hashlib.sha256(ast.dump(ast.Module(body=[*declarations, node],
                                     type_ignores=[])).encode()).hexdigest()
        signature = ast.dump(node.args) if hasattr(node, "args") else ""
        symbols[name] = (node, fingerprint, signature,
                         tuple((first_line(d), d.end_lineno) for d in declarations))
    statements = [node for node in tree.body if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
    if statements:
        module = ast.Module(body=statements, type_ignores=[])
        module.lineno = statements[0].lineno
        module.end_lineno = max(getattr(n, "end_lineno", n.lineno) for n in statements)
        symbols["<module>"] = (module, hashlib.sha256(ast.dump(module, include_attributes=False).encode()).hexdigest(), "", ())
    return symbols


def _calls(node):
    found = []
    def visit(item):
        if item is not node and isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            return
        if isinstance(item, ast.Call):
            def name(value):
                if isinstance(value, ast.Name):
                    return value.id
                if isinstance(value, ast.Attribute):
                    parent = name(value.value)
                    return parent + '.' + value.attr if parent else ''
                return ''
            found.append((item.lineno, item.end_lineno, name(item.func) or '<dynamic>', ast.dump(item, include_attributes=False)))
        for child in ast.iter_child_nodes(item):
            visit(child)
    visit(node)
    return found


def compare_python(path: str, before: bytes | None, after: bytes | None, *, ambiguous=None) -> tuple[SymbolChange, ...]:
    old, new = _symbols(before, ambiguous), _symbols(after, ambiguous)
    changes = []
    for name in sorted(old.keys() | new.keys()):
        if ambiguous and any(name == a or name.startswith(a+'.') for a in ambiguous):
            continue
        left, right = old.get(name), new.get(name)
        if left and right and left[1] == right[1]:
            continue
        node = right[0] if right else left[0]
        kind = "module" if isinstance(node, ast.Module) else "class" if isinstance(node, ast.ClassDef) else "async_function" if isinstance(node, ast.AsyncFunctionDef) else "function"
        changed_calls = []
        for side, here, other in (('head',right,left),('base',left,right)):
            if here is None:
                continue
            remaining = Counter(c[3] for c in _calls(other[0])) if other else Counter()
            for first,last,callee,fingerprint in _calls(here[0]):
                if remaining[fingerprint]:
                    remaining[fingerprint] -= 1
                else:
                    changed_calls.append((side,first,last,callee))
        changes.append(SymbolChange(
            path=path, symbol=name, kind=kind,
            status="added" if left is None else "removed" if right is None else "modified",
            base_line=left[0].lineno if left else None, head_line=right[0].lineno if right else None,
            signature_changed=bool(left and right and left[2] != right[2]),
            base_end_line=left[0].end_lineno if left else None, head_end_line=right[0].end_lineno if right else None,
            base_declarations=left[3] if left else (), head_declarations=right[3] if right else (),
            changed_calls=tuple(changed_calls),
        ))
    return tuple(changes)


def build_change_context(provider: GitSnapshotProvider, snapshot: ReviewSnapshot,
                         paths: list[str], *, max_files: int = 50, max_symbols: int = 100) -> ChangeContext:
    changes, refs, missing = [], [], []
    eligible = sorted({path for path in paths if path.endswith(".py")})
    if len(eligible) > max_files:
        missing.append(f"Python file budget: {len(eligible) - max_files} files omitted")
    for path in eligible[:max_files]:
        sources = []
        try:
            for side in ("base", "head"):
                try:
                    source = provider.read(snapshot, path, side)
                    sources.append(source.content)
                    refs.append(f"{side}:{path}@{source.content_sha256}")
                except SourceNotFound:
                    sources.append(None)
            # A property setter or unrelated duplicate must not erase every
            # uniquely identified operation elsewhere in the same module.
            ambiguous = set()
            delta = compare_python(path, *sources, ambiguous=ambiguous)
            if ambiguous:
                missing.append(f"{path}: ambiguous definitions excluded: " + ", ".join(sorted(ambiguous)[:12]))
            remaining = max_symbols - len(changes)
            changes.extend(delta[:remaining])
            if len(delta) > remaining:
                missing.append(f"Symbol budget omitted changes in {path}")
        except (InputError, SyntaxError, ValueError, RecursionError) as exc:
            missing.append(f"{path}: {type(exc).__name__}; structural comparison unavailable")
    return ChangeContext(snapshot_id=snapshot.id, changes=tuple(changes),
                         source_refs=tuple(refs), unresolved_context=tuple(missing))
