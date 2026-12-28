"""Shared, bounded lexical impact context from immutable Git objects."""
from __future__ import annotations

import ast
from bisect import bisect_left, bisect_right
import re
from pathlib import PurePosixPath

from core.input.snapshot import InputError
from core.change_units import unit_kind
from core.intelligence.python_symbols import FUNCTION


def _python_sites(text, check_remaining):
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError, RecursionError):
        return None
    calls = {}
    definitions = []
    for index, node in enumerate(ast.walk(tree)):
        if index % 128 == 0:
            check_remaining()
        if isinstance(node, FUNCTION):
            definitions.append((node.lineno, node.end_lineno))
        elif isinstance(node, ast.Call):
            name = getattr(node.func, 'attr', getattr(node.func, 'id', None))
            if name is not None:
                calls.setdefault(name, set()).add(node.func.end_lineno)
    return calls, sorted(definitions, key=lambda span: span[0] - span[1])


def _python_matches(sites, matches, leaf):
    """Choose distinct operation anchors before repeated hits in one operation."""
    calls, definitions = sites
    call_lines = calls.get(leaf, ())
    numbers = [number for number, _ in matches]
    owners = {}
    # In overlapping ranges the innermost operation owns the match.
    for first, last in definitions:
        for number in numbers[bisect_left(numbers, first):bisect_right(numbers, last)]:
            owners[number] = first
    ranked = sorted(matches, key=lambda item: (item[0] not in call_lines, _text_match_key(item)))
    primary, secondary, seen = [], [], set()
    for item in ranked:
        number, _ = item
        owner = (number in owners, owners.get(number, number))
        (secondary if owner in seen else primary).append(item)
        seen.add(owner)
    return primary + secondary


def _text_match_key(item):
    number, line = item
    return (not bool(re.search(r"\b(?:assert\w*|expect)\b", line)),
            bool(re.match(r"\s*(?:import\b|from\b|use\b)", line)), number)


def context_path(path, *, include_docs=False):
    parts = PurePosixPath(path).parts
    return (unit_kind(path) in ({"source", "test", "docs"} if include_docs else {"source", "test"})
            and not {"vendor", "_vendor", "node_modules", ".venv", ".git", ".agents", ".codex", "dist", "build"}.intersection(parts)
            and not any(part.lower().startswith((".env", "secret", "credential")) for part in parts))


