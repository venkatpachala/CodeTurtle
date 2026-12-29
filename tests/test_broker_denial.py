"""Only a trusted, attempt-bound host acknowledgement releases a local reservation."""
import hashlib
import json

import pytest

from core.gateway.broker_denial import BrokerDeniedBeforeDispatch, TrustedBrokerTransport
from core.gateway.gateway import AIGateway
from core.gateway.providers import openai_provider as provider
from core.gateway.spend import SpendLedger
from core.review.budget import BudgetExceeded, ReviewBudget
from core.review.diagnostics import ReviewDiagnostics, capture


@pytest.fixture
def ledger(monkeypatch):
    ledger = SpendLedger(100_000_000, {"fixture": 100_000_000}, allow_estimates=True)
    monkeypatch.setattr(provider, "active_ledger", lambda: ledger)
    monkeypatch.setattr(provider, "_api_key", lambda _: "fixture")
    monkeypatch.setenv("OPENAI_SPEND_LANE", "fixture")
    return ledger


def denial(payload, attempt_id):
    return dict(run_id="run", case_id="case", attempt_id=attempt_id,
                request_sha256=hashlib.sha256(payload).hexdigest(),
                transmission_state="confirmed_not_sent", usage_expected=False,
                retry_allowed=False, phase="pre_dispatch", status="denied",
                reason="graph_treatment_unavailable", ledger_state="no_reservation")


def invoke(sender):
    return provider.invoke_prepared(provider.prepare("test", max_tokens=10), transport=sender)


@pytest.mark.parametrize("reason", ["graph_treatment_unavailable", "financial_admission_denied"])
def test_pre_dispatch_denial_releases_once_and_reaches_gateway(ledger, monkeypatch, reason):
    attempts = []

    def exchange(payload, timeout, attempt_id):
        attempts.append(attempt_id)
        return json.dumps(denial(payload, attempt_id) | {"reason": reason}).encode()

    gateway = AIGateway()
    monkeypatch.setattr(gateway, "_get_provider", lambda _: (provider, "gpt-6.2-sol"))
    monkeypatch.setattr(provider, "_post", TrustedBrokerTransport(exchange, "run", "case"))
    budget = ReviewBudget()
    budget.reserve("test")
    diagnostics = ReviewDiagnostics("run", "case")
    with capture(diagnostics), pytest.raises(BrokerDeniedBeforeDispatch) as exc:
        gateway.generate("test", max_tokens=10, budget=budget)
    assert exc.value.kind == reason
    assert len(attempts) == budget.provider_attempts == budget.gateway_failures == 1
    assert budget.provider_failures == 0
    row, = ledger.records
    assert row.status == "released_unsent" and row.usage_status == "not_sent"
    assert row.actual_nano == ledger.requests == ledger.missing_usage == ledger.committed() == 0
    assert ledger.committed("fixture") == 0 and not ledger.halted
    assert row.finished_at is not None
    with pytest.raises(BudgetExceeded):
        ledger.release_unsent(row)
    with pytest.raises(BudgetExceeded):
        ledger.reconcile(row, None, outcome="failed")
    events = diagnostics.to_dict()["events"]
    released, = [ev for ev in events if ev["event"] == "spend.released_unsent"]
    assert released["reservation_id"] == row.id and released["charged_nano"] == 0
    denied, = [ev for ev in events if ev["event"] == "broker.denied"]
    assert denied["http_attempts"] == 0 and denied["reason"] == reason


def assert_uncertain(ledger):
    row, = ledger.records
    assert row.usage_status == "missing" and row.status == "failed"
    assert ledger.halted and ledger.missing_usage == ledger.requests == 1
    assert ledger.committed() == row.reserved_nano > 0


