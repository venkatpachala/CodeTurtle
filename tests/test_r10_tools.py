"""Lifecycle and wire-level tests using pinned fixtures and scripted leads."""

import copy
import json
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import pytest

from core.repository_knowledge.snapshot_graph import LeadResult
from core.review.budget import ReviewBudget
from core.review.context_selection import pack_request_context
from core.review.evidence_transport import EvidenceView
from core.review.source_tools import (
    SourceRequest,
    explore,
    finalize_navigation,
    mark_navigation_delivery,
    navigation_feedback_in_prompt,
)
from tests.test_context_questions import setup_case
from tests.test_repository_exploration import fixture, request


def invoke(tools, calls, payload=None, *, budget=None, capacity=True, reason="exploration_budget"):
    return explore(
        tools, SourceRequest.model_validate(payload or request()), calls=calls,
        review_budget=budget or ReviewBudget(), origin="hypothesis-1",
        question="Which code handles the missing input?", capacity=capacity, defer_reason=reason,
        stage="semantic_proof",
    )


def package_entry(record):
    return {key: record[key] for key in ("id", "question", "request", "result")}


def wire(entries):
    return "guidance\nPACKAGE\n" + json.dumps({"source_results": entries})


def test_delivery_requires_exact_registered_source_and_tracks_physical_work(tmp_path):
    _, tools = fixture(tmp_path)
    calls = []
    entry = invoke(tools, calls)
    life = entry["lifecycle"]
    observation = entry["result"]["observation"]
    assert life["states"] == ["requested", "validated", "admitted", "scheduled",
                              "executed", "authenticated", "captured"]
    assert life["evidence_refs"] == [observation["id"]]
    assert life["queries"] == life["spans"] == 1 and life["characters"] > 0

    forged = copy.deepcopy(package_entry(entry))
    forged["result"]["observation"]["text"] += "\nforged = True"
    assert not navigation_feedback_in_prompt(wire([forged]), entry)
    mark_navigation_delivery(tools, calls, wire([forged]), "semantic_proof")
    assert not entry["delivered"]
    mark_navigation_delivery(tools, calls, wire([package_entry(entry)]), "semantic_proof")
    finalize_navigation(tools, calls)
    assert entry["delivered"] and life["delivery"] == "delivered"
    assert life["states"][-2:] == ["packed", "delivered"]


def test_captured_omission_and_unsent_result_are_distinct(tmp_path):
    _, tools = fixture(tmp_path)
    calls = []
    first = invoke(tools, calls)
    second = invoke(tools, calls, request(side="base"))
    sent = pack_request_context({"source_results": [package_entry(first)]},
                                instruction="guidance", limit=450, tools=tools, stage="semantic_proof")
    assert not sent.get("source_results")
    finalize_navigation(tools, calls)
    assert first["lifecycle"]["delivery"] == second["lifecycle"]["delivery"] == "captured_not_delivered"
    assert first["lifecycle"]["delivery_reason"] == "navigation_request_omission"
    assert second["lifecycle"]["delivery_reason"] == "no_successful_followup"


@pytest.mark.parametrize(("kind", "reason", "outcome"), [
    ("capacity", "competing_request", "deferred"),
    ("capacity", "unsupported_navigation", "unsupported"),
    ("cancel", "exploration_budget", "cancelled"),
    ("deadline", "exploration_budget", "deadline_exceeded"),
    ("limit", "exploration_budget", "budget_exhausted"),
])
def test_unscheduled_requests_leave_a_distinct_terminal_record(tmp_path, kind, reason, outcome):
    _, tools = fixture(tmp_path)
    budget = ReviewBudget(max_wall_seconds=0 if kind == "deadline" else 300)
    if kind == "cancel":
        budget.cancel()
    if kind == "limit":
        tools.impact.budget.max_queries = 0
    entry = invoke(tools, [], budget=budget, capacity=kind != "capacity", reason=reason)
    life = entry["lifecycle"]
    assert not entry["attempted"] and life["queries"] == life["spans"] == 0
    assert life["outcome"] == outcome and life["delivery"] == "not_applicable"


def test_concurrent_repeat_has_one_execution_and_distinct_stable_occurrences(tmp_path):
    _, tools = fixture(tmp_path)
    calls = []
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows = list(pool.map(lambda _: invoke(tools, calls), range(2)))
    assert len({row["request_key"] for row in rows}) == 1
    assert len({row["id"] for row in rows}) == 2
    assert sum(row["lifecycle"]["queries"] for row in rows) == 1
    assert {row["lifecycle"]["outcome"] for row in rows} == {"captured", "deferred"}
    replay = invoke(tools, [], capacity=False)
    assert replay["id"] == calls[0]["id"]


