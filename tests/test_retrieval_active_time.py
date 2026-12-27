"""Active local allowances are shared and independent of provider waiting."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from core.repository_knowledge.snapshot_graph import RetrievalBudget
from core.repository_knowledge.graph_artifacts import GraphUnavailable
from core.review.budget import ReviewBudget, BudgetExceeded


@pytest.fixture
def clock(monkeypatch):
    now = [100.0]
    monkeypatch.setattr('core.repository_knowledge.snapshot_graph.time.monotonic', lambda: now[0])
    return now


def test_provider_wait_does_not_exhaust_local_work(clock):
    budget = RetrievalBudget(max_seconds=30)
    review = ReviewBudget(started=100, max_wall_seconds=300)
    budget.bind_review(review)
    clock[0] += 40
    with budget.active():
        assert budget.reserve()
        clock[0] += 2
        assert budget.admit(('head', 'path'), 20)
    assert budget.active_seconds == 2
    assert review.remaining() == 258
    assert budget.remaining() == 28


def test_expensive_local_work_exhausts_even_without_provider(clock):
    budget = RetrievalBudget(max_seconds=3)
    with pytest.raises(GraphUnavailable, match='retrieval_deadline'):
        with budget.active():
            clock[0] += 4
    assert budget.active_seconds == 4
    assert not budget.reserve()


def test_nested_requests_and_exceptions_do_not_double_charge(clock):
    budget = RetrievalBudget()
    with pytest.raises(ValueError):
        with budget.active():
            clock[0] += 1
            with budget.active():
                clock[0] += 2
            raise ValueError('failed local lookup')
    assert budget.active_seconds == 3
    assert budget._active == {}
    clock[0] += 90
    with budget.active():
        assert budget.remaining() == 27
    assert budget.work_seconds == {'tool_execution': 3}


@pytest.mark.parametrize('waiting', [False, True])
def test_review_cancellation_remains_authoritative(clock, waiting):
    budget = RetrievalBudget()
    review = ReviewBudget(started=100)
    budget.bind_review(review)
    if waiting:
        clock[0] += 40
    review.cancel()
    with pytest.raises(BudgetExceeded, match='cancelled'):
        with budget.active():
            pytest.fail('cancelled work entered')


def test_overall_deadline_caps_local_deadline(clock):
    budget = RetrievalBudget(max_seconds=30)
    budget.bind_review(ReviewBudget(started=100, max_wall_seconds=10))
    clock[0] += 9
    with budget.active():
        assert budget.deadline() == 110
    clock[0] += 2
    with pytest.raises(BudgetExceeded, match='deadline'):
        budget.remaining()


def test_concurrent_graph_and_lexical_share_aggregate_time(clock):
    budget = RetrievalBudget(max_seconds=10)
    entered, release = Barrier(3), Barrier(3)

    def work(category):
        with budget.active(category):
            entered.wait()
            release.wait()
            return budget.remaining()

    with ThreadPoolExecutor(max_workers=2) as pool:
        graph = pool.submit(work, 'graph_extraction')
        lexical = pool.submit(work, 'retrieval')
        entered.wait()
        clock[0] += 2
        assert budget.remaining() == 6
        assert budget.deadline() == 105
        release.wait()
        assert graph.result() == lexical.result() == 6
    assert budget.active_seconds == 4
    assert budget.work_seconds == {'graph_extraction': 2, 'retrieval': 2}


def test_cancellation_during_local_work_retains_usage(clock):
    budget = RetrievalBudget()
    review = ReviewBudget(started=100)
    budget.bind_review(review)
    with pytest.raises(BudgetExceeded, match='cancelled'):
        with budget.active():
            clock[0] += 3
            review.cancel()
    assert budget.active_seconds == 3
    assert not budget._active


def test_real_directed_tool_after_provider_wait_and_duplicate_reuse(tmp_path, clock):
    from tests.test_repository_exploration import fixture, request
    from core.review.source_tools import SourceRequest, explore
    _, tools = fixture(tmp_path)
    budget = tools.impact.budget
    review = ReviewBudget(started=100)
    budget.bind_review(review)
    clock[0] += 40
    payload = SourceRequest.model_validate(request())
    calls = []
    first = explore(tools, payload, calls=calls, review_budget=review, origin='first',
                    question='Read the unchanged policy', capacity=True)
    assert first['result']['status'] == 'captured'
    queries = budget.queries
    second = explore(tools, payload, calls=calls, review_budget=review, origin='second',
                     question='Reuse the policy', capacity=True)
    assert second['result']['status'] == 'captured'
    assert second['reused']
    assert budget.queries == queries
    review.cancel()
    denied = explore(tools, payload, calls=calls, review_budget=review, origin='third',
                     question='Cancelled', capacity=True)
    assert denied['result']['error'] == 'review_cancelled_or_exhausted'
    assert budget.queries == queries


def test_operation_map_accounts_for_source_reads_and_reports_side_omissions(tmp_path, clock, monkeypatch):
    from core.review.navigation import impact_map
    from tests.test_context_questions import setup_case

    _, _, _, tools, questions = setup_case(tmp_path)
    budget = tools.impact.budget
    budget.max_seconds = 3
    original = type(tools.provider).read
    sides = []

    def slow_read(provider, snapshot, path, side):
        sides.append(side)
        clock[0] += 2
        return original(provider, snapshot, path, side)

    monkeypatch.setattr(type(tools.provider), "read", slow_read)
    clock[0] += 40  # Provider waiting before local navigation.
    row, = impact_map(tools, questions, [])
    assert sides == ["base", "head"]
    assert set(row["sides"]) == {"base"}
    assert row["omissions"] == {"head": "retrieval_deadline"}
    assert budget.work_seconds == {"retrieval": 4}


def test_changed_operation_capture_stops_on_active_exhaustion(tmp_path, clock, monkeypatch):
    from core.agent.semantic import _authenticate_changed_files
    from tests.test_repository_exploration import fixture

    bundle, tools = fixture(tmp_path)
    budget = tools.impact.budget
    budget.max_seconds = 3
    original = type(tools.provider).read
    reads = []

    def slow_read(provider, snapshot, path, side):
        reads.append((path, side))
        clock[0] += 4
        return original(provider, snapshot, path, side)

    monkeypatch.setattr(type(tools.provider), "read", slow_read)
    assert _authenticate_changed_files(tools, bundle.units) == []
    assert reads == [("app.py", "base")]
    assert tools.operation_capture_omissions == [{"path": "app.py", "reason": "retrieval_deadline"}]
    assert not tools.source_observations
    assert budget.work_seconds == {"retrieval": 4}


@pytest.mark.parametrize("missing_head", [False, True])
def test_investigation_wall_includes_lookup_and_provider_or_preproof_stop(tmp_path, clock, monkeypatch, missing_head):
    import json

    from core.agent.bundle_agent import BundleAgent
    from core.review import investigation
    from tests.test_semantic_review import assessment, pinned_tools, proof_for

    bundle, tools = pinned_tools(tmp_path)
    source_window = investigation.source_window

    def timed_window(adapter, path, symbol, side, anchor):
        clock[0] += 2
        if missing_head and side == "head":
            return {"path": path, "side": side, "error": "unavailable"}
        return source_window(adapter, path, symbol, side, anchor)

    monkeypatch.setattr(investigation, "source_window", timed_window)

    def respond(prompt):
        if "source_spans" not in prompt:
            return json.dumps({"assessments": [assessment(regression=True)]})
        clock[0] += 7
        return json.dumps(proof_for(prompt))

    result = BundleAgent(llm=respond, discovery_protocol="semantic").run_result(bundle, tools)
    proof, = result.proof_runs
    assert bool(proof["attempts"]) is (not missing_head)
    assert proof["wall_seconds"] == (4 if missing_head else 11)


def test_late_retrieval_keeps_capture_in_tool_trace(tmp_path, clock, monkeypatch):
    from core.review import source_tools
    from tests.test_repository_exploration import fixture, request

    _, tools = fixture(tmp_path)
    budget = tools.impact.budget
    lookup = source_tools._lookup

    def slow_lookup(*args):
        result = lookup(*args)
        clock[0] += budget.max_seconds + 1
        return result

    monkeypatch.setattr(source_tools, '_lookup', slow_lookup)
    calls = []
    row = source_tools.explore(tools, source_tools.SourceRequest.model_validate(request()),
                               calls=calls, review_budget=None, origin='first',
                               question='Read the unchanged policy', capacity=True)
    source_tools.finalize_navigation(tools, calls)
    assert row['lifecycle']['outcome'] == 'deadline_exceeded'
    assert row['lifecycle']['delivery'] == 'captured_not_delivered'
    assert row['lifecycle']['evidence_refs']
    assert 'observation' not in row['result']
