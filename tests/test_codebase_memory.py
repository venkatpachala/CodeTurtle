from core.repository_knowledge.retrieval_profile import retrieval_mode


def test_external_profiles_require_explicit_selection():
    from types import SimpleNamespace

    assert retrieval_mode(SimpleNamespace(retrieval_profile="codebase_memory")) == "codebase_memory"
    assert retrieval_mode(SimpleNamespace(retrieval_profile="graphify_codebase_memory")) == "graphify_codebase_memory"
    assert retrieval_mode(SimpleNamespace(retrieval_profile="auto", codebase_memory_artifact_dir="/cache")) == "lexical"


def test_wrong_binary_is_rejected_before_execution(tmp_path):
    import time

    import pytest

    from core.repository_knowledge.codebase_memory import _stage_binary
    from core.repository_knowledge.graph_artifacts import GraphUnavailable

    binary = tmp_path / "untrusted"
    binary.write_bytes(b"test bytes")
    staged = tmp_path / "staged"
    with pytest.raises(GraphUnavailable, match="cbm_binary_pin_mismatch"):
        _stage_binary(binary, staged, time.monotonic() + 30)
    assert not staged.stat().st_mode & 0o111


def test_export_keeps_anchored_calls_only():
    import sqlite3

    from core.repository_knowledge.codebase_memory_worker import read_graph

    with sqlite3.connect(":memory:") as db:
        db.executescript("""
          CREATE TABLE projects(name, root_path);
          CREATE TABLE nodes(id, project, label, name, file_path, start_line);
          CREATE TABLE edges(id, project, source_id, target_id, type, properties);
          INSERT INTO projects VALUES ('input-project','/input/project');
          INSERT INTO nodes VALUES
            (1,'input-project','Function','check','pkg/a.py',3),
            (2,'input-project','Method','value','pkg/b.py',5);
          INSERT INTO edges VALUES
            (1,'input-project',1,2,'CALLS','{"line":4}'),
            (2,'input-project',1,2,'CALLS','{}'),
            (3,'input-project',1,2,'WRITES','{"line":4}');
        """)
        graph = read_graph(db)

    assert [row["label"] for row in graph["nodes"]] == ["check", "value"]
    assert graph["edges"] == [{
        "source": "1", "target": "2", "source_file": "pkg/a.py", "source_location": "L4",
        "relation": "calls", "context": "CALLS", "confidence": "INFERRED", "_origin": "codebase_memory",
    }]


def test_combined_keeps_side_specific_artifact_provenance():
    import json
    from types import SimpleNamespace

    from core.repository_knowledge.snapshot_graph import CompositeGraphProvider, LeadResult
    from core.review.context_selection import source_origins

    def member(identity):
        return SimpleNamespace(query=lambda *_a, **_kw: LeadResult(
            "partial", artifact_id=identity,
            leads_json=json.dumps([{"path": "example.py", "line": 4, "artifact_id": identity}])))

    graph = CompositeGraphProvider({"graphify": member("graphify-a"), "codebase_memory": member("cbm-b")})
    result = graph.query("check", side="base", reserve_extra=lambda: True)
    origins = source_origins({"artifact_ids": result.artifact_ids, "matches": [{"relationships": result.leads}]},
                             "example.py", 3, 5, "callers")
    assert [row["artifact_id"] for row in origins] == ["graphify-a", "cbm-b"]
    capped = graph.query("check", side="base", reserve_extra=lambda: False)
    assert capped.artifact_ids == ("graphify-a",)
    assert "shared_query_budget" in capped.limitations


def test_codebase_artifact_does_not_cross_revision_or_side(tmp_path, monkeypatch):
    import pytest

    from core.input.snapshot import GitSnapshotProvider
    from core.repository_knowledge import codebase_memory
    from core.repository_knowledge.graph_artifacts import GraphUnavailable
    from core.repository_knowledge.snapshot_graph import SnapshotGraphProvider
    from tests.test_input_snapshot import git

    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init")
    git(repo, "config", "user.name", "fixture")
    git(repo, "config", "user.email", "fixture@example.invalid")
    (repo / "sample.py").write_text("def selected():\n    return 1\n")
    (repo / "test_use.py").write_text("from sample import selected\n\ndef test_use():\n    return selected()\n")
    git(repo, "add", ".")
    git(repo, "commit", "-m", "base")
    base = git(repo, "rev-parse", "HEAD")
    (repo / "sample.py").write_text("def selected():\n    return 2\n")
    git(repo, "commit", "-am", "head")
    provider = GitSnapshotProvider(repo)
    snapshot = provider.resolve(base)
    store = codebase_memory.CodebaseMemoryStore(tmp_path / "artifacts")

    def extract(self, projection, identity):
        assert (projection / "sample.py").read_bytes().endswith(b"return 1\n")
        assert identity["side"] == "base"
        return {
            "nodes": [
                {"id": "a", "label": "selected", "source_file": "sample.py", "source_location": "L1"},
                {"id": "b", "label": "test_use", "source_file": "test_use.py", "source_location": "L3"},
            ],
            "edges": [{"source": "b", "target": "a", "relation": "calls", "confidence": "INFERRED",
                       "source_file": "test_use.py", "source_location": "L4", "_origin": "codebase_memory"}],
        }

    monkeypatch.setattr(codebase_memory._Extractor, "extract", extract)
    artifact = store.build(provider, snapshot, "base", binary="/unused")
    head_path = store.path(provider, snapshot, "head")
    head_path.write_bytes(store.path(provider, snapshot, "base").read_bytes())
    with pytest.raises(GraphUnavailable, match="artifact_identity"):
        store.load(provider, snapshot, "head")
    graph = SnapshotGraphProvider(store, provider, snapshot)
    result = graph.query("selected", kind="tests", side="base", path="sample.py")
    assert result.artifact_id == artifact.id
    assert [lead["path"] for lead in result.leads] == ["test_use.py"]
    assert result.leads[0]["provenance"]["_origin"] == "codebase_memory"
