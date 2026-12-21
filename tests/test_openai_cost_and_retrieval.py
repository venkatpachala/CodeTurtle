"""Offline OpenAI request shapes, spend reservation, and retrieval profile."""
import json

import pytest

from config import settings
from core.gateway.pricing import estimate_input_tokens, nano_to_usd, quote_nano
from core.gateway.providers.openai_provider import ProviderFailure, prepare, invoke_prepared
from core.gateway.spend import SpendLedger, install_ledger
from core.intelligence.contract_question import ContractAnswer
from core.repository_knowledge.retrieval_profile import retrieval_mode
from core.repository_knowledge.snapshot_graph import RetrievalBudget
from core.review.budget import BudgetExceeded
from core.review.context_budget import context_character_limit


SECRET = "sk-test-secret-do-not-log"


@pytest.fixture(autouse=True)
def _ledger():
    install_ledger(SpendLedger(allow_estimates=True, limit_nano=370_000_000, lanes={
        "qualification": 20_000_000,
        "sol_baseline": 250_000_000,
        "sol_graph": 100_000_000,
    }))
    yield
    install_ledger(None)


def _completed(text="ok", *, input_tokens=4, output_tokens=2, cached=0, reasoning=1):
    body = {"status": "completed", "output": [{"type": "message", "content": [
        {"type": "output_text", "text": text}]}],
        "usage": {"input_tokens": input_tokens, "output_tokens": output_tokens, "total_tokens": input_tokens + output_tokens,
                  "input_tokens_details": {"cached_tokens": cached},
                  "output_tokens_details": {"reasoning_tokens": reasoning}}}
    return 200, json.dumps(body).encode()


def test_standard_rates_match_published_short_prices():
    assert quote_nano("gpt-6.2-sol", 272_000, 0) == 272_000 * 2_000
    assert quote_nano("gpt-6.2-sol", 0, 1_000_000) == 10_000_000_000
    assert quote_nano("gpt-6.2-sol", 1_000, 0, cached_tokens=1_000) == 100_000
    assert quote_nano("gpt-6-luna", 272_000, 1_000) == 272_000 * 100 + 1_000 * 500
    assert quote_nano("gpt-6-luna", 1_000_000, 1_000_000) == 1_000_000 * 200 + 1_000_000 * 750
    assert quote_nano("gpt-6.1-terra", 272_000, 0) == 272_000 * 1_000
    assert quote_nano("gpt-6.1-terra", 1_000_000, 0) == 1_000_000 * 2_000
    assert quote_nano("gpt-6.3-astra", 272_001, 0) == 272_001 * 16_000
    assert nano_to_usd(370_000_000) == "0.370000000"


def test_estimate_is_not_an_exact_tokenizer():
    assert estimate_input_tokens("abcd") == 2
    count = estimate_input_tokens("α")
    assert count >= 1


def test_prepared_body_omits_ollama_and_sampling_controls():
    call = prepare("size(None)", temperature=0, max_tokens=1100, model="gpt-6.2-sol",
                   response_schema=ContractAnswer, effort="low", lane="sol_baseline")
    body = json.loads(call.request.payload)
    assert body["model"] == "gpt-6.2-sol"
    assert body["max_output_tokens"] == 1100
    assert body["reasoning"] == {"effort": "low"}
    assert body["store"] is False
    assert body["truncation"] == "disabled"
    assert "temperature" not in body and "top_p" not in body
    assert "options" not in body and "num_ctx" not in body
    assert SECRET not in call.request.payload
    schema = body["text"]["format"]
    assert schema["type"] == "json_schema" and schema["strict"] is True
    assert schema["schema"]["additionalProperties"] is False
    assert "selected" in schema["schema"]["properties"]
    assert "reason" in schema["schema"]["properties"]
    assert set(schema["schema"]["required"]) == set(schema["schema"]["properties"])


def test_reference_model_and_rejected_effort_are_not_sent():
    with pytest.raises(BudgetExceeded, match="not authorized"):
        prepare("x", model="gpt-6.3-astra", max_tokens=10, effort="low")
    with pytest.raises(BudgetExceeded, match="effort"):
        prepare("x", model="gpt-6-luna", max_tokens=10, effort="none")


def test_completed_response_reconciles_cached_and_reasoning_usage():
    seen = {}

    def transport(url, headers, payload, timeout):
        seen["url"] = url
        seen["payload"] = payload
        seen["auth"] = headers.get("Authorization")
        return _completed('{"selected":"unknown","reason":"because"}', input_tokens=2, output_tokens=2, cached=1, reasoning=1)

    call = prepare("abcd", max_tokens=20, model="gpt-6-luna", effort="low", lane="qualification")
    response = invoke_prepared(call, transport=transport, api_key=SECRET, lane="qualification")
    assert response.content.startswith("{")
    assert response.usage["prompt_tokens"] == 2
    assert response.usage["completion_tokens"] == 2
    assert response.usage["cached_prompt_tokens"] == 1
    assert response.usage["reasoning_tokens"] == 1
    assert response.metadata["token_count"]["status"] == "estimated"
    assert SECRET not in seen["payload"].decode()
    assert seen["auth"] == f"Bearer {SECRET}"
    from core.gateway.spend import active_ledger
    ledger = active_ledger()
    assert ledger.outstanding_nano == 0
    assert ledger.spent_nano == quote_nano("gpt-6-luna", 2, 2, cached_tokens=1)
    assert ledger.halted is False
    assert ledger.missing_usage == 0


