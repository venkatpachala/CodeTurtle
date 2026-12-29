"""Sealed committed inputs backed by Git objects, independent of checkout state."""
from __future__ import annotations

import hashlib
import json
import subprocess
import tempfile
import time
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path, PurePosixPath
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict

from core.domain.review_contracts import ContentHash, RevisionSHA

RevisionSide = Literal["base", "head"]


class InputError(RuntimeError):
    """Input cannot be resolved, read safely, or kept within its budget."""


class SourceNotFound(InputError):
    """The path is absent from this exact tree, including added/deleted files."""


class ReviewSnapshot(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    repository_identity: str
    base_sha: RevisionSHA
    head_sha: RevisionSHA
    diff_sha256: ContentHash
    config_sha256: ContentHash
    comparison_base_sha: RevisionSHA | None = None
    schema_version: Literal["1.0"] = "1.0"

    @property
    def id(self) -> str:
        encoded = json.dumps(self.model_dump(exclude_none=True), sort_keys=True, separators=(",", ":")).encode()
        return hashlib.sha256(encoded).hexdigest()

    @property
    def source_id(self) -> str:
        """Source-only identity for paired experiments with different review configurations."""
        encoded = json.dumps(self.model_dump(exclude={"config_sha256"}, exclude_none=True),
                             sort_keys=True, separators=(",", ":")).encode()
        return hashlib.sha256(encoded).hexdigest()

    def revision(self, side: RevisionSide) -> str:
        if side not in {"base", "head"}:
            raise InputError("revision side must be base or head")
        return (self.comparison_base_sha or self.base_sha) if side == "base" else self.head_sha


class SourceRead(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    snapshot_id: ContentHash
    revision_sha: RevisionSHA
    side: RevisionSide
    path: str
    content: bytes
    content_sha256: ContentHash


class ReviewInputProvider(Protocol):
    def resolve(self, base: str, head: str = "HEAD", *, config: dict | None = None) -> ReviewSnapshot: ...
    def diff(self, snapshot: ReviewSnapshot) -> str: ...
    def read(self, snapshot: ReviewSnapshot, path: str, side: RevisionSide = "head") -> SourceRead: ...


_deadline = ContextVar('source_deadline', default=None)


@contextmanager
def source_deadline(deadline):
    """Narrow Git waits for the calling operation without mutating a shared provider."""
    previous = _deadline.get()
    token = _deadline.set(deadline if previous is None else min(previous, deadline) if deadline is not None else previous)
    try:
        yield
    finally:
        _deadline.reset(token)


class GitSnapshotProvider:
    """Read exact committed trees without checking out or importing PR code.

    This adapter intentionally does not capture staged/unstaged/untracked files.
    Git subprocess output is spooled to disk and bounded before loading in memory.
    """

    def __init__(self, root: str | Path, *, max_source_bytes: int = 1_000_000,
                 max_diff_bytes: int = 5_000_000, timeout_seconds: float = 15):
        from threading import RLock
        self._source_lock = RLock()
        self._tree_entries = {}
        self._blobs = {}
        self._blob_bytes = 0
        self.root = Path(root).resolve()
        self.max_source_bytes = max_source_bytes
        self.max_diff_bytes = max_diff_bytes
        self.timeout_seconds = timeout_seconds
        if min(max_source_bytes, max_diff_bytes, timeout_seconds) <= 0:
            raise ValueError("input limits must be positive")
        self.identity = self._git("rev-parse", "--show-toplevel", limit=16_384).decode().strip()

    def _git(self, *args: str, limit: int) -> bytes:
        command = ["git", "--no-optional-locks", "-C", str(self.root), *args]
        try:
            with tempfile.TemporaryFile() as output, tempfile.TemporaryFile() as errors:
                timeout = self.timeout_seconds
                deadline = _deadline.get()
                if deadline is not None:
                    timeout = min(timeout, deadline - time.monotonic())
                    if timeout <= 0:
                        raise InputError("source deadline expired")
                result = subprocess.run(command, stdout=output, stderr=errors,
                                        timeout=timeout, check=False)
                if result.returncode:
                    raise InputError(f"git {args[0]} failed (exit {result.returncode})")
                if output.tell() > limit:
                    raise InputError(f"git {args[0]} exceeded input byte budget")
                output.seek(0)
                return output.read(limit)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise InputError(f"git {args[0]} unavailable or timed out") from exc

    def _assert_repository(self, snapshot: ReviewSnapshot) -> None:
        if snapshot.repository_identity != self.identity:
            raise InputError("snapshot belongs to another repository")

    def _commit(self, ref: str) -> str:
        return self._git("rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}",
                         limit=256).decode().strip()

    def _diff(self, base: str, head: str) -> bytes:
        return self._git("diff", "--no-ext-diff", "--no-textconv", "--no-color", "--binary",
                         "--find-renames", base, head, "--", limit=self.max_diff_bytes)

    def resolve(self, base: str, head: str = "HEAD", *, config: dict | None = None,
                comparison: Literal["direct", "merge_base"] = "direct") -> ReviewSnapshot:
        base_sha, head_sha = self._commit(base), self._commit(head)
        if comparison not in {"direct", "merge_base"}:
            raise ValueError("unknown Git comparison mode")
        comparison_base = (self._git("merge-base", base_sha, head_sha, limit=256).decode().strip()
                           if comparison == "merge_base" else base_sha)
        config_bytes = json.dumps(config or {}, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        return ReviewSnapshot(
            repository_identity=self.identity, base_sha=base_sha, head_sha=head_sha,
            diff_sha256=hashlib.sha256(self._diff(comparison_base, head_sha)).hexdigest(),
            config_sha256=hashlib.sha256(config_bytes).hexdigest(),
            comparison_base_sha=comparison_base if comparison_base != base_sha else None,
        )

    def diff(self, snapshot: ReviewSnapshot) -> str:
        self._assert_repository(snapshot)
        content = self._diff(snapshot.revision("base"), snapshot.head_sha)
        if hashlib.sha256(content).hexdigest() != snapshot.diff_sha256:
            raise InputError("sealed diff integrity mismatch")
        return content.decode("utf-8", errors="replace")

    def change_inventory(self, snapshot: ReviewSnapshot) -> list[dict]:
        """Bounded NUL-delimited metadata from the exact same directional trees."""
        self._assert_repository(snapshot)
        common = ("--no-ext-diff", "--no-textconv", "--find-renames",
                  snapshot.revision("base"), snapshot.head_sha, "--")
        raw = self._git("diff", "--raw", "--no-abbrev", "-z", *common,
                        limit=self.max_diff_bytes).split(b"\0")
        stats = self._git("diff", "--numstat", "-z", *common,
                          limit=self.max_diff_bytes).split(b"\0")
        binary, line_counts = set(), {}
        i = 0
        while i < len(stats) and stats[i]:
            fields = stats[i].split(b"\t", 2); i += 1
            if len(fields) != 3:
                raise InputError("invalid pinned Git numstat")
            added, removed, path = fields
            if not path:
                if i + 1 >= len(stats):
                    raise InputError("incomplete Git rename metadata")
                i += 1; path = stats[i]; i += 1
            if added == b"-" or removed == b"-":
                binary.add(path)
                line_counts[path] = (None, None)
            else:
                line_counts[path] = (int(added), int(removed))
        entries = []
        i = 0
        while i < len(raw) and raw[i]:
            metadata = raw[i].split(); i += 1
            if len(metadata) != 5 or not metadata[0].startswith(b":") or i >= len(raw):
                raise InputError("invalid pinned Git raw inventory")
            old_mode, new_mode, old_blob, new_blob, change = metadata
            old_path = new_path = raw[i]; i += 1
            if change[:1] in {b"R", b"C"}:
                if i >= len(raw):
                    raise InputError("incomplete Git rename inventory")
                new_path = raw[i]; i += 1
            limitations = []
            def path_text(value):
                try:
                    text = value.decode("utf-8")
                    self._path(text)
                    # Existing patch-header consumers do not handle quoted paths.
                    if any(c.isspace() for c in text) or any(c in text for c in '\\"') or not text.isascii():
                        limitations.append("unsupported_patch_path")
                    return text
                except (UnicodeError, InputError):
                    limitations.append("unsupported_source_path")
                    return value.decode("utf-8", errors="backslashreplace")
            before, after = path_text(old_path), path_text(new_path)
            modes = old_mode[1:].decode(), new_mode.decode()
            if any(m not in {"000000", "100644", "100755"} for m in modes):
                limitations.append("unsupported_file_type")
            if new_path in binary:
                limitations.append("binary_content")
            if change[:1] in {b"R", b"C"}:
                limitations.append("rename_relationship_only")
            if old_blob == new_blob and modes[0] != modes[1]:
                limitations.append("mode_only_change")
            entries.append({"old_path": before, "path": after, "status": change[:1].decode(),
                "old_mode": modes[0], "new_mode": modes[1], "old_blob": old_blob.decode(),
                "new_blob": new_blob.decode(), "binary": new_path in binary,
                "additions": line_counts.get(new_path, (None, None))[0],
                "deletions": line_counts.get(new_path, (None, None))[1],
                "limitations": sorted(set(limitations))})
        return entries

    @staticmethod
    def _path(path: str) -> str:
        if (not path or "\\" in path or ":" in path or "\x00" in path
                or path.startswith("/") or any(part in {"", ".", ".."} for part in path.split("/"))):
            raise InputError("source path must be a normalized repository-relative path")
        return PurePosixPath(path).as_posix()

    def read(self, snapshot: ReviewSnapshot, path: str, side: RevisionSide = "head") -> SourceRead:
        self._assert_repository(snapshot)
        path = self._path(path)
        revision = snapshot.revision(side)
        entry = self._tree_entries.get(revision, {}).get(path)
        if entry is None:
            entry = self._git("ls-tree", "-z", revision, "--", f":(literal){path}", limit=16_384)
        if not entry:
            raise SourceNotFound("source is absent from the specified revision")
        metadata, _, stored_path = entry.rstrip(b"\x00").partition(b"\t")
        parts = metadata.split()
        if len(parts) != 3 or parts[0] not in {b"100644", b"100755"} or stored_path.decode() != path:
            raise InputError("only regular committed source files can be read")
        blob_id = parts[2].decode()
        # Reuse only immutable blob bytes. The tree entry and the returned
        # SourceRead are still bound separately to each revision and side.
        with self._source_lock:
            content = self._blobs.get(blob_id)
        if content is None:
            content = self._read_blob(blob_id)
            with self._source_lock:
                if (blob_id not in self._blobs and len(self._blobs) < 1024
                        and self._blob_bytes + len(content) <= 8_000_000):
                    self._blobs[blob_id] = content
                    self._blob_bytes += len(content)
        if len(content) > self.max_source_bytes:
            raise InputError("source exceeded input byte budget")
        return SourceRead(snapshot_id=snapshot.id, revision_sha=revision, side=side,
                          path=path, content=content, content_sha256=hashlib.sha256(content).hexdigest())

    def _read_blob(self, blob_id):
        size = int(self._git("cat-file", "-s", blob_id, limit=256))
        if size > self.max_source_bytes:
            raise InputError("source exceeded input byte budget")
        return self._git("cat-file", "blob", blob_id, limit=self.max_source_bytes)

    def paths(self, snapshot: ReviewSnapshot, side: RevisionSide = "head") -> tuple[str, ...]:
        self._assert_repository(snapshot)
        revision = snapshot.revision(side)
        if revision in self._tree_entries:
            return tuple(self._tree_entries[revision])
        try:
            data = self._git("ls-tree", "-r", "-z", revision, limit=self.max_diff_bytes)
        except InputError:
            data = self._git("ls-tree", "-r", "--name-only", "-z", revision, limit=self.max_diff_bytes)
            return tuple(path.decode("utf-8") for path in data.split(b"\x00") if path)
        entries = {row.partition(b"\t")[2].decode("utf-8"): row for row in data.split(b"\x00") if row}
        with self._source_lock:
            if len(self._tree_entries) < 2:
                self._tree_entries[revision] = entries
        return tuple(entries)
