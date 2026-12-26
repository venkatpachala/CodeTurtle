"""Opt-in, bounded, in-memory observations; never review evidence or policy input.

Use ``with capture(ReviewDiagnostics(run_id, case_id))`` around a review. Export
afterwards. Content capture is explicit: responses can contain sensitive source.
There is no I/O, model call, tokenization, or semantic judging in this module.
"""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from threading import RLock
import hashlib
import json

_active = ContextVar("review_diagnostics", default=None)
_request = ContextVar("review_diagnostic_request", default=None)
_identity = ContextVar("review_diagnostic_identity", default=None)


class _Limit(Exception):
    pass


def _encode_bounded(payload, limit):
    nodes = 0
    def check(value, depth=0):
        nonlocal nodes
        nodes += 1
        if depth > 30 or nodes > 20000:
            raise _Limit
        if isinstance(value, str) and len(value) > limit:
            raise _Limit
        if isinstance(value, (dict, list, tuple)):
            if len(value) > 20000:
                raise _Limit
            for key, item in value.items() if isinstance(value, dict) else enumerate(value):
                if isinstance(value, dict):
                    check(key, depth+1)
                check(item, depth+1)
    check(payload)
    parts, size = [], 0
    for part in json.JSONEncoder(ensure_ascii=True, allow_nan=False).iterencode(payload):
        size += len(part)  # ensure_ascii makes character and byte counts equal.
        if size > limit:
            raise _Limit
        parts.append(part)
    return "".join(parts)


