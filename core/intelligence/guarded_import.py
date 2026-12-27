"""Directional import-binding leads from authenticated Python module source.

An unconditional module-body import only establishes where Python would
attempt the import. Module execution, import success, monkeypatches, and
actual access to the binding are separate questions.
"""
from __future__ import annotations

import ast
import hashlib
from collections import Counter

_MAX_BYTES = 64_000
_MAX_NODES = 5_000


def _binding_names(node):
    if isinstance(node, (ast.Import, ast.ImportFrom)):
        return [item.asname or item.name.split(".")[0] for item in node.names]
    if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
        return [node.id]
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return [node.name]
    if isinstance(node, ast.ExceptHandler):
        return [node.name]
    if isinstance(node, (ast.MatchAs, ast.MatchStar)):
        return [node.name]
    if isinstance(node, ast.MatchMapping):
        return [node.rest]
    return []


def _position(node):
    return {"line": node.lineno, "column": node.col_offset,
            "end_line": node.end_lineno, "end_column": node.end_col_offset}


def _guard_name(test, imports):
    if isinstance(test, ast.Name) and imports.get(test.id) == "constant":
        return test.id
    if (isinstance(test, ast.Attribute) and test.attr == "TYPE_CHECKING"
            and isinstance(test.value, ast.Name) and imports.get(test.value.id) == "module"):
        return test.value.id
    return None


def _direct_imports(node, counts):
    if isinstance(node, ast.ImportFrom):
        module = "." * node.level + (node.module or "")
        for item in node.names:
            local = item.asname or item.name
            if counts[local] == 1 and len(local) <= 128 and len(module) + len(item.name) <= 256:
                yield local, {"module": module, "imported": item.name, **_position(item)}


def _module_bindings(text):
    tree = ast.parse(text)
    counts = Counter()
    attribute_mutations = set()
    for index, node in enumerate(ast.walk(tree)):
        if index >= _MAX_NODES:
            return {}
        counts.update(_binding_names(node))
        if (isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
                and isinstance(node.ctx, (ast.Store, ast.Del)) and node.attr == "TYPE_CHECKING"):
            attribute_mutations.add(node.value.id)
    if counts["*"]:
        return {}
    guard_imports = {}
    bindings = {}
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            for item in node.names:
                local = item.asname or item.name.split(".")[0]
                if counts[local] != 1 or local in attribute_mutations:
                    continue
                if isinstance(node, ast.Import) and item.name == "typing":
                    guard_imports[local] = "module"
                if (isinstance(node, ast.ImportFrom) and node.level == 0
                        and node.module == "typing" and item.name == "TYPE_CHECKING"):
                    guard_imports[local] = "constant"
            for local, binding in _direct_imports(node, counts):
                bindings[local] = dict(binding, binding="unconditional_module_import")
        elif isinstance(node, ast.If) and not node.orelse and _guard_name(node.test, guard_imports):
            for child in node.body:
                for local, binding in _direct_imports(child, counts):
                    bindings[local] = dict(binding, binding="type_checking_only", guard=_position(node.test))
    return bindings


def compare_guarded_imports(snapshot, path, base, head, *, max_facts=2):
    """Return source navigation leads for type-only ↔ unconditional transitions.

    The snapshots and SourceRead values come from the caller's review provider.
    Columns are zero-based UTF-8 byte offsets, with exclusive end columns.
    """
    if max_facts <= 0:
        return []
    sides = {}
    for side, source in (("base", base), ("head", head)):
        if (source.path != path or source.side != side or source.snapshot_id != snapshot.id
                or source.revision_sha != snapshot.revision(side) or len(source.content) > _MAX_BYTES
                or hashlib.sha256(source.content).hexdigest() != source.content_sha256):
            return []
        try:
            sides[side] = _module_bindings(source.content.decode("utf-8"))
        except (UnicodeError, SyntaxError, RecursionError, ValueError):
            return []
    facts = []
    for local in sorted(sides["base"].keys() & sides["head"].keys()):
        old, new = sides["base"][local], sides["head"][local]
        if old["binding"] == new["binding"]:
            continue
        facts.append({
            "kind": "guarded_import_binding_change",
            "role": "navigation_lead_only",
            "name": local,
            "path": path,
            "scope": "module",
            "snapshot_id": snapshot.id,
            "base": {**old, "revision": base.revision_sha, "file_sha256": base.content_sha256},
            "head": {**new, "revision": head.revision_sha, "file_sha256": head.content_sha256},
        })
        if len(facts) >= max_facts:
            break
    return facts
