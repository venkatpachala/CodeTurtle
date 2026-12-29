"""Reserve OpenAI cost before a request and reconcile provider usage after it.

Amounts are integer nano-USD. A missing usage report keeps the full
reservation, because a timeout can still be billed. An estimate is never
relabeled exact.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import itertools
import time
from threading import RLock
from core.review.budget import AdmissionAdvice, BudgetExceeded, synchronized
from core.review.diagnostics import emit

from core.gateway.pricing import estimate_input_tokens, quote_nano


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
    allow_estimates: bool = False
    _lock: object = field(default_factory=RLock,repr=False,compare=False)
    _admitted: dict = field(default_factory=dict,repr=False)
    _finalized: set = field(default_factory=set,repr=False)
    _ids: itertools.count = field(default_factory=lambda: itertools.count(1))

    def __post_init__(self):
        if type(self.limit_nano) is not int or self.limit_nano < 0:
            raise ValueError("invalid spend limit")
        for name, cap in self.lanes.items():
            if type(cap) is not int or cap < 0:
                raise ValueError(f"invalid lane cap {name}")
            self.lane_spent.setdefault(name, 0)
            self.lane_outstanding.setdefault(name, 0)

    @synchronized
    def committed(self, lane: str | None = None) -> int:
        if lane is None:
            return self.spent_nano + self.outstanding_nano
        return self.lane_spent.get(lane, 0) + self.lane_outstanding.get(lane, 0)

    def _quote(self, *, lane: str, model: str, prompt: str, max_output_tokens: int,
               qualified_input_tokens: int | None) -> tuple[AdmissionAdvice, int | None, str]:
        """Check the same financial conditions for preflight and reservation."""
        if self.halted:
            return AdmissionAdvice(False, "spend_halted"), None, "spend ledger stopped after a reservation shortfall or missing usage"
        if lane not in self.lanes:
            return AdmissionAdvice(False, "spend_lane_unauthorized"), None, f"spend lane is not authorized: {lane}"
        if type(max_output_tokens) is not int or max_output_tokens < 1:
            return AdmissionAdvice(False, "spend_invalid_output"), None, "invalid output reservation"
        if qualified_input_tokens is None and not self.allow_estimates:
            return AdmissionAdvice(False, "spend_estimate_unauthorized"), None, "cost token upper bound unqualified; estimated spending not authorized"
        if qualified_input_tokens is not None and (type(qualified_input_tokens) is not int or qualified_input_tokens < 0):
            return AdmissionAdvice(False, "spend_invalid_input_bound"), None, "invalid qualified token bound"
        estimated = qualified_input_tokens if qualified_input_tokens is not None else estimate_input_tokens(prompt)
        reserved = quote_nano(model, estimated, max_output_tokens)
        overall_remaining = self.limit_nano - self.committed()
        lane_remaining = self.lanes[lane] - self.committed(lane)
        headroom = max(0, min(overall_remaining, lane_remaining))
        if reserved > overall_remaining:
            return AdmissionAdvice(False, "spend_overall_limit", reserved, headroom), estimated, "reserved cost would exceed the overall spend limit"
        if reserved > lane_remaining:
            return AdmissionAdvice(False, "spend_lane_limit", reserved, headroom), estimated, f"reserved cost would exceed the {lane} spend limit"
        return AdmissionAdvice(True, "admissible", reserved, headroom), estimated, ""

    @synchronized
    def assess(self, *, lane: str, model: str, prompt: str, max_output_tokens: int,
               qualified_input_tokens: int | None = None) -> AdmissionAdvice:
        """Assess against present authority without allocating a reservation."""
        try:
            advice, _, _ = self._quote(
                lane=lane, model=model, prompt=prompt, max_output_tokens=max_output_tokens,
                qualified_input_tokens=qualified_input_tokens,
            )
        except (TypeError, ValueError):
            return AdmissionAdvice(False, "spend_unpriced_request")
        return advice

    @synchronized
    def reserve(self, *, lane: str, model: str, prompt: str, max_output_tokens: int, qualified_input_tokens: int | None = None) -> Reservation:
        advice, estimated, error = self._quote(
            lane=lane, model=model, prompt=prompt, max_output_tokens=max_output_tokens,
            qualified_input_tokens=qualified_input_tokens,
        )
        if not advice.admissible:
            raise BudgetExceeded(error)
        assert estimated is not None and advice.estimated_nano is not None
        reserved = advice.estimated_nano
        row = Reservation(
            id=next(self._ids),
            lane=lane,
            model=model,
            estimated_input_tokens=estimated,
            max_output_tokens=max_output_tokens,
            reserved_nano=reserved,
        )
        if qualified_input_tokens is not None:row.estimator='qualified_injected_input_bound'
        self._admitted[row.id]=(row,(row.lane,row.model,row.estimated_input_tokens,row.max_output_tokens,row.reserved_nano,row.estimator))
        self.records.append(row)
        self.outstanding_nano += reserved
        self.lane_outstanding[lane] = self.lane_outstanding.get(lane, 0) + reserved
        self.requests += 1
        emit('spend.reserved',reservation_id=row.id,lane=row.lane,reserved_nano=row.reserved_nano,estimator=row.estimator)
        return row

    def _owned(self,row):
        known=self._admitted.get(row.id)
        if known is None or known[0] is not row or known[1]!=(row.lane,row.model,row.estimated_input_tokens,row.max_output_tokens,row.reserved_nano,row.estimator):raise BudgetExceeded('foreign or altered spend reservation')
        if row.id in self._finalized or row.status!='outstanding':raise BudgetExceeded('spend reservation was already reconciled')

    @synchronized
    def reconcile(self, reservation: Reservation, usage: dict | None, *, outcome: str) -> Reservation:
        self._owned(reservation)
        if outcome not in {'completed','failed','incomplete','refused'}:raise BudgetExceeded('invalid spend outcome')
        actual, usage_status = _actual(reservation, usage)
        self._finalized.add(reservation.id)
        self.outstanding_nano -= reservation.reserved_nano
        self.lane_outstanding[reservation.lane] -= reservation.reserved_nano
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
            if reservation.estimator=="qualified_injected_input_bound":self.halted=True
        if reservation.actual_nano > reservation.reserved_nano:
            self.halted = True
        if outcome == "failed":
            self.failures += 1
        elif outcome == "incomplete":
            self.incomplete += 1
        elif outcome == "refused":
            self.refusals += 1
        emit('spend.reconciled',reservation_id=reservation.id,outcome=outcome,usage_status=usage_status,charged_nano=actual,actual_nano=actual if usage_status!='missing' else None,halted=self.halted)
        return reservation

    @synchronized
    def release_unsent(self, reservation: Reservation) -> None:
        """Drop a reservation when no request was transmitted."""
        self._owned(reservation)
        self._finalized.add(reservation.id)
        self.outstanding_nano -= reservation.reserved_nano
        self.lane_outstanding[reservation.lane] -= reservation.reserved_nano
        self.requests -= 1
        reservation.status = "released_unsent"
        reservation.actual_nano = 0
        reservation.usage_status = "not_sent"
        reservation.finished_at = time.time()
        emit("spend.released_unsent", reservation_id=reservation.id, lane=reservation.lane,
             released_nano=reservation.reserved_nano, charged_nano=0, usage_status="not_sent")


def _actual(reservation: Reservation, usage: dict | None) -> tuple[int, str]:
    if not isinstance(usage, dict):
        return reservation.reserved_nano, "missing"
    try:
        input_tokens = usage["input_tokens"]
        output_tokens = usage["output_tokens"]
        details = usage.get("input_tokens_details")
        if details is None:details={}
        if not isinstance(details,dict):raise TypeError
        def measured(name):
            value=details.get(name)
            if value is None:return 0 # Conservative discount only; public usage stays unknown.
            if type(value) is not int or value<0:raise TypeError
            return value
        cached=measured('cached_tokens');write_30=measured('ttl_30m_tokens');write_12=measured('ttl_12h_tokens')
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
_LEDGER_LOCK=RLock()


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
    with _LEDGER_LOCK:
        if _LEDGER is None:
            _LEDGER = ledger_from_settings()
        return _LEDGER


def install_ledger(ledger: SpendLedger | None) -> None:
    global _LEDGER
    with _LEDGER_LOCK:_LEDGER = ledger
