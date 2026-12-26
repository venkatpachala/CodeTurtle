"""Offline qualification of non-reserving proof admission advice."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import json

import pytest
from pydantic import BaseModel

from core.gateway.gateway import AIGateway
from core.gateway.pricing import estimate_input_tokens, quote_nano
from core.gateway.providers import openai_provider
from core.gateway.spend import SpendLedger
from core.review.budget import BudgetExceeded, ReviewBudget


MODEL = "gpt-6.2-sol"
LANE = "case"
QUOTE_ARGS = {"lane": LANE, "model": MODEL, "prompt": "abcdef", "max_output_tokens": 5}
QUOTE = quote_nano(MODEL, 2, 5)


class ProofResponse(BaseModel):
    observation: str


def test_review_advice_respects_stage_slots_and_character_cap_without_consuming_them():
    budget = ReviewBudget(max_model_calls=3, max_prompt_chars=3)
    assert budget.assess("a", lane="discovery").admissible is True
    assert budget.calls == budget.prompt_chars == budget.provider_attempts == 0
    budget.reserve("a", lane="discovery")
    assert budget.assess("bc", lane="discovery").reason == "review_call_limit"
    assert budget.assess("bcd", lane="verification").reason == "review_prompt_limit"
    assert budget.assess("bc", lane="verification").admissible is True
    budget.reserve("bc", lane="verification")
    with pytest.raises(BudgetExceeded, match="exhausted"):
        budget.reserve("x", lane="verification")


def test_review_advice_rejects_deadline_and_cancellation():
    budget = ReviewBudget(max_wall_seconds=0)
    assert budget.assess("a").reason == "deadline_exceeded"
    budget.cancel()
    assert budget.assess("a").reason == "cancelled"


@pytest.mark.parametrize(
    "overall, lane_cap, denied_reason",
    [(QUOTE, QUOTE * 2, "spend_overall_limit"), (QUOTE * 2, QUOTE, "spend_lane_limit")],
)
def test_financial_advice_uses_same_exact_fit_and_outstanding_as_reserve(overall, lane_cap, denied_reason):
    ledger = SpendLedger(overall, {LANE: lane_cap}, allow_estimates=True)
    first = ledger.assess(**QUOTE_ARGS)
    assert (first.admissible, first.estimated_nano, first.headroom_nano) == (True, QUOTE, QUOTE)
    assert ledger.records == [] and ledger.requests == ledger.committed() == 0
    reserved = ledger.reserve(**QUOTE_ARGS)
    assert reserved.id == 1 and reserved.reserved_nano == first.estimated_nano
    denied = ledger.assess(**QUOTE_ARGS)
    assert (denied.admissible, denied.reason, denied.headroom_nano) == (False, denied_reason, 0)
    with pytest.raises(BudgetExceeded, match="would exceed"):
        ledger.reserve(**QUOTE_ARGS)
    ledger.release_unsent(reserved)
    assert ledger.assess(**QUOTE_ARGS) == first


def test_competing_advice_cannot_double_reserve_single_financial_slot():
    ledger = SpendLedger(QUOTE, {LANE: QUOTE}, allow_estimates=True)
    barrier = Barrier(2)

    def attempt():
        advice = ledger.assess(**QUOTE_ARGS)
        barrier.wait(timeout=5)
        try:
            reservation = ledger.reserve(**QUOTE_ARGS)
        except BudgetExceeded:
            return advice.admissible, None
        return advice.admissible, reservation.id

    with ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = list(executor.map(lambda _: attempt(), range(2)))
    assert all(admissible for admissible, _ in outcomes)
    assert {row for _, row in outcomes} == {None, 1}
    assert ledger.requests == 1 and ledger.committed() == QUOTE


def test_spend_advice_inherits_existing_fail_closed_controls():
    ledger = SpendLedger(QUOTE, {LANE: QUOTE})
    assert ledger.assess(**QUOTE_ARGS).reason == "spend_estimate_unauthorized"
    assert ledger.assess(**(QUOTE_ARGS | {"lane": "foreign"})).reason == "spend_lane_unauthorized"
    assert ledger.assess(**(QUOTE_ARGS | {"model": "unpriced", "qualified_input_tokens": 2})).reason == "spend_unpriced_request"
    assert ledger.assess(**(QUOTE_ARGS | {"qualified_input_tokens": 2})).admissible is True
    reservation = ledger.reserve(**(QUOTE_ARGS | {"qualified_input_tokens": 2}))
    ledger.reconcile(reservation, None, outcome="failed")
    assert ledger.assess(**QUOTE_ARGS).reason == "spend_halted"
    zero = SpendLedger(0, {LANE: 0}, allow_estimates=True)
    assert zero.assess(**QUOTE_ARGS).reason == "spend_overall_limit"


def test_cache_discount_never_assumed_at_advice_time():
    ledger = SpendLedger(QUOTE * 3, {LANE: QUOTE * 3}, allow_estimates=True)
    advice = ledger.assess(**QUOTE_ARGS)
    reservation = ledger.reserve(**QUOTE_ARGS)
    assert advice.estimated_nano == quote_nano(MODEL, 2, 5)
    ledger.reconcile(
        reservation,
        {"input_tokens": 2, "output_tokens": 2,
         "input_tokens_details": {"cached_tokens": 1, "ttl_30m_tokens": 1}},
        outcome="completed",
    )
    assert ledger.spent_nano == quote_nano(MODEL, 2, 2, cached_tokens=1, write_30m_tokens=1)
    assert ledger.assess(**QUOTE_ARGS).estimated_nano == advice.estimated_nano


def test_gateway_advice_prices_same_schema_payload_used_for_invocation(monkeypatch):
    gateway = AIGateway()
    ledger = SpendLedger(100_000_000, {LANE: 100_000_000}, allow_estimates=True)
    monkeypatch.setattr(gateway, "_get_provider", lambda _: (openai_provider, MODEL))
    monkeypatch.setattr(openai_provider, "active_ledger", lambda: ledger)
    monkeypatch.setattr(openai_provider, "_api_key", lambda _: pytest.fail("preflight must not access credentials"))
    monkeypatch.setenv("OPENAI_SPEND_LANE", LANE)
    prompt = "prove the outcome for é"
    budget = ReviewBudget()
    advice = gateway.assess_budget(prompt, max_tokens=23, response_schema=ProofResponse, budget=budget)
    assert advice.admissible is True
    assert ledger.requests == budget.calls == 0

    def transport(url, headers, payload, timeout):
        body = json.loads(payload)
        assert body["input"] == prompt
        assert body["max_output_tokens"] == 23
        assert body["text"]["format"]["schema"]["required"] == ["observation"]
        assert advice.estimated_nano == quote_nano(MODEL, estimate_input_tokens(payload.decode()), 23)
        response = {"status": "completed", "output": [{"type": "message", "content": [
            {"type": "output_text", "text": '{"observation":"ok"}'}]}],
            "usage": {"input_tokens": 2, "output_tokens": 2}}
        return 200, json.dumps(response).encode()

    monkeypatch.setattr(openai_provider, "_api_key", lambda _: "fixture-token")
    monkeypatch.setattr(openai_provider, "_post", transport)
    budget.reserve(prompt, lane="investigation")
    result = gateway.generate(
        prompt, capability="correctness_review", temperature=0.0, max_tokens=23,
        response_schema=ProofResponse, budget=budget, budget_lane="investigation",
    )
    assert result.telemetry.prepared_request_sha256 == advice.request_id
    assert ledger.records[0].reserved_nano == advice.estimated_nano
    assert budget.calls == budget.provider_attempts == ledger.requests == 1


def test_gateway_cancellation_after_spend_reservation_releases_unsent_request(monkeypatch):
    gateway = AIGateway()
    budget = ReviewBudget()
    budget.reserve("proof", lane="investigation")
    ledger = SpendLedger(100_000_000, {LANE: 100_000_000}, allow_estimates=True)
    reserve = ledger.reserve

    def reserve_then_cancel(**kwargs):
        reservation = reserve(**kwargs)
        budget.cancel()
        return reservation

    monkeypatch.setattr(gateway, "_get_provider", lambda _: (openai_provider, MODEL))
    monkeypatch.setattr(openai_provider, "active_ledger", lambda: ledger)
    monkeypatch.setattr(openai_provider, "_api_key", lambda _: "fixture-token")
    monkeypatch.setattr(openai_provider, "_post", lambda *args: pytest.fail("cancelled request must not transmit"))
    monkeypatch.setattr(ledger, "reserve", reserve_then_cancel)
    monkeypatch.setenv("OPENAI_SPEND_LANE", LANE)
    with pytest.raises(BudgetExceeded, match="review cancelled"):
        gateway.generate("proof", max_tokens=10, budget=budget, budget_lane="investigation")
    assert [row.status for row in ledger.records] == ["released_unsent"]
    assert ledger.requests == ledger.committed() == 0
    assert budget.calls == 1


def test_forged_billing_identity_is_rejected_by_both_routes(monkeypatch):
    from dataclasses import replace

    call = openai_provider.prepare("proof", max_tokens=23, model=MODEL, lane=LANE)
    forged = replace(call, max_output_tokens=1)
    monkeypatch.setattr(openai_provider, "active_ledger", lambda: pytest.fail("forged request must not reach ledger"))
    with pytest.raises(BudgetExceeded, match="billing identity"):
        openai_provider.assess_prepared(forged)
    with pytest.raises(BudgetExceeded, match="billing identity"):
        openai_provider.invoke_prepared(forged)


def test_archived_cost_shapes_distinguish_local_and_broker_proof_headroom():
    # Falcon's two settled discovery rows, and a proof packet prepared in the
    # offline control. This prices packet shapes without replaying source or
    # asserting that the native proof would have had the same payload.
    cap = 100_000_000
    ledger = SpendLedger(cap, {LANE: cap}, allow_estimates=True)
    proof_prompt = "x" * 25_745
    proof_tokens = estimate_input_tokens(proof_prompt)
    proof_args = QUOTE_ARGS | {"prompt": proof_prompt, "max_output_tokens": 1400}
    broker_proof = quote_nano(MODEL, proof_tokens, 1400, write_12h_tokens=proof_tokens)
    assert broker_proof == 56_910_000
    rows = [
        (27_790, 29_528_000, 7_068, 7_065, 678, 24_448_500),
        (27_728, 29_486_000, 7_188, 7_185, 735, 25_318_500),
    ]
    for size, estimate, inputs, writes, outputs, actual in rows:
        row = ledger.reserve(**(QUOTE_ARGS | {"prompt": "x" * size, "max_output_tokens": 1100}))
        assert row.reserved_nano == estimate
        ledger.reconcile(row, {
            "input_tokens": inputs, "output_tokens": outputs,
            "input_tokens_details": {"cached_tokens": 0, "ttl_30m_tokens": writes},
        }, outcome="completed")
        assert row.actual_nano == actual
        local = ledger.assess(**proof_args)
        assert local.admissible is True and local.estimated_nano == 31_164_000
        assert (broker_proof <= local.headroom_nano) == (inputs == 7_068)

    assert ledger.spent_nano == 49_767_000
    third_discovery_tokens = 9_247
    assert quote_nano(MODEL, third_discovery_tokens, 1100) == 29_494_000
    third_broker = quote_nano(MODEL, third_discovery_tokens, 1100, write_12h_tokens=third_discovery_tokens)
    assert third_broker == 57_235_000 > cap - ledger.spent_nano
