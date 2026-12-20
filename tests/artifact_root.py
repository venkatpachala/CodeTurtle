"""Resolve the qualified /artifacts mount, or a fresh writable directory.

The isolated profile bind-mounts a writable /artifacts. A host without that
mount must not skip the tests that publish fixture sources and request dumps.
"""
from __future__ import annotations

import os
from pathlib import Path
import tempfile


def artifact_root() -> Path:
    chosen = os.environ.get("CODETURTLE_TEST_ARTIFACTS")
    if chosen:
        root = Path(chosen)
        root.mkdir(parents=True, exist_ok=True)
        return root
    preferred = Path("/artifacts")
    try:
        preferred.mkdir(parents=True, exist_ok=True)
        probe = preferred / ".codeturtle-write-probe"
        probe.write_bytes(b"")
        probe.unlink()
        return preferred
    except OSError:
        root = Path(tempfile.mkdtemp(prefix="codeturtle-artifacts-"))
        os.environ["CODETURTLE_TEST_ARTIFACTS"] = str(root)
        return root
