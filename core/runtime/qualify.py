"""Structural candidate admission; semantic refutation belongs to source verification."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Optional

from core.agent.contract import is_hedge, proof_complete
from core.runtime.models import Candidate

VERIFIED_BUG = "VERIFIED_BUG"
PLAUSIBLE_BUT_UNPROVEN = "PLAUSIBLE_BUT_UNPROVEN"
DISPROVED = "DISPROVED"
NOT_A_DEFECT = "NOT_A_DEFECT"

_VIOLATION = re.compile(
    r"(?i)\b(would|will fail|when empty|if none|crash|leak|wrong|accepted|unguarded|"
    r"mismatch|hardcoded|ignores?)\b|does not match"
)
_CONSUMER = re.compile(r"(?i)\b(submit|persist|write|save|store|dispatch|enqueue)\b")
_DISPLAY = re.compile(r"(?i)\b(display|print|tooltip|label|render|summary|ui)\b")


@dataclass
class QualifiedFinding:
    status: str
    file: str = ""
    start_line: int = 0
    end_line: int = 0
    symbol: str = ""
    claim: str = ""
    existing_code: str = ""
    invariant: str = ""
    violating_condition: str = ""
    execution_path: List[str] = field(default_factory=list)
    counter_evidence: List[str] = field(default_factory=list)
    reason: str = ""


def _has_consumer(cand: Candidate) -> bool:
    path = [str(s).strip() for s in (cand.execution_path or []) if str(s).strip()]
    if len(path) >= 2:
        return True
    joined = " ".join(path).lower()
    text = f"{cand.claim or ''} {cand.actual or ''} {cand.violating_condition or ''} {joined}"
    if _CONSUMER.search(text):
        return True
    if _VIOLATION.search(text):
        return True
    # A concrete trigger plus different expected/actual observable outcomes is
    # already an execution claim worth falsifying. Requiring vocabulary such
    # as "persist" or "crash" incorrectly excludes validation and UI-contract
    # regressions (for example a client limit diverging from server settings).
    expected = " ".join(str(cand.expected or "").lower().split())
    actual = " ".join(str(cand.actual or "").lower().split())
    if cand.violating_condition and expected and actual and expected != actual:
        return True
    return False


def qualify_finding(cand: Candidate, hunk: str = "") -> QualifiedFinding:
    """No LLM. Ask where the violation is, not whether the concern is plausible."""
    # Hunk text can mix historical and current source. It is never protection proof.
    claim = f"{cand.title or ''} {cand.claim or ''} {cand.invariant or ''}"
    base = QualifiedFinding(
        status=PLAUSIBLE_BUT_UNPROVEN,
        file=str(cand.file or ""),
        start_line=int(cand.start_line or 0),
        symbol=str(cand.symbol or ""),
        claim=str(cand.claim or ""),
        existing_code=str(cand.existing_code or ""),
        invariant=str(cand.invariant or ""),
        violating_condition=str(cand.violating_condition or ""),
        execution_path=list(cand.execution_path or []),
        counter_evidence=list(cand.counter_evidence or []),
    )
    if not proof_complete(cand.to_dict() if hasattr(cand, "to_dict") else {}):
        base.status = PLAUSIBLE_BUT_UNPROVEN
        base.reason = "incomplete_proof"
        return base
    if is_hedge(cand.title, cand.claim, getattr(cand, "confidence", None)):
        base.status = PLAUSIBLE_BUT_UNPROVEN
        base.reason = "unproven"
        return base
    if not _has_consumer(cand):
        base.status = PLAUSIBLE_BUT_UNPROVEN
        base.reason = "unproven"
        return base
    expected = " ".join(str(cand.expected or "").lower().split())
    actual = " ".join(str(cand.actual or "").lower().split())
    has_observable_delta = bool(
        cand.violating_condition and expected and actual and expected != actual
    )
    if _DISPLAY.search(claim) and not _CONSUMER.search(claim) and not has_observable_delta:
        base.status = PLAUSIBLE_BUT_UNPROVEN
        base.reason = "unproven"
        return base
    base.status = PLAUSIBLE_BUT_UNPROVEN
    base.reason = "plausible"
    return base