@pytest.mark.parametrize("invalid", [
    {"run_id": "old"}, {"case_id": "different"}, {"request_sha256": "0"*64},
    {"attempt_id": "replay"}, {"phase": "post_dispatch"}, {"ledger_state": "in_flight"},
    {"transmission_state": "unknown"}, {"usage_expected": True}, {"retry_allowed": True},
    {"usage_expected": 0}, {"retry_allowed": 0}, {"reason": "unknown"},
    {"status": "failed"}, {"usage": {}}, {"body": "provider response"},
])
def test_invalid_or_contradictory_ack_keeps_reservation(ledger, invalid):
    def exchange(payload, timeout, attempt_id):
        return json.dumps(denial(payload, attempt_id) | invalid).encode()

    with pytest.raises(provider.ProviderFailure, match="transport"):
        invoke(TrustedBrokerTransport(exchange, "run", "case"))
    assert_uncertain(ledger)


@pytest.mark.parametrize("mode", ["duplicate", "clipped", "timeout", "disconnected", "legacy", "raised"])
def test_ambiguous_transport_keeps_reservation(ledger, mode):
    def exchange(payload, timeout, attempt_id):
        encoded = json.dumps(denial(payload, attempt_id)).encode()
        if mode == "duplicate":
            return b'{"usage_expected":true,' + encoded[1:]
        if mode == "clipped":
            return encoded[:-1]
        if mode == "timeout":
            raise TimeoutError
        if mode == "disconnected":
            raise EOFError
        if mode == "raised":
            raise BrokerDeniedBeforeDispatch("graph_treatment_unavailable")
        return b'{"blocked":"graph_gate"}'

    with pytest.raises(provider.ProviderFailure, match="transport"):
        invoke(TrustedBrokerTransport(exchange, "run", "case"))
    assert_uncertain(ledger)


def test_replay_for_same_exact_body_is_not_a_second_release(ledger):
    first = []

    def exchange(payload, timeout, attempt_id):
        first.append(json.dumps(denial(payload, attempt_id)).encode())
        return first[0]

    sender = TrustedBrokerTransport(exchange, "run", "case")
    with pytest.raises(BrokerDeniedBeforeDispatch):
        invoke(sender)
    with pytest.raises(provider.ProviderFailure, match="transport"):
        invoke(sender)
    assert first[0] != first[1]
    assert [r.usage_status for r in ledger.records] == ["not_sent", "missing"]
    assert ledger.halted and ledger.committed() == ledger.records[1].reserved_nano


@pytest.mark.parametrize("mode", ["provider_json", "raised", "ordinary_http_error"])
def test_ordinary_transport_cannot_attest_non_dispatch(ledger, mode):
    def sender(url, headers, payload, timeout):
        if mode == "raised":
            raise BrokerDeniedBeforeDispatch("graph_treatment_unavailable")
        return (200 if mode == "provider_json" else 403), json.dumps(denial(payload, "fake")).encode()

    with pytest.raises(provider.ProviderFailure):
        invoke(sender)
    assert_uncertain(ledger)


def test_brokered_provider_response_is_still_reconciled(ledger):
    def exchange(payload, timeout, attempt_id):
        body = dict(status="completed", output=[], usage={"input_tokens": 3, "output_tokens": 1})
        return json.dumps({"status": 200, "body": json.dumps(body)}).encode()

    invoke(TrustedBrokerTransport(exchange, "run", "case"))
    assert ledger.records[0].usage_status == "reconciled"
    assert ledger.requests == 1 and ledger.spent_nano > 0 and not ledger.halted


@pytest.mark.parametrize('reject_after', [0, 1])
def test_denial_before_discovery_or_proof_never_repaired(tmp_path, reject_after):
    from core.agent.bundle_agent import BundleAgent
    from tests.test_semantic_review import pinned_tools, assessment
    bundle, tools = pinned_tools(tmp_path)
    calls = []
    def respond(prompt):
        calls.append(prompt)
        if len(calls) > reject_after:
            raise BrokerDeniedBeforeDispatch('financial_admission_denied')
        return json.dumps({'assessments': [assessment(regression=True)]})
    result = BundleAgent(llm=respond, discovery_protocol='semantic').run_result(bundle, tools)
    assert result.status == 'FINANCIAL_ADMISSION_DENIED'
    assert len(calls) == reject_after + 1
    assert not result.candidates and not result.semantic_rejections
    if reject_after:
        proof, = result.proof_runs
        assert proof['status'] == 'broker_denied'
        assert proof['assessment']['disposition'] == 'unresolved'
        assert not proof['attempts']