def _hash(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class ReviewDiagnostics:
    def __init__(self, run_id: str, case_id: str | None = None, *, capture_responses=False,
                 max_events=2000, max_bytes=2_000_000):
        if not isinstance(run_id, str) or not 1 <= len(run_id) <= 128:
            raise ValueError("diagnostic run_id must contain 1–128 characters")
        if case_id is not None and (not isinstance(case_id, str) or len(case_id) > 128):
            raise ValueError("diagnostic case_id must contain at most 128 characters")
        if not 1 <= max_events <= 10000 or not 1024 <= max_bytes <= 16_000_000:
            raise ValueError("diagnostic bounds outside supported range")
        self.run_id, self.case_id = run_id, case_id
        self.capture_responses = capture_responses
        self.max_events, self.max_bytes = max_events, max_bytes
        self._events, self._bytes = [], 0
        self.dropped_events = self.collection_errors = self._requests = 0
        self._lock = RLock()
        self._local_call = ContextVar('ct_last_call', default={})

    @property
    def _last_call(self):
        return self._local_call.get()

    @_last_call.setter
    def _last_call(self, value):
        self._local_call.set(value)

    def record(self, event, **fields):
        with self._lock:
            self._append(event, **fields)

    def collection_failed(self):
        with self._lock:
            self.collection_errors += 1

    def _append(self, event, **fields):
        payload = {**fields, "event": event, "run_id": self.run_id, "case_id": self.case_id,
                   "sequence": len(self._events) + 1}
        if len(self._events) >= self.max_events:
            self.dropped_events += 1
            return
        try:
            encoded = _encode_bounded(payload, self.max_bytes-self._bytes)
        except _Limit:
            self.dropped_events += 1
            return
        size = len(encoded.encode("utf-8"))
        if len(self._events) >= self.max_events or self._bytes + size > self.max_bytes:
            self.dropped_events += 1
            return
        self._events.append(json.loads(encoded))  # Detached from callers and results.
        self._bytes += size

    def to_dict(self):
        with self._lock:
            return {"version": "00d-diagnostics-v1", "run_id": self.run_id, "case_id": self.case_id,
                    "status": "partial" if self.dropped_events or self.collection_errors else "recorded",
                    "capture_responses": self.capture_responses,
                    "dropped_events": self.dropped_events, "collection_errors": self.collection_errors,
                    "recorded_bytes": self._bytes, "max_bytes": self.max_bytes, "max_events": self.max_events,
                    "events": json.loads(json.dumps(self._events))}


@contextmanager
def capture(diagnostics: ReviewDiagnostics | None):
    token = _active.set(diagnostics)
    request_token = _request.set(None)
    identity_token = _identity.set(None)
    previous_call = diagnostics._last_call if diagnostics is not None else None
    if diagnostics is not None:
        diagnostics._last_call = {}
    try:
        yield diagnostics
    except Exception as error:
        emit("capture.failed", error_type=type(error).__name__)
        raise
    finally:
        if diagnostics is not None:
            diagnostics._last_call = previous_call
        _identity.reset(identity_token)
        _request.reset(request_token)
        _active.reset(token)


def emit(event, **fields):
    collector = _active.get()
    if collector is None:
        return
    with collector._lock:
        if len(collector._events) >= collector.max_events:
            collector.dropped_events += 1
            return
        try:
            scope = {} if "request_id" in fields and fields["request_id"] is None else (
                _request.get() or (collector._last_call if event.startswith("validation.") else {}))
            payload = json.loads(_encode_bounded(
                {**(_identity.get() or {}), **scope, **fields}, collector.max_bytes - collector._bytes))
            collector.record(event, **payload)
        except _Limit:
            collector.dropped_events += 1
        except Exception:
            collector.collection_failed()


def rejection(stage, error, **ids):
    if _active.get() is None:
        return
    try:
        message = str(error)
        category = ("relational" if any(s in message for s in ("counterevidence", "requires unresolved", "distinct", "same property"))
                    else "citation" if any(s in message.lower() for s in ("citation", "quote", "observation", "line range"))
                    else "budget" if "budget" in message.lower()
                    else "context" if "context" in message.lower() else "protocol")
        link = _active.get()._last_call if category != "budget" else {"request_id": None}
        emit("validation.rejected", **{**link, **ids, "stage": stage,
             "category": category, "error_type": type(error).__name__, "error_sha256": _hash(message),
             "semantic_consistency": "unknown"})
    except Exception:
        _active.get().collection_failed()


def clear_request():
    """A new attempt has no model request until diagnostic_call starts one."""
    if _active.get() is not None:
        _active.get()._last_call = {}


_SOURCE_KEYS = ("id", "observation_id", "span_id", "snapshot_id", "path", "revision_side", "side",
                "revision_sha", "file_sha256", "content_sha256", "excerpt_sha256", "line", "start_line", "end_line", "status", "scope",
                "truncated", "package_clipped", "clipped")


def identify(snapshot):
    if _active.get() is None:
        return
    try:
        _active.get()._last_call = {}
        _identity.set({"snapshot_id": snapshot.id, "base_sha": snapshot.base_sha, "head_sha": snapshot.head_sha}
                      if snapshot is not None else {"snapshot_id": None, "source_identity": "unknown"})
    except Exception:
        _active.get().collection_failed()


def _source_view(item):
    view = {k: item[k] for k in _SOURCE_KEYS if k in item}
    if isinstance(item.get("text"), str):
        view.update(text_sha256=_hash(item["text"]), text_characters=len(item["text"]))
    return view


def observe_context(event, records, **fields):
    if _active.get() is None:
        return
    try:
        emit(event, sources=[_source_view(item if isinstance(item, dict) else item.model_dump(mode="json"))
                             for item in records[:100]], omitted=max(0, len(records)-100),
             retrieval_completeness="unknown", **fields)
    except Exception:
        _active.get().collection_failed()


def _package_view(prompt):
    if len(prompt) > 200_000 or "\nPACKAGE\n" not in prompt:
        return {"package_status": "unknown"}
    package = json.loads(prompt.split("\nPACKAGE\n", 1)[1])
    if not isinstance(package, dict):
        return {"package_status": "unknown"}
    sources = [item for key in ("observations", "head_observations", "base_observations", "source_spans", "changed_source", "context_observations")
               for item in package.get(key, []) if isinstance(item, dict)]
    impacts = package.get("impact_context", package.get("contract_context", []))
    sources.extend(o for row in impacts for o in row.get("observations", []) if isinstance(o, dict))
    sources.extend(row["result"]["observation"] for row in package.get("source_results", [])
                   if isinstance(row.get("result", {}).get("observation"), dict))
    sources += [{**{k:item[k] for k in ("snapshot_id", "revision_sha", "revision_side", "side") if k in item}, **hit}
                for item in impacts if isinstance(item, dict) for hit in item.get("matches", []) if isinstance(hit, dict)]
    return {"package_status": "parsed_not_validated", "package_keys": sorted(package),
            "source_inventory": [_source_view(item) for item in sources[:100]],
            "source_inventory_omitted": max(0, len(sources)-100),
            "unit_ids": [u.get("unit_id") for u in package.get("units", [])[:12]],
            "requirement_ids": [r.get("id") for r in package.get("explicit_requirements", [])[:32]],
            "requirement_sha256": _hash(json.dumps(package["requirement"], sort_keys=True)) if "requirement" in package else None,
            "candidate_sha256": _hash(json.dumps(package["candidate"], sort_keys=True)) if "candidate" in package else None,
            "candidate_fields": sorted(package["candidate"]) if isinstance(package.get("candidate"), dict) else [],
            "proposal_present": "proposal" in package,
            **({"hypothesis_id": package["hypothesis_id"]} if "hypothesis_id" in package else {}),
            "context_gap_count": len(package.get("context_gaps", [])),
            "behavioral_context_count": len(package.get("behavioral_examples", [])),
            "retrieval_completeness": "unknown", "semantic_consistency": "unknown"}


def _response_view(raw):
    view = {"response_sha256": _hash(raw), "response_characters": len(raw), "semantic_consistency": "unknown"}
    collector = _active.get()
    if collector.capture_responses:
        view.update(response=raw[:16000], response_clipped=len(raw) > 16000)
    if len(raw) <= 16000:
        try:
            text = raw.strip()
            if text.startswith("```json\n") and text.endswith("```"):
                text = text[8:-3]
            value = json.loads(text)
            if isinstance(value, dict):
                # Preserve structural states, without accepting or interpreting them.
                states = {"supported", "refuted", "unresolved", "violation_supported", "violation_refuted",
                          "violated", "satisfied", "option_1", "option_2", "unknown"}
                view["model_states"] = {k: value[k] if isinstance(value[k], str) and value[k] in states else "unrecognized"
                                        for k in ("verdict", "conclusion", "outcome", "selected") if k in value}
                view["field_lengths"] = {k: len(value[k]) for k in ("reason", "rationale", "path_analysis") if isinstance(value.get(k), str)}
                view["citation_counts"] = {k: len(value[k]) for k in ("supporting_citations", "counter_citations", "citations", "counterevidence") if isinstance(value.get(k), list)}
        except (ValueError, TypeError):
            pass
    return view


def diagnostic_call(complete, prompt, stage, *, output_cap=None, schema=None, **ids):
    collector = _active.get()
    if collector is None:
        return complete()
    with collector._lock:
        collector._requests += 1
        scope = {"request_id": f"R-{collector._requests:05d}", "stage": stage, **ids}
    collector._last_call = scope
    token = _request.set(scope)
    try:
        try:
            package = _package_view(prompt)
            schema_hash = _hash(json.dumps(schema.model_json_schema(), sort_keys=True)) if schema is not None else None
            emit("model.request", prompt_sha256=_hash(prompt), prompt_characters=len(prompt),
                 output_cap=output_cap, schema_sha256=schema_hash, **package)
        except Exception:
            collector.collection_failed()
        try:
            raw = complete()
        except Exception as error:
            emit("model.failed", error_type=type(error).__name__, tokens="unknown")
            raise
        try:
            if isinstance(raw, str):
                emit("model.response", **_response_view(raw))
        except Exception:
            collector.collection_failed()
        return raw
    finally:
        _request.reset(token)


def record_result(result):
    if _active.get() is None:
        return
    try:
        emit("review.completed", canonical_run_id=result.run_id, decision=result.decision, health=result.health.status,
             finding_count=len(result.product_findings), budget=result.provenance.get("budget"),
             reviewer_commit=result.provenance.get("reviewer_commit"), reviewer_dirty=result.provenance.get("dirty"),
             semantic_consistency="unknown", http_attempts="unknown")
        for record in result.agent_runs:
            emit("discovery.completed", bundle_id=record.get("bundle_id"), status=record.get("status"),
                 stage_status=record.get("stage_status"), admission=record.get("admission"),
                 assessments=[{k:v for k,v in row.items() if k in {"unit_id", "status", "hypothesis_outcome", "evidence_refs"}}
                              for row in record.get("assessments", [])],
                 proof_runs=[{k:v for k,v in row.items() if k in {"hypothesis_ids", "status", "conclusion", "repair_attempted", "spans"}}
                             for row in record.get("proof_runs", [])])
        for record in result.provenance.get("requirement_runs", []):
            emit("requirement.completed", requirement_id=record["requirement_id"], investigation_id=record["id"],
                 status=record["status"], attempted=record["attempted"], observation_refs=record["observation_refs"])
        for record in result.finding_verifications:
            emit("verification.completed", candidate_id=record.candidate_id, candidate_fingerprint=record.candidate_fingerprint,
                 status=record.status, verdict=record.verdict, verification_method=record.verification_method,
                 observation_refs=list(record.observation_refs), attempts=len(record.attempts))
    except Exception:
        _active.get().collection_failed()
