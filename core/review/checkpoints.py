"""Content-addressed bundle checkpoints; final verification is always rerun."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import subprocess
import os
import stat

from core.review.artifacts import write_json_atomic, read_json_bounded
from core.review.jobs import digest
from core.runtime.models import Candidate


IDENTITY_VERSION = "reviewer-source-v2"
IDENTITY_SCOPE = "core/**/*.py,cli/**/*.py,config.py"


def source_manifest() -> list[dict]:
    root = Path(__file__).resolve().parents[2]
    if not all((root / name).is_file() for name in ('core/runtime/review_runtime.py', 'cli/main.py', 'config.py')):
        raise ValueError('reviewer application source unavailable')
    for folder in ('core', 'cli'):
        if any(p.is_symlink() and p.is_dir() for p in (root / folder).rglob('*')):
            raise ValueError('symlinked reviewer packages are unsupported')
    sources = sorted([*root.joinpath("core").rglob("*.py"), *root.joinpath("cli").rglob("*.py"), root/"config.py"])
    entries, total = [], 0
    if any((root / name).is_symlink() for name in ("core", "cli", "config.py")):
        raise ValueError("symlinked reviewer source is unsupported")
    for path in sources:
        if path.is_symlink() or not path.resolve().is_relative_to(root):
            raise ValueError("reviewer source escapes implementation root")
        if not stat.S_ISREG(path.stat().st_mode):
            raise ValueError('nonregular reviewer source is unsupported')
        descriptor = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0))
        with os.fdopen(descriptor, 'rb') as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise ValueError('reviewer source type changed during capture')
            data = stream.read(1_000_001)
        total += len(data)
        if len(data) > 1_000_000 or total > 5_000_000 or len(entries) >= 10_000:
            raise ValueError("reviewer manifest exceeds input bounds")
        entries.append({"path": path.relative_to(root).as_posix(), "sha256": hashlib.sha256(data).hexdigest()})
    return entries


def _manifest_digest(entries):
    return digest({"version": IDENTITY_VERSION, "scope": IDENTITY_SCOPE, "files": entries})


def reviewer_identity() -> str:
    return _manifest_digest(source_manifest())


def capture_reviewer_identity() -> dict:
    """On-disk application identity, not dependency or loaded-code attestation."""
    root = Path(__file__).resolve().parents[2]
    value = {"version": IDENTITY_VERSION, "scope": IDENTITY_SCOPE,
             "digest": None, "files": [], "git_commit": "", "git_dirty": None,
             "source_git_status": "unavailable",
             "git_commit_status": "unavailable", "git_status": "unavailable"}
    try:
        value["files"] = source_manifest()
        value["digest"] = _manifest_digest(value["files"])
    except (OSError, ValueError):
        return value
    from core.input.snapshot import GitSnapshotProvider, InputError
    try:
        provider = GitSnapshotProvider(root, timeout_seconds=10)
        if Path(provider.identity).resolve() != root:
            return value
        def git(*args):
            try:
                return provider._git(*args, limit=1_000_000).decode('utf-8').strip()
            except (InputError, UnicodeError):
                return None
        commit = git("rev-parse", "--verify", "HEAD")
        if commit and re.fullmatch(r"[0-9a-fA-F]{40}|[0-9a-fA-F]{64}", commit):
            value.update(git_commit=commit, git_commit_status="available")
        status = git("status", "--porcelain", "--untracked-files=all")
        if status is not None:
            value.update(git_dirty=bool(status), git_status="available")
        tracked = git('ls-files', '-z', '--cached', '--', 'core', 'cli', 'config.py')
        changed = git('diff', '--no-ext-diff', '--no-textconv', '--name-only', '-z', 'HEAD', '--', 'core', 'cli', 'config.py')
        if tracked is not None and changed is not None:
            names = {p for p in tracked.split('\0') if p == 'config.py' or p.endswith('.py')}
            changed_source = {p for p in changed.split('\0') if p == 'config.py' or p.endswith('.py')}
            value['source_git_status'] = 'matches' if names == {e['path'] for e in value['files']} and not changed_source else 'differs'
    except (OSError, subprocess.SubprocessError, InputError):
        pass
    return value


def reviewer_provenance(start, end) -> dict:
    stable = bool(start.get("digest") and start.get("digest") == end.get("digest"))
    return {**start, "end_digest": end.get("digest"),
            "status": "stable" if stable else "drifted" if start.get("digest") and end.get("digest") else "unavailable"}


def validate_reviewer_provenance(provenance: dict, expected: str) -> None:
    identity = provenance.get("reviewer_identity")
    if not isinstance(identity, dict) or identity.get("version") != IDENTITY_VERSION or identity.get("scope") != IDENTITY_SCOPE:
        raise ValueError("reviewer identity requires current revalidation")
    entries = identity.get("files")
    if not isinstance(entries, list) or not entries or len(entries) > 10_000:
        raise ValueError("reviewer manifest unavailable")
    paths = []
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {"path", "sha256"}:
            raise ValueError("invalid reviewer manifest entry")
        path = entry["path"]
        if (not isinstance(path, str) or not (path == "config.py" or path.startswith(("core/", "cli/")) and path.endswith(".py"))
                or any(x in {"", ".", ".."} for x in path.split("/")) or "\\" in path
                or not isinstance(entry['sha256'], str) or not re.fullmatch(r"[0-9a-f]{64}", entry['sha256'])):
            raise ValueError("invalid reviewer source identity")
        paths.append(path)
    if paths != sorted(set(paths)) or "config.py" not in paths:
        raise ValueError("reviewer manifest order/membership invalid")
    calculated = _manifest_digest(entries)
    if identity.get("status") != "stable" or identity.get("digest") != calculated or identity.get("end_digest") != calculated or calculated != expected:
        raise ValueError("reviewer identity differs from expected stable implementation")


class BundleCheckpoints:
    def __init__(self, root: Path, identity: dict):
        self.root, self.identity = root, identity

    def _path(self, bundle):
        return self.root/(digest({"identity": self.identity, "bundle": bundle.to_dict()})+".json")

    def load(self, bundle):
        path = self._path(bundle)
        if not path.exists():
            return None
        try:
            envelope = read_json_bounded(path,limit=4_000_000)
            value = envelope["value"]
            if envelope["sha256"] != digest(value) or value["record"]["status"] not in {"VALID_EMPTY", "VALID_CANDIDATES"}:
                return None
            candidates = [Candidate(**candidate) for candidate in value["candidates"]]
            if any(c.bundle_id != bundle.id or c.verify_status != "candidate" for c in candidates):
                return None
            from core.review.diagnostics import emit
            emit('checkpoint.loaded',status='validated',bundle_id=bundle.id)
            return candidates, {**value["record"], "checkpoint_reused": True}
        except (ValueError, KeyError, TypeError, OSError):
            from core.review.diagnostics import emit
            emit('checkpoint.rejected',reason='invalid_or_unavailable',bundle_id=bundle.id)
            return None

    def save(self, bundle, candidates, record):
        if record.get("status") not in {"VALID_EMPTY", "VALID_CANDIDATES"}:
            return
        value = {"candidates": [c.to_dict() for c in candidates], "record": record}
        write_json_atomic(self._path(bundle), {"sha256": digest(value), "value": value})