def test_qualified_test_search_falls_back_to_terminal_member_reference(tmp_path):
    (tmp_path / "tests").mkdir()
    _, _, _, tools, _ = setup_case(tmp_path, extras={
        "tests/test_policy.py": "def test_apply():\n    assert worker.apply(2) == 2\n",
    })
    tools.evidence_view = EvidenceView(tools.provider, tools.snapshot)
    payload = request("find_related_tests", "app.py", "Worker.apply")
    entry = invoke(tools, [], payload)
    observation = entry["result"]["observation"]
    assert observation["path"] == "tests/test_policy.py"
    assert "worker.apply(2)" in observation["text"]
    assert entry["result"]["provenance"]["origin"] == "lexical"


def test_graph_edge_survives_same_anchor_lexical_lookup_and_exact_followup_read(tmp_path):
    (tmp_path / "tests").mkdir()
    _, _, _, tools, _ = setup_case(tmp_path, extras={
        "tests/test_policy.py": "def test_apply():\n    assert worker.apply(2) == 2\n",
    })
    tools.evidence_view = EvidenceView(tools.provider, tools.snapshot)

    def graph(symbol, **kwargs):
        return LeadResult("partial", "inferred", "fixture-artifact", json.dumps([{
            "path": "tests/test_policy.py", "line": 2, "source_path": "tests/test_policy.py",
            "target_path": "app.py", "relation": "calls", "artifact_id": "fixture-artifact",
        }]))

    tools.impact.graph = SimpleNamespace(query=graph)
    calls = []
    direct = invoke(tools, calls, request("find_related_tests", "app.py", "Worker.apply"))
    reread = invoke(tools, calls, request(path="tests/test_policy.py", line=2))
    result = direct["result"]
    assert result["provenance"]["origin"] == "graph" and result["relationships"][0]["line"] == 2
    assert reread["result"]["observation"]["id"] == result["observation"]["id"]
    provenance = reread["result"]["provenance"]
    assert provenance["origin"] == "source" and provenance["graph_assisted"]
    assert reread["lifecycle"]["shared_observation"] and reread["lifecycle"]["spans"] == 0
    assert provenance["graph_leads"][0]["relationships"][0]["artifact_id"] == "fixture-artifact"


def test_already_available_exact_result_reuses_source_without_query(tmp_path):
    _, tools = fixture(tmp_path)
    first = invoke(tools, [])
    sibling = copy.copy(tools)
    sibling.directed_requests = set()
    second = invoke(sibling, [])
    assert second["lifecycle"]["outcome"] == "duplicate_reused"
    assert not second["attempted"] and second["lifecycle"]["queries"] == 0
    assert second["lifecycle"]["evidence_refs"] == first["lifecycle"]["evidence_refs"]


def test_cache_rejects_packet_stored_under_incompatible_side_and_raw_metadata(tmp_path):
    _, tools = fixture(tmp_path)
    first = invoke(tools, [])
    head_key, cached = next(iter(tools.impact.tool_cache.items()))
    base_key = (head_key[0], "base", *head_key[2:])
    tools.impact.tool_cache[base_key] = cached
    wrong_side = invoke(tools, [], request(side="base"))
    assert wrong_side["lifecycle"]["outcome"] == "rejected"
    assert wrong_side["result"]["error"] == "cached_lookup_identity_mismatch"
    assert "observation" not in wrong_side["result"]

    sibling = copy.copy(tools)
    sibling.directed_requests = set()
    tools.impact.tool_cache[head_key] = json.dumps(first["result"] | {"symbol": "unbound"})
    forged = invoke(sibling, [])
    assert forged["lifecycle"]["outcome"] == "rejected"
    assert "observation" not in forged["result"]


def test_distinct_origins_in_same_worker_reuse_authenticated_capture(tmp_path):
    _, tools = fixture(tmp_path)
    calls = []
    first = invoke(tools, calls)
    other = explore(tools, SourceRequest.model_validate(request()), calls=calls,
                    review_budget=ReviewBudget(), origin="hypothesis-2",
                    question="Which code handles the missing input?", capacity=True)
    assert other["lifecycle"]["outcome"] == "duplicate_reused"
    assert other["lifecycle"]["evidence_refs"] == first["lifecycle"]["evidence_refs"]
    assert not other["attempted"] and other["lifecycle"]["queries"] == 0


def test_cancel_after_capture_preserves_authenticated_reference_without_delivery(tmp_path, monkeypatch):
    from core.review import source_tools

    _, tools = fixture(tmp_path)
    budget = ReviewBudget()
    lookup = source_tools._lookup

    def cancelled_after_lookup(*args):
        result = lookup(*args)
        budget.cancel()
        return result

    monkeypatch.setattr(source_tools, "_lookup", cancelled_after_lookup)
    calls = []
    row = invoke(tools, calls, budget=budget)
    finalize_navigation(tools, calls)
    assert row["lifecycle"]["outcome"] == "cancelled"
    assert row["lifecycle"]["delivery"] == "captured_not_delivered"
    assert len(row["lifecycle"]["evidence_refs"]) == 1
    assert row["lifecycle"]["spans"] == 1
    assert "observation" not in row["result"]
