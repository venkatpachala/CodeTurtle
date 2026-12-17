"""Opt-in diagnostics observe existing gates and never decide review outcomes."""
import json

import pytest

from core.review.diagnostics import ReviewDiagnostics, capture, diagnostic_call, emit, rejection
from tests.test_source_finding_verifier import verification_case, candidate, response_for
from tests.test_gateway_http import ollama_server
from tests.test_input_snapshot import repository


def test_capture_is_bounded_detached_and_resets():
    trace = ReviewDiagnostics("run", "case", max_events=2)
    payload = {"items": ["original"]}
    with capture(trace):
        emit("example", **payload)
        payload["items"].append("changed")
        emit("second")
        emit("overflow")
    emit("outside")
    report = trace.to_dict()
    assert report["events"][0]["items"] == ["original"]
    assert len(report["events"]) == 2
    assert report["dropped_events"] == 1 and report["status"] == "partial"
    report["events"].clear()
    assert len(trace.to_dict()["events"]) == 2


@pytest.mark.parametrize("broken", [False, True])
def test_call_preserves_return_exception_and_records_before_rejection(broken):
    trace = ReviewDiagnostics("run", "case", capture_responses=True)
    if broken:
        def fail(*args, **kwargs):
            raise RuntimeError("diagnostic failure")
        trace.record = fail
    raw = '{"verdict":"refuted","counter_citations":[]}'
    prompt = 'instruction\nPACKAGE\n{"required_checked_trigger":"None","head_observations":[]}'
    with capture(trace):
        assert diagnostic_call(lambda: raw, prompt, "final_verification", output_cap=1400) is raw
        rejection("final_verification", ValueError("refutation requires counterevidence"))
        with pytest.raises(LookupError, match="original failure"):
            diagnostic_call(lambda: (_ for _ in ()).throw(LookupError("original failure")), prompt, "failure")
    if not broken:
        events = trace.to_dict()["events"]
        assert [e["event"] for e in events[:3]] == ["model.request", "model.response", "validation.rejected"]
        assert events[1]["response"] == raw
        assert events[1]["semantic_consistency"] == "unknown"
        assert events[2]["category"] == "relational"


def test_default_content_is_hash_only_and_byte_limit_is_explicit():
    trace = ReviewDiagnostics("run", max_bytes=2048)
    raw = 'sensitive arbitrary model text'
    with capture(trace):
        diagnostic_call(lambda: raw, 'instruction\nPACKAGE\n{}', "discovery")
        emit("oversized", value="x" * 5000)
    report = trace.to_dict()
    assert raw not in json.dumps(report)
    assert report["dropped_events"] >= 1
    assert report["status"] == "partial"


def test_nested_capture_does_not_mix_reused_ids():
    one, two = ReviewDiagnostics("run", "C01"), ReviewDiagnostics("run", "C02")
    with capture(one):
        emit("before", hypothesis_id="H-001")
        with capture(two):
            emit("inner", hypothesis_id="H-001")
        emit("after", hypothesis_id="H-001")
    assert [e["case_id"] for e in one.to_dict()["events"]] == ["C01", "C01"]
    assert [e["case_id"] for e in two.to_dict()["events"]] == ["C02"]


def test_mutating_observer_receives_no_live_references():
    trace = ReviewDiagnostics("run")
    value = {"items": ["original"]}
    def mutate(event, **fields):
        fields["items"].clear()
    trace.record = mutate
    with capture(trace):
        emit("example", **value)
    assert value == {"items": ["original"]}


@pytest.mark.parametrize("actual,trigger,method", [("TypeError", "items is None", "source_rule"),
                                                 ("raises", "None", "model")])
