"""Deterministic investigation priority, never a defect verdict."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any

_PERSISTENCE_CALL = re.compile(
    r"\b(?:prisma|db|database|repository|session|store|tx)(?:\.[A-Za-z_]\w*)*"
    r"\.(?:create|insert|update|upsert|delete|remove|replace)(?:Many|One)?\s*\("
    r"|\.(?:deleteMany|updateMany|upsertMany|insertMany)\s*\("
)
_SYNCHRONIZATION = re.compile(
    r"\bsync\.(?:Mutex|RWMutex|Once|WaitGroup)\b"
    r"|\.(?:Lock|RLock|Unlock|RUnlock|try_lock|lock_shared|unlock_shared)\s*\("
    r"|\b(?:threading|asyncio)\.(?:Lock|RLock|Semaphore)\s*\("
)


def get(unit: Any, key: str, default: Any = "") -> Any:
    return unit.get(key, default) if isinstance(unit, dict) else getattr(unit, key, default)


@dataclass(frozen=True)
class Priority:
    score: int
    reasons: tuple[str, ...]


def touches_persistence(unit: Any) -> bool:
    """Detect visible storage mutation context, including edits to call arguments."""
    return get(unit, "kind") == "source" and bool(_PERSISTENCE_CALL.search(str(get(unit, "excerpt"))))


def touches_synchronization(unit: Any) -> bool:
    """Recognize changed lock boundaries and common synchronization primitives."""
    return get(unit, "kind") == "source" and any(
        line[:1] in {"+", "-"} and _SYNCHRONIZATION.search(line[1:])
        for line in str(get(unit, "excerpt")).splitlines()
    )


def priority(unit: Any) -> Priority:
    kind = get(unit, "kind")
    if kind not in {"source", "test"}:
        return Priority(-100, ("non_executable_change",))
    changed = [line for line in str(get(unit, "excerpt")).splitlines()
               if line[:1] in {"+", "-"} and not line.startswith(("+++", "---"))]
    bodies = [line[1:].strip() for line in changed if line[1:].strip()]
    declaration = re.compile(r"^(?:from\s|import\s|(?:pub(?:\([^)]*\))?\s+)?(?:use|mod)\s|export\s+(?:type|\{))")
    if bodies and all(declaration.match(line) for line in bodies):
        return Priority(-10, ("import_or_module_declarations",))
    score = 10 if kind == "source" else 3
    reasons = ["source_behavior" if kind == "source" else "test_behavior"]
    controls = re.compile(r"\b(?:if|unless|match|raise|throw|return|await|delete|commit|rollback|lock|authorize|authenticate)\b")
    if any(line.startswith("-") and controls.search(line[1:]) for line in changed):
        score += 12
        reasons.append("removed_control_or_effect")
    if any(controls.search(line) for line in bodies):
        score += 4
        reasons.append("control_or_effect_change")
    if touches_persistence(unit):
        score += 8
        reasons.append("persistence_mutation")
    if touches_synchronization(unit):
        score += 8
        reasons.append("synchronization_change")
    hint = get(unit, "risk_hint", "none")
    if hint in {"mutation", "io"}:
        score += 8 if hint == "mutation" else 4
        reasons.append(hint)
    return Priority(score, tuple(reasons))


def plan_admission(units: list, *, max_units: int = 8, max_chars: int = 9500) -> tuple[list, list[dict]]:
    ranked = sorted(enumerate(units), key=lambda pair: (-priority(pair[1]).score, pair[0]))
    selected, records, used = [], [], 0
    for _, unit in ranked:
        item = priority(unit)
        text = str(get(unit, "excerpt"))
        reason = ("non_executable_change" if item.score == -100 else "excerpt_limit" if len(text) > 2500
                  else "unit_limit" if len(selected) >= max_units else "character_limit" if used+len(text) > max_chars else "selected")
        if reason == "selected":
            selected.append(unit)
            used += len(text)
        records.append({"unit_id": str(get(unit, "id")), "path": str(get(unit, "path")),
                        **asdict(item), "selected": reason == "selected", "reason": reason})
    return selected, records


def operation_order(units, records, questions, changes):
    """Group all hunks of the same operation, scheduling its body first."""
    from collections import defaultdict
    keys = defaultdict(list)
    for q in questions:
        if q.symbol and (q.path,q.symbol) not in keys[q.unit_id]:
            keys[q.unit_id].append((q.path,q.symbol))
    by_symbol={(c['path'],c['symbol']):c for c in changes}
    groups=defaultdict(list)
    for u in units:
        uid=str(get(u,'id'))
        owner=next(iter(keys[uid]), (get(u,'path'),uid))
        groups[owner].append(u)
    ranks={str(get(u,'id')):i for i,u in enumerate(units)}
    plans={r['unit_id']:r for r in records}
    def body_first(u):
        uid=str(get(u,'id'))
        change=by_symbol.get(next(iter(keys[uid]),None),{})
        first=change.get('head_line') or change.get('base_line') or 0
        end=change.get('head_end_line') or change.get('base_end_line') or first
        return (not (get(u,'start_line',1)<=end and get(u,'end_line',1)>=first),ranks[uid])
    ordered=[]
    for owner, group in groups.items():
        for u in sorted(group,key=body_first):
            plans[str(get(u,'id'))]['operation_group']=list(owner)
            ordered.append(u)
    return ordered