class SnapshotImpactIndex:
    def __init__(self, provider, snapshot, changed_paths=(), *, max_files=200, max_chars=2_000_000,
                 check_remaining=None):
        self.provider, self.snapshot = provider, snapshot
        self.changed = set(changed_paths)
        self.max_files = min(max_files, getattr(provider, "context_file_limit", max_files))
        self.max_chars = max_chars
        self.cache: dict[str, tuple[str, str]] = {}
        self.errors: list[str] = []
        self.loaded = False
        self.omitted = 0
        self.context_queries = {}
        self.matches_per_file = 4
        self.check_remaining = check_remaining or (lambda: None)
        self.python_sites = {}

    def _load(self):
        if self.loaded:
            return
        inventory = getattr(self.provider, "context_paths", self.provider.paths)
        paths = inventory(self.snapshot)
        parents = {PurePosixPath(p).parent for p in self.changed}
        paths = [p for p in paths if context_path(p)]
        paths.sort(key=lambda p: (p not in self.changed, PurePosixPath(p).parent not in parents,
                                  unit_kind(p) != "test", p))
        used = 0
        for path in paths[:self.max_files]:
            try:
                source = self.provider.read(self.snapshot, path)
                text = source.content.decode("utf-8", errors="replace")
                if used+len(text) > self.max_chars:
                    self.errors.append(path)
                    continue
                self.cache[path] = (text, source.content_sha256)
                used += len(text)
            except InputError:
                self.errors.append(path)
        self.omitted = max(0, len(paths)-self.max_files)
        self.loaded = True

    def search(self, symbol: str, *, tests_only=False) -> dict:
        result = self._search(symbol, tests_only=tests_only)
        from core.review.context_health import request_outcome
        row = request_outcome(self.snapshot, 'tests' if tests_only else 'callers', result, symbol=symbol)
        self.context_queries[(row['id'], row['status'], row['reason'])] = row
        return result

    def search_literal(self, text):
        return self._search(text, literal=True)

    def _search(self, symbol: str, *, tests_only=False, literal=False) -> dict:
        if not isinstance(symbol,str) or (literal and (not symbol.strip() or len(symbol)>256 or any(c in symbol for c in '\n\r\0'))) or (not literal and not re.fullmatch(r"[A-Za-z_]\w*(?:(?:\.|::)[A-Za-z_]\w*)*", symbol)):
            return {"error": "invalid_symbol", "status": "denied"}
        try:
            self._load()
        except InputError:
            return {"error": "impact_index_unavailable", "status": "error"}
        components = [symbol] if literal else re.split(r"\.|::", symbol)
        leaf = components[-1]
        if len(components) > 2 and leaf in {"create", "update", "upsert", "delete", "findMany", "deleteMany", "updateMany"}:
            leaf = components[-2]
        needle = re.compile(re.escape(leaf) if literal else r"\b"+re.escape(leaf)+r"\b", re.I)
        hits = []
        capped = False
        ranked = sorted(self.cache, key=lambda p: (p in self.changed, unit_kind(p) != "test"))
        ranked_matches = []
        for path in ranked:
            self.check_remaining()
            if tests_only and unit_kind(path) != "test":
                continue
            text, digest = self.cache[path]
            lines = text.splitlines()
            matches = [(number, line) for number, line in enumerate(lines, 1) if needle.search(line)]
            if not matches:
                continue
            selected = None
            if not literal and path.endswith('.py'):
                if path not in self.python_sites:
                    self.python_sites[path] = _python_sites(text, self.check_remaining)
                sites = self.python_sites[path]
                if sites:
                    selected = _python_matches(sites, matches, leaf)
            if selected is None:
                selected = sorted(matches, key=_text_match_key)
            file_cap = min(8, max(1, self.matches_per_file))
            # Each file contributes its strongest reference before secondary
            # matches. Keep later call sites without letting one file crowd out
            # every other path in the bounded index.
            ranked_matches.extend((rank, path, number, line, digest, lines)
                                  for rank, (number, line) in enumerate(selected[:file_cap]))
            capped |= len(selected) > file_cap
        ranked_matches.sort(key=lambda item: item[0])
        capped |= len(ranked_matches) > 20
        for _, path, number, line, digest, lines in ranked_matches[:20]:
            first, last = max(1, number - 1), min(len(lines), number + 1)
            hits.append({"path": path, "line": number, "text": line.strip()[:240], "content_sha256": digest,
                         "changed": path in self.changed, "kind": unit_kind(path),
                         "preview_only": True, "preview_truncated": any(len(lines[n-1])>240 for n in range(first,last+1)),
                         "context": [{"line": n, "text": lines[n - 1][:240]}
                                     for n in range(first, last + 1)]})
        truncated = bool(any(h["preview_truncated"] for h in hits) or self.omitted or self.errors or capped or getattr(self.provider, "context_inventory_limited", False))
        return {"symbol": symbol, "matches": hits, "n": len(hits),
                "text": "\n".join(f"{h['path']}:{h['line']}: {h['text']}" for h in hits),
                "source": "snapshot_lexical_search", "snapshot_id": self.snapshot.id,
                "revision_sha": self.snapshot.head_sha,
                "scanned_files": len(self.cache), "unreadable_paths": self.errors,
                "omitted_files": self.omitted, "hit_limit_reached": capped,
                "truncated": truncated, "status": "truncated" if truncated else "success" if hits else "empty",
                "limitations": ["Bounded lexical references, not resolved call-graph edges or proof of reachability."]}
