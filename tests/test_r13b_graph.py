"""Authenticated constructor navigation with incomplete Graphify artifacts."""
import pytest

from core.repository_knowledge.graph_artifacts import SnapshotGraphStore
from core.repository_knowledge.snapshot_graph import SnapshotGraphProvider
from core.review.context_selection import retrieve_context_questions
from tests.test_context_questions import setup_case
from tests.test_snapshot_graphify import IDENTITY, RecordedExtractor


def _graph(tmp_path, *, initializer=True, conflicting=False, extra_edges=()):
    before = "class Invoice:\n    def __init__(self, amount):\n        self.amount = amount\n"
    after = before.replace("amount):", "amount, category):")
    caller = "from app import Invoice as Bill\ndef issue():\n    return Bill(9)\n"
    target = tmp_path / (tmp_path.name + "-target")
    target.mkdir()
    provider, snapshot, _, tools, questions = setup_case(target, before, after, {"client.py": caller})
    store = SnapshotGraphStore(tmp_path / "graph", identity=IDENTITY)
    raw = {
        "nodes": [
            dict(id="class", label="Invoice", source_file="app.py", source_location="L1"),
            dict(id="caller", label="issue()", source_file="client.py", source_location="L2"),
            dict(id="outside", label="external", source_file="external.py", source_location="L1"),
            dict(id="unsupported", label="value", source_file="app.py", source_location="L3"),
        ],
        "edges": [
            dict(source="caller", target="class", relation="calls", source_file="client.py", source_location="L3"),
            dict(source="outside", target="class", relation="calls", source_file="client.py", source_location="L3"),
            *extra_edges,
        ],
    }
    if initializer:
        raw["nodes"].append(dict(id="init", label=".__init__()", source_file="app.py", source_location="L2"))
    if conflicting:
        raw["nodes"].append(dict(raw["nodes"][-1]))
    for side in ("head", "base"):
        selected = raw if side == "head" else {**raw, "edges": raw["edges"][1:]}
        store.build(provider, snapshot, side, extractor=RecordedExtractor(selected))
    tools.impact.graph = SnapshotGraphProvider(store, provider, snapshot)
    return tools, tuple(q for q in questions if q.symbol == "Invoice.__init__" and q.relation == "callers")


def test_missing_initializer_node_keeps_authenticated_class_call_in_head(tmp_path):
    tools, questions = _graph(tmp_path, initializer=False)
    graph = tools.impact.graph
    result = graph.query("Invoice.__init__", path="app.py")
    edge, = result.leads
    assert edge["target_id"] == "class" and edge["target_symbol"] == "Invoice"
    assert edge["seed_resolution"] == "declaring_class_navigation"
    assert edge["resolution"] == "source_anchored_lead"
    for kind in ("node", "callees", "imports"):
        assert not graph.query("Invoice.__init__", path="app.py", kind=kind).leads
    assert not graph.query("Invoice.__init__", side="base", path="app.py").leads
    assert not graph.query("Invoice.__init__").leads
    head, = [q for q in questions if q.side == "head"]
    role, = retrieve_context_questions(tools, [head])
    assert role["evidence_lifecycle"]["graph_relationship_anchored"]
    assert role["source_navigation"][0]["runtime_dispatch"] == "unestablished"


def test_initializer_conflict_cannot_use_class_call_fallback(tmp_path):
    tools, _ = _graph(tmp_path, conflicting=True)
    result = tools.impact.graph.query("Invoice.__init__", path="app.py")
    assert result.status == "ambiguous"
    assert not result.leads


@pytest.mark.parametrize("initializer", [False, True])
def test_graph_rejection_breakdown_separates_quarantine_and_definition_mismatch(tmp_path, initializer):
    tools, _ = _graph(tmp_path, initializer=initializer)
    graph = tools.impact.graph
    graph.query("Invoice.__init__", path="app.py")
    diagnostics = graph.availability["head"]
    assert diagnostics["invalid_entries"] == 3
    assert diagnostics["rejections"] == {
        "quarantined_node:foreign_source": 1,
        "quarantined_edge:quarantined_or_unknown_endpoint": 1,
        "unsupported_node_kind": 1,
    }
    assert diagnostics["raw_nodes"] == 4 + int(initializer)
    assert diagnostics["raw_edges"] == 2
    assert diagnostics["validated_node_records"] == 2 + int(initializer)


def test_directional_validation_rejects_unvalidated_endpoint_and_outside_scope(tmp_path):
    def edge(source, target, line, *, relation="calls"):
        return dict(source=source, target=target, source_file="client.py",
                    source_location=f"L{line}", relation=relation)
    tools, _ = _graph(tmp_path, extra_edges=[
        edge("caller", "class", 1), edge("unsupported", "class", 3),
        edge("caller", "class", 3, relation="references"),
    ])
    graph = tools.impact.graph
    result = graph.query("Invoice.__init__", path="app.py")
    assert [(lead["line"], lead["source_id"]) for lead in result.leads] == [(3, "caller")]
    assert graph.availability["head"]["directional_edge_rejections"] == {
        "outside_source_scope": 1, "unvalidated_endpoint": 1,
    }
    assert graph.availability["head"]["other_relationship_records"] == 1
