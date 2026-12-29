"""Incoming calls to a class are navigation leads for its own initializer."""
from copy import deepcopy

import pytest

from core.repository_knowledge.graph_artifacts import SnapshotGraphStore
from core.repository_knowledge.snapshot_graph import SnapshotGraphProvider
from core.review.context_selection import retrieve_context_questions
from tests.test_context_questions import setup_case
from tests.test_snapshot_graphify import IDENTITY, RecordedExtractor


def initializer(tmp_path, *, shadow=False, conflict=False):
    before = "class Policy:\n    pass\nclass Quota(Policy):\n    def __init__(self, amount):\n        self.amount = amount\n"
    after = before.replace("amount):", "amount, strict):")
    caller = "from app import Quota as Limit\ndef allocate(" + ("Limit" if shadow else "") + "):\n    return Limit(7)\n"
    target = tmp_path / (tmp_path.name + "-target")
    target.mkdir()
    provider, snapshot, _, tools, questions = setup_case(
        target, before, after, {"consumer.py": caller})
    store = SnapshotGraphStore(tmp_path / "graph", identity=IDENTITY)
    raw = {
        "nodes": [
            dict(id="quota", label="Quota", source_file="app.py", source_location="L3"),
            dict(id="init", label=".__init__()", source_file="app.py", source_location="L4"),
            dict(id="client", label="allocate()", source_file="consumer.py", source_location="L2"),
        ],
        "edges": [
            dict(source="quota", target="init", relation="method", source_file="app.py", source_location="L4"),
            dict(source="client", target="quota", relation="calls", source_file="consumer.py", source_location="L3"),
        ],
    }
    if conflict:
        raw["nodes"].append(deepcopy(raw["nodes"][0]))
    for side in ("head", "base"):
        store.build(provider, snapshot, side, extractor=RecordedExtractor(raw))
    tools.impact.graph = SnapshotGraphProvider(store, provider, snapshot)
    return tools, [q for q in questions if q.symbol == "Quota.__init__" and q.relation == "callers"]


@pytest.mark.parametrize("combined", [True, False])
def test_initializer_queries_recover_class_alias_without_claiming_dispatch(tmp_path, combined):
    tools, questions = initializer(tmp_path)
    if not combined:
        tools.impact.graph = None
    rows = retrieve_context_questions(tools, questions)
    assert {r["question"]["side"] for r in rows} == {"base", "head"}
    for row in rows:
        assert row["role_status"] == "retrieved"
        assert "return Limit(7)" in row["observations"][0]["text"]
        assert row["source_navigation"][0]["relation"] == "class_invocation"
        assert row["source_navigation"][0]["runtime_dispatch"] == "unestablished"
        assert row["analytical_context"] == "unestablished"
        if combined:
            edge, = row["lookup"]["relationships"]
            assert edge["target_symbol"] == "Quota"
            assert edge["target_id"] == "quota"
            assert row["evidence_lifecycle"]["graph_relationship_anchored"]
    assert tools.impact.budget.queries <= 4


def test_shadowed_constructor_alias_does_not_fulfill_role(tmp_path):
    tools, questions = initializer(tmp_path, shadow=True)
    rows = retrieve_context_questions(tools, questions)
    assert rows and not any(row["observation_refs"] for row in rows)


def test_conflicting_class_identity_cannot_seed_incoming_edges(tmp_path):
    tools, _ = initializer(tmp_path, conflict=True)
    assert not tools.impact.graph.query("Quota.__init__", path="app.py").leads
    assert not tools.impact.graph.query("Quota.__init__", path="app.py", kind="callees").leads
