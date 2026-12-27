"""Source-supported feedback that never participates in review policy."""
from __future__ import annotations

import hashlib
import json
import textwrap
from typing import Literal

from pydantic import Field

from core.domain.observations import SourceCitation
from core.domain.review_contracts import DomainRecord, NonBlank

AdvisoryCategory = Literal["SOURCE_SUPPORTED_CONCERN", "COMPATIBILITY_WARNING"]
_MECHANISMS = {
    "COMPATIBILITY_WARNING": "The supplied positional arguments bind to different parameters, producing different conditional outcomes.",
    "SOURCE_SUPPORTED_CONCERN": "The supplied invocation produces different conditional outcomes along the selected source paths.",
}
_LIMITATION = "The source comparison establishes only the given invocation and selected paths."
_AUTHORITY = "Applicable compatibility authority and consumer impact remain unresolved."
_DISPATCH = "The comparison assumes ordinary dispatch of the specified receiver and method."
_RECEIVER = "The given receiver state is hypothetical until independently established."


def _advisory_id(path, symbol, trigger, base, head):
    parts = [path, symbol, trigger, base.model_dump(), head.model_dump()]
    digest = hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()
    return "ADV-" + digest[:24]


def _assumptions(symbol, trigger, states):
    assumptions = [_AUTHORITY]
    if "." in symbol:
        assumptions.append(_DISPATCH)
        if any(states.values()) and not trigger.startswith("Construct "):
            assumptions.append(_RECEIVER)
    return tuple(assumptions)


def _anchors(fact, catalog):
    anchors = {}
    for side in ("base", "head"):
        binding = fact["bindings"][side]
        observation = catalog[binding["observation_id"]]
        first, last = binding["range"]
        lines = observation.text.splitlines()
        quote = "\n".join(lines[first - observation.start_line:last - observation.start_line + 1])
        anchors[side] = SourceCitation(observation_id=observation.id, start_line=first, end_line=last, quote=quote)
    return anchors


def _category(fact):
    if fact.get("rebinding", {}).get("positional_rebindings"):
        return "COMPATIBILITY_WARNING"
    return "SOURCE_SUPPORTED_CONCERN"


class Advisory(DomainRecord):
    id: NonBlank
    category: AdvisoryCategory
    path: NonBlank
    symbol: NonBlank
    trigger: NonBlank
    mechanism: NonBlank
    base: SourceCitation
    head: SourceCitation
    receiver_states: dict = Field(default_factory=dict)
    previous: str
    current: str
    previous_kind: Literal["return_value", "raises"]
    current_kind: Literal["return_value", "raises"]
    assumptions: tuple[NonBlank, ...] = Field(min_length=1)
    confidence_limitation: NonBlank
    counterevidence: tuple[SourceCitation, ...] = ()
    hypothesis_id: NonBlank
    blocking: Literal[False] = False
    publication_eligible: Literal[False] = False
    verified: Literal[False] = False

    def validate_sources(self, observations):
        """Replay stored operation excerpts. Pinned Git authentication is separate."""
        from core.intelligence.call_binding import bind_invocation, select_callable
        from core.intelligence.conditional_invocation import proposal
        from core.intelligence.conditional_path import analyze_path

        if self.id != _advisory_id(self.path, self.symbol, self.trigger, self.base, self.head):
            raise ValueError("advisory identity mismatch")
        if self.mechanism != _MECHANISMS[self.category] or self.confidence_limitation != _LIMITATION:
            raise ValueError("advisory metadata exceeds the supported source comparison")
        if self.assumptions != _assumptions(self.symbol, self.trigger, self.receiver_states):
            raise ValueError("advisory assumption metadata mismatch")
        trigger = self.trigger.partition("; call ")[2] if self.trigger.startswith("Construct ") else self.trigger
        supplied = proposal(trigger, self.symbol)
        if supplied is None or set(self.receiver_states) != {"base", "head"}:
            raise ValueError("advisory has no bounded invocation")
        snapshots, outcomes, positions = set(), {}, {}
        for side in ("base", "head"):
            citation = getattr(self, side)
            obs = citation.validate_against(observations)
            if obs.path != self.path or obs.revision_side != side:
                raise ValueError("advisory source identity mismatch")
            snapshots.add(obs.snapshot_id)
            code, symbol = textwrap.dedent(citation.quote), self.symbol
            if "." in symbol:
                symbol = "AdvisoryScope." + symbol.rsplit(".", 1)[1]
                code = "class AdvisoryScope:\n" + textwrap.indent(code, "    ")
            try:
                target = select_callable(code, symbol)
                binding = bind_invocation(target, supplied.call)
                result = analyze_path(target.node, binding.values, receiver_name=binding.receiver,
                                      receiver_state=self.receiver_states[side])
            except (SyntaxError, TypeError, RecursionError) as exc:
                raise ValueError("advisory operation cannot be replayed") from exc
            if result["status"] != "evaluated":
                raise ValueError("advisory path cannot be replayed")
            positions[side] = {origin.position: name for name, origin in binding.origins.items()
                               if origin.kind == "positional"}
            outcomes[side] = result["outcome"]
        for citation in self.counterevidence:
            if citation.validate_against(observations).snapshot_id not in snapshots:
                raise ValueError("advisory counterevidence mixes snapshots")
        if len(snapshots) != 1:
            raise ValueError("advisory mixes snapshots")
        if outcomes["base"] == outcomes["head"] or not self._matches_outcomes(outcomes):
            raise ValueError("advisory lacks recorded directional difference")
        if (self.category == "COMPATIBILITY_WARNING") != (positions["base"] != positions["head"]):
            raise ValueError("advisory category disagrees with positional binding")

    def _matches_outcomes(self, fact):
        return (fact["base"] == {"kind": self.previous_kind, "value": self.previous}
                and fact["head"] == {"kind": self.current_kind, "value": self.current})

    def validate_pinned_sources(self, catalog, view):
        """Reconstruct declaration identity and receiver state from pinned source."""
        from core.intelligence.conditional_invocation import compare_claim

        operations = {}
        for side in ("base", "head"):
            citation = getattr(self, side)
            obs = citation.validate_against(catalog)
            view.register((obs,))
            operations[side] = {"observation_id": obs.id}
        for citation in self.counterevidence:
            obs = citation.validate_against(catalog)
            if not view.authenticate(obs, (obs.path,)):
                raise ValueError("advisory counterevidence differs from pinned Git source")
        fact = compare_claim(view, operations, self.path, self.symbol, self.trigger)
        if (fact.get("status") != "evaluated" or _intentional_break(fact) or _category(fact) != self.category
                or not self._matches_outcomes(fact) or _anchors(fact, catalog) != {"base": self.base, "head": self.head}
                or self.receiver_states != {side: fact["paths"][side]["receiver_state"] for side in ("base", "head")}):
            raise ValueError("advisory comparison differs from pinned Git source")


