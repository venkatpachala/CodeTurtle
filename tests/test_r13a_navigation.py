"""Requested source feedback shares authenticated bytes without losing delivery."""
import copy
import json

import pytest

from core.repository_knowledge.snapshot_graph import LeadResult
from core.review.context_selection import (
    mark_request_delivery,
    pack_request_context,
    retrieve_context_questions,
)
from core.review.evidence_transport import EvidenceView
from core.review.source_tools import finalize_navigation, mark_navigation_delivery
from tests.test_context_questions import setup_case
from tests.test_r10_tools import invoke, package_entry
from tests.test_repository_exploration import request


def shared_context(tmp_path):
    before = "def accept(x):\n    return x\n\ndef submit(x):\n    return accept(x)\n"
    after = before.replace("accept(x):", "accept(x, strict=False):")
    _, _, _, tools, questions = setup_case(tmp_path, before, after, {})
    tools.evidence_view = EvidenceView(tools.provider, tools.snapshot)
    tools.impact.budget.ceilings = (64, 256, 500_000, 4)

    class Graph:
        def query(self, *args, **kwargs):
            edge = dict(path="app.py", line=5, source_path="app.py", source_symbol="submit",
                        target_path="app.py", target_symbol="accept", relation="calls",
                        artifact_id="navigation-fixture")
            return LeadResult("partial", "source_lead", "navigation-fixture", json.dumps([edge]))

    tools.impact.graph = Graph()
    rows = retrieve_context_questions(tools, [q for q in questions if q.side == "head"])
    assert len(rows) == 1 and rows[0]["role_status"] == "retrieved"
    calls = []
    navigation = invoke(tools, calls, request("resolve_symbol", "app.py", "submit"))
    assert navigation["result"]["observation"]["id"] == rows[0]["observation_refs"][0]
    return tools, rows, calls, navigation


def test_shared_role_and_requested_source_is_delivered_once_with_both_origins(tmp_path):
    tools, rows, calls, navigation = shared_context(tmp_path)
    original = copy.deepcopy(rows[0]["observations"][0])
    package = pack_request_context(
        dict(units=[], impact_context=rows, source_results=[package_entry(navigation)]),
        instruction="DATA", tools=tools, limit=15000)
    entry, = package["source_results"]
    role, = package["impact_context"]
    assert entry["result"]["observation"] == original
    assert role["observation_refs"] == [original["id"]]
    assert not role["observations"]
    assert role["lookup"]["relationships"][0]["artifact_id"] == "navigation-fixture"
    assert entry["result"]["provenance"]["origin"] == "ast"
    prompt = "DATA\nPACKAGE\n" + json.dumps(package)
    assert prompt.count(json.dumps(original)) == 1
    mark_request_delivery(tools, prompt, "semantic_discovery")
    mark_navigation_delivery(tools, calls, prompt, "semantic_discovery")
    finalize_navigation(tools, calls)
    assert rows[0]["role_status"] == "fulfilled"
    assert rows[0]["evidence_lifecycle"]["serialized_to"] == ["semantic_discovery"]
    assert navigation["delivered"]
    assert navigation["lifecycle"]["delivery"] == "delivered"


@pytest.mark.parametrize('room_for_role', [True, False])
def test_requested_feedback_precedes_oversized_automatic_role(tmp_path, room_for_role):
    tools, rows, calls, navigation = shared_context(tmp_path)
    # The source and question retain their authentic identities. A large lookup
    # diagnostic is optional model-visible metadata, preserved in the ledger.
    rows[0]["lookup"]["diagnostic"] = "automatic relationship details " * 500
    requested_only = pack_request_context(
        dict(units=[], impact_context=[], source_results=[package_entry(navigation)]), instruction="DATA")
    minimum = len("DATA\nPACKAGE\n" + json.dumps(requested_only))
    package = pack_request_context(
        dict(units=[], impact_context=rows, source_results=[package_entry(navigation)]),
        instruction="DATA", tools=tools, limit=4500 if room_for_role else minimum + 20)
    assert package["source_results"] == [package_entry(navigation)]
    if room_for_role:
        role, = package["impact_context"]
        assert role["observation_refs"] == rows[0]["observation_refs"]
        assert "lookup" not in role and rows[0]["lookup"]["diagnostic"]
    else:
        assert not package["impact_context"]
    assert tools.context_packing[-1]["packed_navigation"] == [navigation["id"]]
    assert any(row["field"] == "impact_context"
               and row["reason"] == ("provider_diagnostics_omitted_for_source" if room_for_role
                                     else "required_question_request_omission")
               for row in tools.context_packing[-1]["omissions"])
    prompt = "DATA\nPACKAGE\n" + json.dumps(package)
    mark_navigation_delivery(tools, calls, prompt, "semantic_discovery")
    finalize_navigation(tools, calls)
    assert navigation["lifecycle"]["delivery"] == "delivered"


@pytest.mark.parametrize("tamper", ["source_bytes", "registry"])
def test_forged_shared_source_never_marks_either_delivery(tmp_path, tamper):
    tools, rows, calls, navigation = shared_context(tmp_path)
    package = pack_request_context(
        dict(units=[], impact_context=rows, source_results=[package_entry(navigation)]),
        instruction="DATA", tools=tools, limit=15000)
    if tamper == "source_bytes":
        package["source_results"][0]["result"]["observation"]["text"] += "\nforged_source = True"
    else:
        tools.navigation_packets[navigation["id"]] = "unregistered packet"
    prompt = "DATA\nPACKAGE\n" + json.dumps(package)
    mark_request_delivery(tools, prompt, "semantic_discovery")
    mark_navigation_delivery(tools, calls, prompt, "semantic_discovery")
    assert rows[0]["role_status"] == "retrieved"
    assert not rows[0]["evidence_lifecycle"]["serialized_to"]
    assert not navigation["delivered"]
