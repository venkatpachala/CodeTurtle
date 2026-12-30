"""OpenAI Responses API provider.

Sampling parameters are omitted. GPT-6 reasoning models can reject
temperature and top_p. Reasoning effort is sent explicitly because the
default is medium. store is false. No tools are attached.

Token admission for this provider is estimated. The spend ledger reserves
the estimate plus the full max_output_tokens price before transmission.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
import hashlib
import json
import os
import socket
import urllib.error
import urllib.request

from pydantic import BaseModel

from core.gateway.broker_denial import BrokerDeniedBeforeDispatch, TrustedBrokerTransport
from core.gateway.pricing import (
    ALLOWED_EFFORT,
    CONTEXT_WINDOW,
    MAX_INPUT_TOKENS,
    MAX_OUTPUT_TOKENS,
    MODEL_ROLE,
    REFERENCE_MODELS,
    estimate_input_tokens,
)
from core.gateway.request import PreparedRequest, TokenCount, admit_tokens
from core.gateway.spend import active_ledger
from core.review.budget import AdmissionAdvice, BudgetExceeded


ENDPOINT = "https://api.openai.com/v1/responses"
_SCHEMA_KEYS = frozenset({
    "type", "properties", "required", "additionalProperties", "items", "enum",
    "anyOf", "oneOf", "allOf", "$ref", "$defs", "description", "const",
    "minimum", "maximum", "minLength", "maxLength", "minItems", "maxItems",
    "pattern", "prefixItems",
})


class OpenAIResponse:
    def __init__(self, content, model: str, usage: dict, metadata: dict | None = None):
        self.content = content
        self.model = model
        self.usage = usage
        self.metadata = metadata or {}


class ProviderFailure(RuntimeError):
    def __init__(self, kind: str, detail: str = ""):
        self.kind = kind
        super().__init__(kind if not detail else f"{kind}: {detail}")


@dataclass(frozen=True)
class PreparedCall:
    request: PreparedRequest
    prompt: str
    model: str
    max_output_tokens: int
    lane: str


def _strict_schema(node):
    if isinstance(node, list):
        return [_strict_schema(item) for item in node]
    if not isinstance(node, dict):
        return node
    cleaned = {}
    for key, value in node.items():
        if key in {"title", "default", "examples", "example"}:
            continue
        if key.startswith("$") and key not in {"$ref", "$defs"}:
            continue
        if key not in _SCHEMA_KEYS and not key.startswith("$"):
            continue
        if key in {"properties", "$defs"} and isinstance(value, dict):
            cleaned[key] = {name: _strict_schema(child) for name, child in value.items()}
        else:
            cleaned[key] = _strict_schema(value)
    if cleaned.get("type") == "object" or "properties" in cleaned:
        properties = cleaned.get("properties") or {}
        cleaned["type"] = "object"
        cleaned["properties"] = properties
        cleaned["required"] = [name for name in properties if isinstance(name, str)]
        cleaned["additionalProperties"] = False
    return cleaned


def _schema_name(schema: type[BaseModel]) -> str:
    name = "".join(ch if ch.isalnum() or ch in "_-" else "_" for ch in schema.__name__)
    return (name or "response")[:64]


def build_body(prompt: str, *, model: str, max_output_tokens: int, response_schema=None, effort: str) -> dict:
    if model not in MODEL_ROLE:
        raise BudgetExceeded(f"model is not in the verified OpenAI set: {model}")
    if model in REFERENCE_MODELS and os.environ.get("OPENAI_ALLOW_REFERENCE_MODEL") != "1":
        raise BudgetExceeded("gpt-6.3-astra is not authorized for this experiment")
    if effort not in ALLOWED_EFFORT:
        raise BudgetExceeded("reasoning effort is not supported for this request")
    if type(max_output_tokens) is not int or not 1 <= max_output_tokens <= MAX_OUTPUT_TOKENS:
        raise BudgetExceeded("max_output_tokens is outside the published model limit")
    estimated = estimate_input_tokens(prompt)
    if estimated > MAX_INPUT_TOKENS or estimated + max_output_tokens > CONTEXT_WINDOW:
        raise BudgetExceeded("estimated input plus output reservation exceeds the published context window")
    body = {
        "model": model,
        "input": prompt,
        "max_output_tokens": max_output_tokens,
        "reasoning": {"effort": effort},
        "store": False,
        "truncation": "disabled",
    }
    if response_schema is not None:
        body["text"] = {"format": {
            "type": "json_schema",
            "name": _schema_name(response_schema),
            "strict": True,
            "schema": _strict_schema(response_schema.model_json_schema()),
        }}
    return body


def prepare(prompt, temperature=0.2, max_tokens=1500, model="gpt-6.2-sol", response_schema=None, *, token_identity=None, effort=None, lane=None):
    del temperature, token_identity
    from config import settings
    selected = str(model or settings.openai_model)
    selected_effort = str(effort or settings.openai_reasoning_effort)
    selected_lane = str(lane or os.environ.get("OPENAI_SPEND_LANE") or settings.openai_spend_lane)
    body = build_body(
        prompt, model=selected, max_output_tokens=int(max_tokens),
        response_schema=response_schema, effort=selected_effort,
    )
    payload = json.dumps(body, sort_keys=True, separators=(",", ":"))
    request = PreparedRequest(payload, hashlib.sha256(ENDPOINT.encode()).hexdigest(), None)
    return PreparedCall(request, prompt, selected, int(max_tokens), selected_lane)


def _api_key(explicit: str | None) -> str:
    key = explicit if explicit is not None else os.environ.get("OPENAI_API_KEY", "")
    key = str(key).strip()
    if not key:
        raise ProviderFailure("missing_api_key")
    return key


class _DoNotRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # A redirect must not carry the bearer credential to another endpoint.
        return None


def _post(url, headers, payload, timeout):
    request = urllib.request.Request(url, data=payload, headers=headers, method="POST")
    try:
        with urllib.request.build_opener(_DoNotRedirect()).open(request, timeout=timeout) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()
    except (TimeoutError, socket.timeout, urllib.error.URLError) as exc:
        reason = getattr(exc, "reason", exc)
        if isinstance(reason, (TimeoutError, socket.timeout)):
            raise ProviderFailure("timeout") from None
        raise ProviderFailure("transport") from None


def _usage(data: dict) -> dict | None:
    raw = data.get("usage")
    if not isinstance(raw, dict):
        return None
    if "input_tokens_details" in raw and not isinstance(raw["input_tokens_details"], dict):
        return None
    details = raw.get("input_tokens_details", {})
    output_details = raw.get("output_tokens_details") if isinstance(raw.get("output_tokens_details"), dict) else {}
    if type(raw.get("input_tokens")) is not int or type(raw.get("output_tokens")) is not int or raw["input_tokens"]<0 or raw["output_tokens"]<0:
        return None
    # Responses reports write lifetimes in a nested object. Keep legacy flat
    # counters compatible, but never silently price unclassified writes as input.
    nested = details.get("cache_write_tokens_details")
    if "cache_write_tokens_details" in details and not isinstance(nested, dict):
        return None
    lifetimes = nested if nested is not None else details
    counts = {}
    for name in ("ttl_30m_tokens", "ttl_12h_tokens"):
        value = lifetimes.get(name)
        if name in lifetimes and (type(value) is not int or value < 0):
            return None
        if nested is not None and name in details and details[name] != value:
            return None
        counts[name] = value
    if "cache_write_tokens" in details and details["cache_write_tokens"] is None:
        return None
    written = details.get("cache_write_tokens")
    cached = details.get("cached_tokens")
    for value in (written, cached):
        if value is not None and (type(value) is not int or value < 0):
            return None
    if nested is not None and any(value is None for value in counts.values()):
        return None
    known_writes = sum(value or 0 for value in counts.values())
    if written is not None and written != known_writes:
        return None
    if (cached or 0) + known_writes > raw["input_tokens"]:
        return None
    return {
        "input_tokens": raw["input_tokens"],
        "output_tokens": raw["output_tokens"],
        "total_tokens": raw.get("total_tokens") if type(raw.get("total_tokens")) is int else None,
        "input_tokens_details": {
            "cached_tokens": details.get("cached_tokens") if type(details.get("cached_tokens")) is int and details["cached_tokens"]>=0 else None,
            "ttl_30m_tokens": counts["ttl_30m_tokens"],
            "ttl_12h_tokens": counts["ttl_12h_tokens"],
        },
        "output_tokens_details": {
            "reasoning_tokens": output_details.get("reasoning_tokens") if type(output_details.get("reasoning_tokens")) is int and output_details["reasoning_tokens"]>=0 else None,
        },
    }


def _output_text(data: dict) -> str:
    status = data.get("status")
    if status == "incomplete":
        reason = (data.get("incomplete_details") or {}).get("reason") or "incomplete"
        raise ProviderFailure("incomplete", str(reason))
    if status not in {None, "completed"}:
        raise ProviderFailure("incomplete" if status == "cancelled" else "provider_status", str(status or ""))
    texts, refusals = [], []
    for item in data.get("output") or []:
        if not isinstance(item, dict) or item.get("type") != "message":
            continue
        for part in item.get("content") or []:
            if not isinstance(part, dict):
                continue
            if part.get("type") == "refusal":
                refusals.append(str(part.get("refusal") or ""))
            elif part.get("type") == "output_text":
                texts.append(str(part.get("text") or ""))
    if refusals and not texts:
        raise ProviderFailure("refusal")
    if status != "completed":
        raise ProviderFailure("provider_status", str(status or "missing"))
    return "".join(texts)


def _spend_inputs(call: PreparedCall, count: TokenCount, lane: str | None = None) -> dict:
    return {
        "lane": lane or call.lane,
        "model": call.model,
        "prompt": call.request.payload,
        "max_output_tokens": call.max_output_tokens,
        "qualified_input_tokens": count.tokens if count.status == "exact" else None,
    }


def _validate_prepared(call: PreparedCall) -> dict:
    body = json.loads(call.request.payload)
    if json.dumps(body, sort_keys=True, separators=(",", ":")) != call.request.payload:
        raise BudgetExceeded("invoked request differs from admitted prepared request")
    if (body.get("model"), body.get("max_output_tokens"), body.get("input")) != (
        call.model, call.max_output_tokens, call.prompt,
    ):
        raise BudgetExceeded("prepared billing identity differs from transmitted request")
    if call.request.endpoint_sha256 != hashlib.sha256(ENDPOINT.encode()).hexdigest():
        raise BudgetExceeded("prepared endpoint identity mismatch")
    return body


def assess_prepared(call: PreparedCall) -> AdmissionAdvice:
    _validate_prepared(call)
    count = admit_tokens(call.request)
    advice = active_ledger().assess(**_spend_inputs(call, count))
    return replace(advice, request_id=call.request.id)


def invoke_prepared(call, *, admitted_count=None, lane=None, transport=None, api_key=None, timeout=None, before_send=None):
    count = admit_tokens(call.request, None if admitted_count is None else type("C", (), {"count": lambda self, request: admitted_count})())
    body = _validate_prepared(call)
    key = _api_key(api_key)
    ledger = active_ledger()
    reservation = ledger.reserve(**_spend_inputs(call, count, lane))
    sent = False
    raw_usage = None
    outcome = "failed"
    spend_meta={}
    try:
        from config import settings
        limit = float(timeout if timeout is not None else settings.openai_timeout_seconds)
        import math
        if not math.isfinite(limit) or limit<=0:raise BudgetExceeded("provider deadline expired")
        payload = call.request.payload.encode()
        headers = {
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        }
        sender = transport or _post
        if before_send is not None:
            limit = min(limit, before_send())
        sent = True
        if type(sender) is TrustedBrokerTransport:
            try:
                reply = sender.dispatch(payload, limit)
            except Exception:
                # Malformed frames, uncertain dispatch and channel failures
                # retain the reservation. Do not expose a raw broker message.
                raise ProviderFailure("transport") from None
            if type(reply) is BrokerDeniedBeforeDispatch:
                sent = False
                raise reply
            status, raw = reply
        else:
            try:
                status, raw = sender(ENDPOINT, headers, payload, limit)
            except BrokerDeniedBeforeDispatch:
                raise ProviderFailure("transport") from None
        try:
            data = json.loads(raw.decode())
        except (UnicodeError, json.JSONDecodeError):
            raise ProviderFailure("malformed_response") from None
        if not isinstance(data,dict):raise ProviderFailure("malformed_response")
        raw_usage = _usage(data)
        if status != 200:
            code = ""
            if isinstance(data, dict) and isinstance(data.get("error"), dict):
                code = str(data["error"].get("type") or data["error"].get("code") or "")
            raise ProviderFailure("http_error", code or str(status))
        text = _output_text(data)
        outcome = "completed"
        public_usage = {
            "prompt_tokens": None if raw_usage is None else raw_usage["input_tokens"],
            "completion_tokens": None if raw_usage is None else raw_usage["output_tokens"],
            "cached_prompt_tokens": None if raw_usage is None else raw_usage["input_tokens_details"]["cached_tokens"],
            "reasoning_tokens": None if raw_usage is None else raw_usage["output_tokens_details"]["reasoning_tokens"],
            "cache_write_30m_tokens": None if raw_usage is None else raw_usage["input_tokens_details"]["ttl_30m_tokens"],
            "cache_write_12h_tokens": None if raw_usage is None else raw_usage["input_tokens_details"]["ttl_12h_tokens"],
        }
        return OpenAIResponse(text, body["model"], public_usage, {
            "spend":spend_meta,
            "finish_reason": "stop",
            "response_format": "json_schema" if "text" in body else "text",
            "prepared_request_sha256": call.request.id,
            "token_count": {
                "status": "estimated",
                "tokens": reservation.estimated_input_tokens,
                "method": reservation.estimator,
                "request_id": call.request.id,
            },
            "sampling_parameters": "omitted_temperature_and_top_p",
            "reasoning_effort": body["reasoning"]["effort"],
            "context_tokens": None,
            "admission_token_count": {
                "status": count.status,
                "method": count.method,
            },
        })
    except ProviderFailure as exc:
        outcome = {"incomplete": "incomplete", "refusal": "refused"}.get(exc.kind, "failed")
        raise
    finally:
        if sent:
            ledger.reconcile(reservation, raw_usage, outcome=outcome)
        else:
            ledger.release_unsent(reservation)
        spend_meta.update(reserved_nano=reservation.reserved_nano,charged_nano=reservation.actual_nano,actual_nano=reservation.actual_nano if reservation.usage_status!="missing" else None,usage_status=reservation.usage_status,estimator=reservation.estimator)
        key = None


def structured_generate(prompt: str, schema: type[BaseModel], temperature: float = 0.2, max_tokens: int = 1500, model: str = "gpt-6.2-sol") -> OpenAIResponse:
    response = generate(prompt, temperature, max_tokens, model, response_schema=schema)
    response.content = schema.model_validate_json(response.content)
    return response


def generate(prompt: str, temperature: float = 0.2, max_tokens: int = 1500, model: str = "gpt-6.2-sol", response_schema=None, *, token_counter=None, token_identity=None):
    del token_counter
    return invoke_prepared(prepare(
        prompt, temperature, max_tokens, model, response_schema, token_identity=token_identity,
    ))
