"""Opt-in, prebuilt Codebase Memory navigation artifacts."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import tempfile
import time

from .graph_artifacts import GraphLimits, GraphUnavailable, SnapshotGraphStore, bounded_file, digest
from .graph_diagnostics import note

VERSION = "0.13.0"
COMMIT = "297cc707df4ec53f54e3abfe4e73713f545602a4"
BINARY_SHA256 = "5f0607774d6f84eabc72f1cda98f3dc8d57423a0189e4679921996753dea596e"
BINARY_LIMIT = 400_000_000
WORKER = Path(__file__).with_name("codebase_memory_worker.py")


class CodebaseMemoryStore(SnapshotGraphStore):
    """Reuse the sealed Python projection, validation, locking and atomic cache."""

    def __init__(self, root, *, limits=None):
        self.root = Path(root)
        self.limits = limits or GraphLimits()
        self.identity = dict(name="codebase_memory", version=VERSION, upstream=COMMIT,
                             binary_sha256=BINARY_SHA256)

    def _project_sources(self, provider, snapshot, side, deadline):
        identity, bodies = super()._project_sources(provider, snapshot, side, deadline)
        identity["schema"] = "codebase-memory-context-1"
        identity["config"].update(
            extractor="sqlite-calls-v1",
            implementation=digest([hashlib.sha256(p.read_bytes()).hexdigest()
                                   for p in (Path(__file__), WORKER)]),
            execution_profile="bwrap-private-pid-net-2GiB-60cpu-120wall-v1",
        )
        return identity, bodies

    def build(self, provider, snapshot, side="head", *, binary, deadline=None, reuse=False):
        deadline = min(deadline, time.monotonic() + 120) if deadline is not None else time.monotonic() + 120
        return super().build(provider, snapshot, side, extractor=_Extractor(binary, deadline),
                             deadline=deadline, reuse=reuse)


def _stage_binary(source, destination, deadline):
    """Copy the reviewed bytes before binding them into the namespace."""
    fd = os.open(source, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as inp:
        info = os.fstat(inp.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > BINARY_LIMIT:
            raise GraphUnavailable("cbm_invalid_binary")
        hasher = hashlib.sha256()
        total = 0
        with destination.open("xb") as out:
            for block in iter(lambda: inp.read(1024 * 1024), b""):
                total += len(block)
                if total > BINARY_LIMIT or time.monotonic() >= deadline:
                    raise GraphUnavailable("cbm_binary_staging_limit")
                hasher.update(block)
                out.write(block)
        if hasher.hexdigest() != BINARY_SHA256:
            raise GraphUnavailable("cbm_binary_pin_mismatch")
        destination.chmod(0o500)


def _limit(name, which, maximum):
    hard = resource.getrlimit(which)[1]
    value = maximum if hard == resource.RLIM_INFINITY else min(hard, maximum)
    return f"--{name}={value}:{value}"


class _Extractor:
    def __init__(self, binary, deadline):
        self.binary, self.deadline = Path(binary), deadline

    def extract(self, source, identity):
        if sys.platform != "linux" or os.uname().machine != "x86_64":
            raise GraphUnavailable("cbm_platform_unavailable")
        with tempfile.TemporaryDirectory(prefix="ct-cbm-worker-") as tmp:
            work = Path(tmp)
            executable = work / "cbm"
            _stage_binary(self.binary, executable, self.deadline)
            python = Path("/usr/bin/python3").resolve(strict=True)
            argv = [
                "/usr/bin/prlimit", _limit("as", resource.RLIMIT_AS, 2**31),
                _limit("cpu", resource.RLIMIT_CPU, 60),
                _limit("nproc", resource.RLIMIT_NPROC, 128),
                _limit("nofile", resource.RLIMIT_NOFILE, 128),
                _limit("fsize", resource.RLIMIT_FSIZE, 2**26), "--core=0:0",
                "--", "/usr/bin/bwrap", "--unshare-all", "--unshare-user",
                "--disable-userns", "--assert-userns-disabled", "--new-session",
                "--die-with-parent", "--cap-drop", "ALL", "--clearenv",
                "--ro-bind", "/usr/lib/x86_64-linux-gnu", "/usr/lib/x86_64-linux-gnu",
                "--ro-bind", f"/usr/lib/{python.name}", f"/usr/lib/{python.name}",
                "--ro-bind", "/usr/lib64", "/usr/lib64",
                "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64",
                "--ro-bind", str(python), "/usr/bin/python3",
                "--ro-bind", str(executable), "/cbm",
                "--ro-bind", str(WORKER), "/worker.py",
                "--ro-bind", str(source), "/input/project",
                "--proc", "/proc", "--remount-ro", "/proc", "--dev", "/dev",
                "--size", "268435456", "--tmpfs", "/tmp", "--remount-ro", "/", "--chdir", "/tmp",
            ]
            for key, value in {
                "HOME": "/tmp", "PATH": "/nonexistent", "LANG": "C.UTF-8",
                "CBM_CACHE_DIR": "/tmp/cache", "CBM_ALLOWED_ROOT": "/input/project",
                "CBM_WORKERS": "1", "CBM_SQLITE_MMAP_SIZE": "0", "CBM_MEM_BUDGET_MB": "1024",
                "CBM_SEMANTIC_ENABLED": "0", "CBM_GATE": "1",
                "CT_HOST_NETNS": os.readlink("/proc/self/ns/net"),
                "CT_HOST_PIDNS": os.readlink("/proc/self/ns/pid"),
            }.items():
                argv.extend(("--setenv", key, value))
            argv += ["--", "/usr/bin/python3", "-ISB", "/worker.py"]
            return self._run(argv, work, identity["config"]["limits"]["max_artifact_bytes"])

    def _run(self, argv, work, maximum):
        seconds = self.deadline - time.monotonic()
        if seconds <= 0:
            raise GraphUnavailable("cbm_deadline")
        output = work / "output.json"
        with output.open("xb") as stream:
            process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=stream,
                                       stderr=subprocess.DEVNULL, start_new_session=True,
                                       env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"})
            try:
                if process.wait(timeout=seconds):
                    raise GraphUnavailable("cbm_worker_failed")
            except subprocess.TimeoutExpired as exc:
                raise GraphUnavailable("cbm_deadline") from exc
            finally:
                if process.poll() is None:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait(timeout=5)
        try:
            result = json.loads(bounded_file(output, maximum))
        except (ValueError, RecursionError) as exc:
            raise GraphUnavailable("cbm_invalid_output") from exc
        if not isinstance(result, dict) or result.get("isolation_validated") is not True:
            raise GraphUnavailable("cbm_isolation_unverified")
        note(worker_version=VERSION, worker_launched=True)
        return result["raw"]


def experimental_provider(profile, settings, provider, snapshot):
    from .graph_artifacts import EphemeralGraphStore
    from .snapshot_graph import CompositeGraphProvider, SnapshotGraphProvider

    root = str(settings.codebase_memory_artifact_dir or "").strip()
    codebase = SnapshotGraphProvider(CodebaseMemoryStore(root) if root else _UnavailableStore("cbm_artifact_dir_required"),
                                     provider, snapshot)
    codebase.limitations = (
        "Codebase Memory CALLS are inferred navigation leads.",
        "Missing edges never establish dependency absence, test irrelevance or refutation.",
        "This projection omits non-call relationships and may collapse repeated call sites.",
    )
    if profile == "codebase_memory":
        return codebase
    graph_root = str(settings.graphify_snapshot_artifact_dir or "").strip()
    try:
        graphify_store = SnapshotGraphStore(graph_root) if graph_root else EphemeralGraphStore()
    except (ImportError, OSError, ValueError):
        graphify_store = _UnavailableStore("graphify_store_unavailable")
    return CompositeGraphProvider({"graphify": SnapshotGraphProvider(graphify_store, provider, snapshot),
                                   "codebase_memory": codebase}, selective=profile == "selective_graph")


class _UnavailableStore:
    def __init__(self, reason):
        self.reason = reason

    def load(self, *_args, **_kwargs):
        raise GraphUnavailable(self.reason)

    build = load
