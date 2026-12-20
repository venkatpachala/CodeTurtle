"""Reserve OpenAI cost before a request and reconcile provider usage after it.

Amounts are integer nano-USD. A missing usage report keeps the full
reservation, because a timeout can still be billed. An estimate is never
relabeled exact.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import itertools
import time

from core.gateway.pricing import estimate_input_tokens, quote_nano
from core.review.budget import BudgetExceeded


@dataclass
class Reservation:
    id: int
    lane: str
    model: str
    estimated_input_tokens: int
    max_output_tokens: int
    reserved_nano: int
    status: str = "outstanding"
    actual_nano: int | None = None
    usage_status: str = "pending"
    estimator: str = "estimated_utf8_bytes_div_3_not_exact"
    started_at: float = field(default_factory=time.time)
    finished_at: float | None = None


@dataclass
class SpendLedger:
    limit_nano: int
    lanes: dict[str, int]
    spent_nano: int = 0
    outstanding_nano: int = 0
    lane_spent: dict[str, int] = field(default_factory=dict)
    lane_outstanding: dict[str, int] = field(default_factory=dict)
    requests: int = 0
    failures: int = 0
    incomplete: int = 0
    refusals: int = 0
    missing_usage: int = 0
    estimator_shortfalls: int = 0
    halted: bool = False
    retries: int = 0
    records: list[Reservation] = field(default_factory=list)
    _ids: itertools.count = field(default_factory=lambda: itertools.count(1))

    def __post_init__(self):
        if type(self.limit_nano) is not int or self.limit_nano < 0:
            raise ValueError("invalid spend limit")
        for name, cap in self.lanes.items():
            if type(cap) is not int or cap < 0:
                raise ValueError(f"invalid lane cap {name}")
            self.lane_spent.setdefault(name, 0)
            self.lane_outstanding.setdefault(name, 0)

    def committed(self, lane: str | None = None) -> int:
        if lane is None:
            return self.spent_nano + self.outstanding_nano
        return self.lane_spent.get(lane, 0) + self.lane_outstanding.get(lane, 0)

    def reserve(self, *, lane: str, model: str, prompt: str, max_output_tokens: int) -> Reservation:
        if self.halted:
            raise BudgetExceeded("spend ledger stopped after a reservation shortfall or missing usage")
        if lane not in self.lanes:
            raise BudgetExceeded(f"spend lane is not authorized: {lane}")
        if type(max_output_tokens) is not int or max_output_tokens < 1:
            raise BudgetExceeded("invalid output reservation")
        estimated = estimate_input_tokens(prompt)
        reserved = quote_nano(model, estimated, max_output_tokens)
        if self.committed() + reserved > self.limit_nano:
            raise BudgetExceeded("reserved cost would exceed the overall spend limit")
        if self.committed(lane) + reserved > self.lanes[lane]:
            raise BudgetExceeded(f"reserved cost would exceed the {lane} spend limit")
        row = Reservation(
            id=next(self._ids),
            lane=lane,
            model=model,
            estimated_input_tokens=estimated,
            max_output_tokens=max_output_tokens,
            reserved_nano=reserved,
        )
        self.records.append(row)
        self.outstanding_nano += reserved
        self.lane_outstanding[lane] = self.lane_outstanding.get(lane, 0) + reserved
        self.requests += 1
        return row

    def reconcile(self, reservation: Reservation, usage: dict | None, *, outcome: str) -> Reservation:
        if reservation.status != "outstanding":
            raise BudgetExceeded("spend reservation was already reconciled")
        self.outstanding_nano -= reservation.reserved_nano
        self.lane_outstanding[reservation.lane] -= reservation.reserved_nano
        actual, usage_status = _actual(reservation, usage)
        reservation.actual_nano = actual
        reservation.usage_status = usage_status
        reservation.status = outcome
        reservation.finished_at = time.time()
        self.spent_nano += actual
        self.lane_spent[reservation.lane] = self.lane_spent.get(reservation.lane, 0) + actual
        if usage_status == "missing":
            self.missing_usage += 1
            self.halted = True
        elif usage_status == "estimator_shortfall":
            self.estimator_shortfalls += 1
        if reservation.actual_nano > reservation.reserved_nano:
            self.halted = True
        if outcome == "failed":
            self.failures += 1
        elif outcome == "incomplete":
            self.incomplete += 1
        elif outcome == "refused":
            self.refusals += 1
        return reservation

    def release_unsent(self, reservation: Reservation) -> None:
        """Drop a reservation when no request was transmitted."""
        if reservation.status != "outstanding":
            raise BudgetExceeded("spend reservation was already reconciled")
        self.outstanding_nano -= reservation.reserved_nano
        self.lane_outstanding[reservation.lane] -= reservation.reserved_nano
        self.requests -= 1
        reservation.status = "released_unsent"
        reservation.actual_nano = 0
        reservation.usage_status = "not_sent"


def _actual(reservation: Reservation, usage: dict | None) -> tuple[int, str]:
    if not isinstance(usage, dict):
        return reservation.reserved_nano, "missing"
    try:
        input_tokens = usage["input_tokens"]
        output_tokens = usage["output_tokens"]
        details = usage.get("input_tokens_details") or {}
        cached = int(details.get("cached_tokens") or 0)
        write_30 = int(details.get("ttl_30m_tokens") or 0)
        write_12 = int(details.get("ttl_12h_tokens") or 0)
        if type(input_tokens) is not int or type(output_tokens) is not int:
            raise TypeError
        actual = quote_nano(
            reservation.model,
            input_tokens,
            output_tokens,
            cached_tokens=cached,
            write_30m_tokens=write_30,
            write_12h_tokens=write_12,
        )
    except (KeyError, TypeError, ValueError):
        return reservation.reserved_nano, "missing"
    status = "reconciled"
    if input_tokens > reservation.estimated_input_tokens or output_tokens > reservation.max_output_tokens:
        status = "estimator_shortfall"
    return actual, status


_LEDGER: SpendLedger | None = None


def ledger_from_settings(settings=None) -> SpendLedger:
    if settings is None:
        from config import settings as settings
    return SpendLedger(
        limit_nano=int(settings.openai_spend_limit_nano),
        lanes={
            "qualification": int(settings.openai_qualification_limit_nano),
            "sol_baseline": int(settings.openai_sol_baseline_limit_nano),
            "sol_graph": int(settings.openai_sol_graph_limit_nano),
        },
    )


def active_ledger() -> SpendLedger:
    global _LEDGER
    if _LEDGER is None:
        _LEDGER = ledger_from_settings()
    return _LEDGER


def install_ledger(ledger: SpendLedger | None) -> None:
    global _LEDGER
    _LEDGER = ledger