def test_missing_usage_keeps_the_reservation_and_budget_stops_the_next_request():
    def transport(url, headers, payload, timeout):
        return 200, json.dumps({"status": "completed", "output": [{"type": "message", "content": [
            {"type": "output_text", "text": "ok"}]}]}).encode()

    install_ledger(SpendLedger(allow_estimates=True, limit_nano=10_000, lanes={"qualification": 10_000, "sol_baseline": 10_000, "sol_graph": 10_000}))
    call = prepare("abcd", max_tokens=10, model="gpt-6-luna", effort="low", lane="qualification")
    response=invoke_prepared(call, transport=transport, api_key=SECRET, lane="qualification")
    assert response.metadata["spend"]["actual_nano"] is None
    assert response.metadata["spend"]["charged_nano"]==response.metadata["spend"]["reserved_nano"]
    from core.gateway.spend import active_ledger
    assert active_ledger().missing_usage == 1
    with pytest.raises(BudgetExceeded, match="stopped"):
        invoke_prepared(call, transport=transport, api_key=SECRET, lane="qualification")


def test_incomplete_refusal_and_http_failure_are_distinct(monkeypatch):
    from core.gateway.spend import active_ledger

    def incomplete(url, headers, payload, timeout):
        return 200, json.dumps({"status": "incomplete", "incomplete_details": {"reason": "max_output_tokens"},
                                "usage": {"input_tokens": 2, "output_tokens": 2, "output_tokens_details": {"reasoning_tokens": 2}}}).encode()

    call = prepare("abcd", max_tokens=10, model="gpt-6-luna", effort="low", lane="qualification")
    with pytest.raises(ProviderFailure, match="incomplete"):
        invoke_prepared(call, transport=incomplete, api_key=SECRET, lane="qualification")
    assert active_ledger().incomplete == 1

    def refusal(url, headers, payload, timeout):
        return 200, json.dumps({"status": "completed", "output": [{"type": "message", "content": [
            {"type": "refusal", "refusal": "no"}]}],
            "usage": {"input_tokens": 2, "output_tokens": 1}}).encode()

    with pytest.raises(ProviderFailure, match="^refusal$"):
        invoke_prepared(call, transport=refusal, api_key=SECRET, lane="qualification")
    assert active_ledger().refusals == 1

    def denied(url, headers, payload, timeout):
        return 401, json.dumps({"error": {"type": "invalid_api_key", "message": SECRET}}).encode()

    with pytest.raises(ProviderFailure, match="invalid_api_key") as caught:
        invoke_prepared(call, transport=denied, api_key=SECRET, lane="qualification")
    assert SECRET not in str(caught.value)
    assert active_ledger().failures == 1


def test_gateway_forwards_one_openai_attempt(monkeypatch):
    monkeypatch.setattr(settings, "llm_backend", "openai")
    monkeypatch.setattr(settings, "openai_model", "gpt-6-luna")
    monkeypatch.setattr(settings, "openai_spend_lane", "qualification")
    monkeypatch.setenv("OPENAI_API_KEY", SECRET)
    calls = []

    def boom(url, headers, payload, timeout):
        calls.append(json.loads(payload.decode()))
        raise TimeoutError()

    monkeypatch.setattr("core.gateway.providers.openai_provider._post", boom)
    from core.gateway.gateway import AIGateway
    with pytest.raises(RuntimeError):
        AIGateway().generate(prompt="abcd", capability="correctness_review", temperature=0,
                             max_tokens=10, retries=3, agent_name="test", response_schema=ContractAnswer)
    assert len(calls) == 1
    assert calls[0]["model"] == "gpt-6-luna"
    assert "temperature" not in calls[0]


def test_retrieval_profile_and_query_slot_effect():
    assert retrieval_mode(type("S", (), {"retrieval_profile": "auto", "graphify_enabled": False, "graphify_snapshot_artifact_dir": ""})()) == "lexical"
    assert retrieval_mode(type("S", (), {"retrieval_profile": "lexical", "graphify_enabled": True, "graphify_snapshot_artifact_dir": "/tmp/graph"})()) == "lexical"
    assert retrieval_mode(type("S", (), {"retrieval_profile": "graph_assisted", "graphify_enabled": False, "graphify_snapshot_artifact_dir": ""})()) == "graph_assisted"
    budget = RetrievalBudget()
    assert budget.max_queries == 4 and budget.max_spans == 20 and budget.max_chars == 16000
    # A combined graph+lexical lookup reserves two of the four query slots.
    assert budget.reserve() and budget.reserve()
    assert budget.reserve() and budget.reserve()
    assert budget.reserve() is False
    assert context_character_limit() == 22000
