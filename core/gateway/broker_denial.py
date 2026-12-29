"""Control replies from a trusted, isolated host broker.

The installer supplies a dedicated, peer-controlled channel. A digest and a
fresh challenge correlate its replies, they do not authenticate a peer. HTTP
responses and provider exceptions never enter the control reply parser.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import secrets
from typing import Callable


_REASONS = {"graph_treatment_unavailable", "financial_admission_denied"}


class BrokerDeniedBeforeDispatch(RuntimeError):
    """Terminal local attempt. The broker confirmed no provider dispatch."""

    def __init__(self, reason: str):
        if reason not in _REASONS:
            raise ValueError("unknown broker denial")
        self.kind = reason
        super().__init__(reason)


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate broker field")
    return obj


@dataclass(frozen=True)
class TrustedBrokerTransport:
    """Only install for a trusted host channel, never a provider response stream."""

    exchange: Callable[[bytes, float, str], bytes]
    run_id: str
    case_id: str

    def __post_init__(self):
        if not callable(self.exchange) or any(
            type(value) is not str or not value.strip() or len(value) > 128
            for value in (self.run_id, self.case_id)
        ):
            raise ValueError("invalid broker binding")

    def dispatch(self, payload: bytes, timeout: float) -> tuple[int, bytes] | BrokerDeniedBeforeDispatch:
        attempt_id = secrets.token_hex(16)
        raw = self.exchange(payload, timeout, attempt_id)
        if type(raw) is not bytes or not 0 < len(raw) <= 7_000_000:
            raise ValueError("invalid broker frame")
        reply = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
        if type(reply) is not dict:
            raise ValueError("invalid broker reply")
        if (reply.keys() == {"status", "body"} and type(reply["status"]) is int
                and 100 <= reply["status"] <= 599 and type(reply["body"]) is str):
            return reply["status"], reply["body"].encode()
        reason = reply.get("reason")
        if (type(reason) is not str or reason not in _REASONS
                or reply.get("usage_expected") is not False or reply.get("retry_allowed") is not False
                or reply != {
                    "run_id": self.run_id, "case_id": self.case_id, "attempt_id": attempt_id,
                    "request_sha256": hashlib.sha256(payload).hexdigest(),
                    "transmission_state": "confirmed_not_sent", "usage_expected": False,
                    "retry_allowed": False, "phase": "pre_dispatch", "status": "denied",
                    "reason": reason, "ledger_state": "no_reservation",
                }):
            raise ValueError("unconfirmed broker denial")
        # Return a value so a channel exception can never authorize a release.
        return BrokerDeniedBeforeDispatch(reason)
