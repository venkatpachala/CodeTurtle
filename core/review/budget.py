"""Shared bounded model work. Wall time is checked between calls."""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Literal
from core.review.diagnostics import emit


class BudgetExceeded(RuntimeError):
    pass


Lane = Literal["discovery", "investigation", "verification", "general"]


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

    def reserve(self, prompt: str, *, lane: Lane = "general") -> None:
        verification = min(2, max(0, self.max_model_calls - 1))
        investigation = min(4, max(0, self.max_model_calls - verification - 1))
        held = 0
        if lane in {"discovery", "investigation"}:
            held += max(0, verification - self.calls_by_lane.get("verification", 0))
        if lane == "discovery":
            held += max(0, investigation - self.calls_by_lane.get("investigation", 0))
        if (self.calls >= self.max_model_calls - held or self.prompt_chars + len(prompt) > self.max_prompt_chars
                or time.monotonic() - self.started >= self.max_wall_seconds):
            emit("budget.denied", lane=lane, calls=self.calls, prompt_chars=self.prompt_chars,
                 held_calls=held, input_tokens="unknown")
            raise BudgetExceeded(f"review model budget exhausted for {lane}")
        self.calls += 1
        self.prompt_chars += len(prompt)
        self.calls_by_lane[lane] = self.calls_by_lane.get(lane, 0) + 1
        emit("budget.reserved", lane=lane, calls=self.calls, prompt_chars=self.prompt_chars,
             held_calls=held, input_tokens="unknown")

    def to_dict(self) -> dict:
        return {"verification_work":dict(self.verification_work), "max_verification_attempts":self.max_verification_attempts, "max_verification_survivors":self.max_verification_survivors, "provider_attempts":self.provider_attempts, "provider_successes":self.provider_successes, "provider_failures":self.provider_failures, "gateway_failures":self.gateway_failures, "calls": self.calls, "prompt_chars": self.prompt_chars, "calls_by_lane": dict(self.calls_by_lane),
                "elapsed_seconds": time.monotonic() - self.started,
                "max_model_calls": self.max_model_calls, "max_prompt_chars": self.max_prompt_chars,
                "max_wall_seconds": self.max_wall_seconds}

    def admit_verification(self, candidate_id: str) -> None:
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

    def complete_verification(self, candidate_id: str, outcome: str, *, deterministic=False) -> None:
        self.verification_work[outcome] += 1
        if deterministic:
            self.verification_work['deterministic'] += 1
        emit('verification.finished', candidate_id=candidate_id, outcome=outcome, deterministic=deterministic)

    def provider_start(self) -> None:
        if self.provider_attempts >= self.calls or self.provider_attempts >= self.max_model_calls or time.monotonic()-self.started >= self.max_wall_seconds:
            raise BudgetExceeded('provider invocation quota exhausted')
        self.provider_attempts += 1