def test_rule_eligibility_is_observed_without_rewriting_or_extra_calls(verification_case, actual, trigger, method):
    from core.review.budget import ReviewBudget
    from core.verification.source_verifier import SourceFindingVerifier
    provider, snapshot = verification_case()
    outcomes = []
    for trace in (None, ReviewDiagnostics("run")):
        calls = []
        c = candidate()
        c.actual, c.violating_condition = actual, trigger
        before = c.to_dict()
        def complete(prompt):
            calls.append(prompt)
            return json.dumps(response_for(prompt))
        verifier = SourceFindingVerifier(provider, snapshot, complete, ReviewBudget(), source_rules=True)
        with capture(trace):
            result = verifier.verify(c, None, [])
        assert c.to_dict() == before
        assert verifier.records[0].verification_method == method
        outcomes.append((result, calls, [r.model_dump() for r in verifier.records], verifier.budget.calls))
    assert outcomes[0] == outcomes[1]
    events = trace.to_dict()["events"]
    assert any(e["event"] == "source_rule.completed" and e["status"] == ("decision" if method == "source_rule" else "abstained") for e in events)
    if method == "model":
        assert any(e["event"] == "source_rule.abstained" and e["reason"] == "claim_shape_unsupported" for e in events)
    else:
        assert not any(e["event"] == "model.request" for e in events)


def test_provider_failures_usage_and_attempts_remain_separate(ollama_server):
    from core.gateway.gateway import AIGateway
    requests, state = ollama_server
    state["failures"] = 1
    trace = ReviewDiagnostics("run")
    with capture(trace):
        response = AIGateway().generate("fixture", retries=2)
    events = trace.to_dict()["events"]
    assert len(requests) == len([e for e in events if e["event"] == "provider.attempt"]) == 2
    failed = next(e for e in events if e["event"] == "provider.failed")
    assert failed["usage"] == "unknown" and failed["http_attempts"] == "unknown"
    assert response.telemetry.retries == 1 and response.telemetry.success
    usage = next(e for e in events if e["event"] == "ollama.usage")
    assert usage["cached_prompt_tokens"] is None


def test_invalid_model_state_cannot_add_raw_content_to_hash_only_trace():
    trace = ReviewDiagnostics("run")
    with capture(trace):
        diagnostic_call(lambda: '{"verdict":"arbitrary-sensitive-value"}', "prompt", "verification")
    assert "arbitrary-sensitive-value" not in json.dumps(trace.to_dict())


def test_pre_request_denial_is_not_attributed_to_previous_request():
    from core.review.budget import BudgetExceeded
    trace = ReviewDiagnostics("run")
    with capture(trace):
        diagnostic_call(lambda: "{}", "prompt", "discovery", bundle_id="B1", hypothesis_id="H-old")
        rejection("assessment", BudgetExceeded("semantic prompt admission budget exhausted"), bundle_id="B2")
    denied = trace.to_dict()["events"][-1]
    assert denied["request_id"] is None and denied["bundle_id"] == "B2"
    assert "hypothesis_id" not in denied
    from core.review.diagnostics import clear_request
    with capture(trace):
        diagnostic_call(lambda: "{}", "prompt", "discovery", hypothesis_id="H-old")
        clear_request()
        rejection("proof", ValueError("both source sides required"), hypothesis_id="H-new")
    denied = trace.to_dict()["events"][-1]
    assert "request_id" not in denied and denied["hypothesis_id"] == "H-new"


def test_package_retains_caller_scope_and_lexical_revision_metadata():
    trace = ReviewDiagnostics("run")
    package = {"contract_context":[{"snapshot_id":"snapshot", "revision_sha":"head", "matches":[
        {"path":"client.py", "line":4, "content_sha256":"blob", "text":"caller"}]}]}
    with capture(trace):
        diagnostic_call(lambda: "{}", "instruction\nPACKAGE\n"+json.dumps(package), "verification:final", hypothesis_id="IR-1")
    request = trace.to_dict()["events"][0]
    assert request["hypothesis_id"] == "IR-1"
    assert request["source_inventory"][0] | {} == {
        "snapshot_id":"snapshot", "revision_sha":"head", "path":"client.py", "line":4,
        "content_sha256":"blob", "text_sha256":__import__("hashlib").sha256(b"caller").hexdigest(), "text_characters":6}
