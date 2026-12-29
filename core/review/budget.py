"""Shared bounded model work. Wall time is checked between calls."""
from __future__ import annotations

import time
import math
from threading import RLock, Event
from functools import wraps
from dataclasses import dataclass, field
from typing import Literal
from core.review.diagnostics import emit


def synchronized(method):
    @wraps(method)
    def guarded(self,*args,**kwargs):
        with self._lock:return method(self,*args,**kwargs)
    return guarded


class BudgetExceeded(RuntimeError):
    pass


Lane = Literal["discovery", "investigation", "verification", "general"]


@dataclass(frozen=True)
class AdmissionAdvice:
    """Non-reserving admission snapshot, with None for unknown admissibility."""

    admissible: bool | None
    reason: str
    estimated_nano: int | None = None
    headroom_nano: int | None = None
    request_id: str | None = None


@dataclass(frozen=True)
class PacketPlan:
    limit: int
    target: int
    remaining: int
    calls_available: int
    reason: str


@dataclass
class ReviewBudget:
    max_model_calls: int = 12
    max_prompt_chars: int = 120000
    max_wall_seconds: float = 300.0
    max_verification_attempts: int = 3
    max_verification_survivors: int = 3
    verification_work: dict[str, int] = field(default_factory=lambda: dict.fromkeys(("admitted", "attempted", "survivors", "refuted", "unresolved", "failed", "deferred", "exhausted", "verified", "deterministic"), 0))
    provider_attempts: int = 0
    provider_successes: int = 0
    provider_failures: int = 0
    gateway_failures: int = 0
    calls: int = 0
    prompt_chars: int = 0
    started: float = field(default_factory=time.monotonic)
    calls_by_lane: dict[str, int] = field(default_factory=dict)
    source_exploration_used: bool = False
    _provider_wait_by_lane: dict[str, float] = field(default_factory=dict, repr=False, compare=False)

    _lock: object = field(default_factory=RLock,repr=False,compare=False)
    _cancelled: object = field(default_factory=Event,repr=False,compare=False)
    cancellation_reason: str = ''

    def __post_init__(self):
        if not math.isfinite(self.max_wall_seconds) or self.max_wall_seconds<0 or not math.isfinite(self.started):raise ValueError('invalid monotonic deadline')
        if any(type(v) is not int or v<0 for v in (self.max_model_calls,self.max_prompt_chars,self.max_verification_attempts,self.max_verification_survivors)):raise ValueError('invalid review resource limit')

    def cancel(self, reason='owner_cancelled'):
        with self._lock:
            self.cancellation_reason=reason if reason in {'owner_cancelled','worker_cancelled','deadline_exceeded','graph_treatment_unavailable','financial_admission_denied'} else 'owner_cancelled'
            self._cancelled.set()
        emit('budget.cancelled',reason=self.cancellation_reason)

    def is_cancelled(self):
        return self._cancelled.is_set()

    def remaining(self):
        if self._cancelled.is_set():raise BudgetExceeded('review cancelled: '+self.cancellation_reason)
        remaining=self.max_wall_seconds-(time.monotonic()-self.started)
        if remaining<=0:raise BudgetExceeded('review deadline exceeded')
        return remaining

    @synchronized
    def reserve_source_exploration(self) -> bool:
        """One source exploration across all bundles sharing this review."""
        self.remaining()
        if self.source_exploration_used:return False
        self.source_exploration_used=True
        return True

    def _admission(self, prompt: str, lane: Lane) -> tuple[str, int]:
        verification = min(2, max(0, self.max_model_calls - 1))
        investigation = min(4, max(0, self.max_model_calls - verification - 1))
        held = 0
        if lane in {"discovery", "investigation"}:
            held += max(0, verification - self.calls_by_lane.get("verification", 0))
        if lane == "discovery":
            held += max(0, investigation - self.calls_by_lane.get("investigation", 0))
        if time.monotonic() - self.started >= self.max_wall_seconds:
            return "deadline_exceeded", held
        if self.calls >= self.max_model_calls - held:
            return "review_call_limit", held
        if self.prompt_chars + len(prompt) > self.max_prompt_chars:
            return "review_prompt_limit", held
        return "admissible", held

    @synchronized
    def packet_plan(self, cap: int, *, lane: Lane) -> PacketPlan:
        """Advisory only. A concurrent worker may win the final reservation."""
        reason, held = self._admission("", lane)
        if self.is_cancelled():
            reason = "cancelled"
        remaining = max(0, self.max_prompt_chars - self.prompt_chars)
        available = max(0, self.max_model_calls - self.calls - held)
        limit = min(cap, remaining)
        reserve = min(cap // 2, remaining // 3) if remaining >= cap and held else 0
        target = min(limit, remaining - reserve)
        if lane == "investigation" and available > 1 and remaining > cap:
            # Leave room for a dependent read and a verification decision.
            target = min(target, max(cap * 4 // 5, remaining // 3))
        return PacketPlan(limit, target, remaining, available, reason)

    @synchronized
    def remaining_prompt_characters(self) -> int:
        """Snapshot for packing. Actual consumption must still reserve atomically."""
        return max(0, self.max_prompt_chars - self.prompt_chars)

    @synchronized
    def assess(self, prompt: str, *, lane: Lane = "general") -> AdmissionAdvice:
        if self.is_cancelled():
            return AdmissionAdvice(False, "cancelled")
        reason, _ = self._admission(prompt, lane)
        return AdmissionAdvice(reason == "admissible", reason)

    @synchronized
    def reserve(self, prompt: str, *, lane: Lane = "general") -> None:
        self.remaining()
        reason, held = self._admission(prompt, lane)
        if reason != "admissible":
            emit("budget.denied", lane=lane, calls=self.calls, prompt_chars=self.prompt_chars,
                 held_calls=held, input_tokens="unknown")
            raise BudgetExceeded(f"review model budget exhausted for {lane}")
        self.calls += 1
        self.prompt_chars += len(prompt)
        self.calls_by_lane[lane] = self.calls_by_lane.get(lane, 0) + 1
        emit("budget.reserved", lane=lane, calls=self.calls, prompt_chars=self.prompt_chars,
             held_calls=held, input_tokens="unknown")

    @synchronized
    def to_dict(self) -> dict:
        return {"cancelled":self._cancelled.is_set(), "cancellation_reason":self.cancellation_reason, "verification_work":dict(self.verification_work), "max_verification_attempts":self.max_verification_attempts, "max_verification_survivors":self.max_verification_survivors, "provider_attempts":self.provider_attempts, "provider_successes":self.provider_successes, "provider_failures":self.provider_failures, "gateway_failures":self.gateway_failures, "calls": self.calls, "prompt_chars": self.prompt_chars, "calls_by_lane": dict(self.calls_by_lane),
                "elapsed_seconds": time.monotonic() - self.started,
                "max_model_calls": self.max_model_calls, "max_prompt_chars": self.max_prompt_chars,
                "max_wall_seconds": self.max_wall_seconds}

    @synchronized
    def admit_verification(self, candidate_id: str) -> None:
        self.remaining()
        self.verification_work['admitted'] += 1
        reason = ('attempt_limit' if self.verification_work['attempted'] >= self.max_verification_attempts else
                  'survivor_limit' if self.verification_work['survivors'] >= self.max_verification_survivors else
                  'wall_limit' if time.monotonic() - self.started >= self.max_wall_seconds else None)
        if reason:
            self.verification_work['deferred'] += 1
            emit('verification.deferred', candidate_id=candidate_id, reason=reason)
            raise BudgetExceeded(reason)
        self.verification_work['attempted'] += 1
        emit('verification.started', candidate_id=candidate_id, attempt=self.verification_work['attempted'])

    @synchronized
    def complete_verification(self, candidate_id: str, outcome: str, *, deterministic=False) -> None:
        self.verification_work[outcome] += 1
        if deterministic:
            self.verification_work['deterministic'] += 1
        emit('verification.finished', candidate_id=candidate_id, outcome=outcome, deterministic=deterministic)

    @synchronized
    def record_provider_wait(self, lane: Lane, seconds: float) -> None:
        self._provider_wait_by_lane[lane] = self._provider_wait_by_lane.get(lane, 0.0) + seconds

    @synchronized
    def provider_wait_by_lane(self) -> dict[str, float]:
        return dict(self._provider_wait_by_lane)

    @synchronized
    def provider_start(self) -> None:
        self.remaining()
        if self.provider_attempts >= self.calls or self.provider_attempts >= self.max_model_calls or time.monotonic()-self.started >= self.max_wall_seconds:
            raise BudgetExceeded('provider invocation quota exhausted')
        self.provider_attempts += 1

    @synchronized
    def provider_finish(self, *, success, returned=False):
        if success:self.provider_successes+=1
        elif returned:self.gateway_failures+=1
        else:self.provider_failures+=1
