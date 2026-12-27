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
