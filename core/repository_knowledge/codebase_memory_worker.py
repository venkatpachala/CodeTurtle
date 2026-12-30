"""Isolated adapter for the pinned v0.13.0 SQLite schema."""
import hashlib
import json
import os
from pathlib import Path
import resource
import sqlite3
import subprocess

ROOT = "/input/project"
CACHE = Path("/tmp/cache")
MAX_NODES = 20_000
MAX_EDGES = 50_000
CONTROL_ROWS = {".codebase-memory/.semantic-input/" + name for name in (
    "git-context-v1", "global-extension-config-v1", "project-extension-config-v1", "include-listing-v1",
)}


def check_isolation():
    if (os.readlink("/proc/self/ns/net") == os.environ["CT_HOST_NETNS"]
            or os.readlink("/proc/self/ns/pid") == os.environ["CT_HOST_PIDNS"]
            or not os.statvfs(ROOT).f_flag & os.ST_RDONLY
            or not os.statvfs("/").f_flag & os.ST_RDONLY
            or os.statvfs("/tmp").f_blocks * os.statvfs("/tmp").f_frsize > 2**28):
        raise RuntimeError("worker isolation unavailable")
    for limit, cap in ((resource.RLIMIT_AS, 2**31), (resource.RLIMIT_CPU, 60),
                       (resource.RLIMIT_FSIZE, 2**26), (resource.RLIMIT_NPROC, 128)):
        if not 0 < resource.getrlimit(limit)[1] <= cap:
            raise RuntimeError("worker limit unavailable")


def read_graph(db):
    db.execute("PRAGMA trusted_schema=OFF")
    db.execute("PRAGMA query_only=ON")
    project = "input-project"
    if db.execute("SELECT name,root_path FROM projects LIMIT 2").fetchall() != [(project, ROOT)]:
        raise ValueError("foreign project")
    nodes, edges = [], []
    for index, (key, label, name, path, first) in enumerate(db.execute(
        "SELECT id,label,name,file_path,start_line FROM nodes "
        "WHERE project=? AND label IN ('Function','Method','Class','Module') "
        "AND length(name) <= 512 AND length(file_path) <= 1024 ORDER BY id LIMIT ?", (project, MAX_NODES + 1)
    )):
        if index >= MAX_NODES:
            raise ValueError("graph node limit")
        if label == "Module":
            name, first = path, 1
        if isinstance(path, str) and isinstance(name, str) and type(first) is int and first > 0:
            nodes.append(dict(id=str(key), label=name, source_file=path, source_location=f"L{first}"))
    for index, (source, target, path, props) in enumerate(db.execute(
        "SELECT edges.source_id,edges.target_id,nodes.file_path,edges.properties "
        "FROM edges JOIN nodes ON nodes.id=edges.source_id "
        "WHERE edges.project=? AND nodes.project=edges.project AND edges.type='CALLS' AND length(nodes.file_path)<=1024 "
        "AND length(edges.properties)<=8192 ORDER BY edges.id LIMIT ?", (project, MAX_EDGES + 1)
    )):
        if index >= MAX_EDGES:
            raise ValueError("graph edge limit")
        try:
            line = json.loads(props).get("line")
        except (ValueError, AttributeError, TypeError, RecursionError):
            continue
        if type(line) is int and line > 0:
            edges.append(dict(source=str(source), target=str(target), relation="calls",
                              source_file=path, source_location=f"L{line}", confidence="INFERRED",
                              _origin="codebase_memory", context="CALLS"))
    return dict(nodes=nodes, edges=edges)


def main():
    check_isolation()
    os.umask(0o077)
    CACHE.mkdir(mode=0o700)
    (CACHE / "config.json").write_text('{"ui_enabled":false}\n')
    # This release's CLI can start a daemon. Only the private PID namespace and
    # private tmpfs survive until this worker exits.
    report = Path("/tmp/index.json")
    with report.open("xb") as output:
        subprocess.run(["/cbm", "cli", "index_repository", "--repo-path", ROOT],
                       stdout=output, check=True)
    with report.open("rb") as source:
        receipt = json.loads(source.read(1_000_000))
        if source.read(1):
            raise ValueError("index report limit")
    counters = ("parse_partial_count", "parse_unusable_count", "not_indexed_files_count", "skipped_count")
    if (receipt.get("project") != "input-project" or receipt.get("status") != "indexed"
            or any(type(receipt.get(k)) is not int or receipt[k] < 0 for k in counters)
            or receipt["parse_unusable_count"]):
        raise ValueError("incomplete index")
    root = Path(ROOT)
    expected = {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in root.rglob("*.py") if p.is_file()}
    with sqlite3.connect("file:/tmp/cache/input-project.db?mode=ro", uri=True) as db:
        raw = read_graph(db)
        if db.execute("PRAGMA user_version").fetchone() != (7,):
            raise ValueError("index format mismatch")
        limit = 200 + len(CONTROL_ROWS)
        rows = db.execute("SELECT rel_path,sha256 FROM file_hashes WHERE project=? LIMIT ?",
                          ("input-project", limit + 1)).fetchall()
        if len(rows) > limit:
            raise ValueError("index inventory limit")
        indexed = {path: signature for path, signature in rows if path not in CONTROL_ROWS}
        if any(expected.get(path) != signature for path, signature in indexed.items()):
            raise ValueError("index source mismatch")
    raw["failed_sources"] = sorted(expected.keys() - indexed.keys())
    raw["index_coverage"] = {k: receipt[k] for k in counters}
    print(json.dumps(dict(isolation_validated=True, raw=raw), separators=(",", ":")))


if __name__ == "__main__":
    main()