def _contradicted_or_resolved(row):
    if (row.get("mechanical_conflict") or row.get("publication") == "promoted"
            or row.get("disposition") == "refuted" or row.get("final_disposition") == "refuted"):
        return True
    return any(entry.get("stage") == "final_verification" and entry.get("disposition") in {"supported", "refuted"}
               for entry in row.get("history", ()))


def _intentional_break(fact):
    return (fact.get("receiver_provenance", {}).get("head", {}).get("intentional_break", False)
            or any(item.get("side") == "head"
                   for item in fact.get("compatibility", {}).get("counterevidence", ())))


def build_advisories(agent_runs, observations, view, verification_records=()):
    """Admit only a replayable directional difference with no known refutation."""
    from core.intelligence.conditional_invocation import compare_claim

    if view is None:
        return []
    catalog = {obs.id: obs for obs in observations}
    decisions = {record.id: record.decision for record in verification_records if record.decision is not None}
    comparisons = []
    suppressed = set()
    for run in agent_runs:
        for proof in run.get("proof_runs", ()):
            row = proof.get("investigation", {})
            original = row.get("conditional_invocation", {})
            if original.get("status") != "evaluated":
                continue
            try:
                path = catalog[original["bindings"]["base"]["observation_id"]].path
                key = (path, original["symbol"], row["trigger"])
            except (KeyError, TypeError):
                continue
            comparisons.append((key, original["bindings"], row))
            if _contradicted_or_resolved(row):
                suppressed.add(key)
    admitted = {}
    for key, operations, row in comparisons:
        if key in suppressed:
            continue
        path, symbol, trigger = key
        try:
            fact = compare_claim(view, operations, path, symbol, trigger)
            if fact.get("status") != "evaluated" or fact["base"] == fact["head"] or _intentional_break(fact):
                continue
            anchors = _anchors(fact, catalog)
            identifier = _advisory_id(path, symbol, trigger, **anchors)
            category = _category(fact)
            states = {side: fact["paths"][side]["receiver_state"] for side in ("base", "head")}
            opposing = {}
            for record_id in row.get("verification_ids", ()):
                decision = decisions.get(record_id)
                if decision is None:
                    continue
                for citation in decision.counter_citations:
                    obs = citation.validate_against(catalog)
                    if view.authenticate(obs, (obs.path,)):
                        opposing[(obs.id, citation.start_line, citation.end_line)] = citation
            advisory = Advisory(
                id=identifier, category=category, path=path, symbol=symbol, trigger=trigger, **anchors,
                mechanism=_MECHANISMS[category], receiver_states=states, previous=fact["base"]["value"],
                current=fact["head"]["value"], previous_kind=fact["base"]["kind"], current_kind=fact["head"]["kind"],
                assumptions=_assumptions(symbol, trigger, states), confidence_limitation=_LIMITATION,
                counterevidence=tuple(opposing.values()), hypothesis_id=row["hypothesis_id"],
            )
            advisory.validate_sources(catalog)
        except (ValueError, KeyError, TypeError, SyntaxError, RecursionError):
            continue
        admitted[advisory.id] = advisory
    return list(admitted.values())
