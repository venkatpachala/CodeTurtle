"""Session artifact root for tests that publish inspection dumps."""
from __future__ import annotations

import os
from pathlib import Path
import tempfile


def pytest_configure(config):
    preferred = Path(os.environ.get("CODETURTLE_TEST_ARTIFACTS", "/artifacts"))
    try:
        preferred.mkdir(parents=True, exist_ok=True)
        probe = preferred / ".codeturtle-write-probe"
        probe.write_bytes(b"")
        probe.unlink()
        os.environ["CODETURTLE_TEST_ARTIFACTS"] = str(preferred)
    except OSError:
        os.environ["CODETURTLE_TEST_ARTIFACTS"] = tempfile.mkdtemp(prefix="codeturtle-artifacts-")
