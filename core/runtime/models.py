"""V4 review runtime models. No LLM decision fields."""

from __future__ import annotations

from core.domain.finding_verification import EvidenceContext

import uuid
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass, field, fields
from typing import Any, Dict, List, Optional

from core.review.advisories import Advisory
from core.review.contract import (
    REVIEW_RESULT_SCHEMA_VERSION,
    SUPPORTED_REVIEW_RESULT_SCHEMA_VERSIONS,
    ReviewCoverage,
    ReviewHealth,
    ReviewTarget,
)
from core.review.finding import ReviewFinding
from core.domain.observations import SourceObservation
from core.domain.finding_verification import CLAIM_FIELDS, FindingVerificationRecord
from core.domain.review_contracts import validate_investigation_evidence
from core.review.requirements import (
    EvidenceRecord,
    IntentSource,
    InvestigationRecord,
    Requirement,
    RequirementAssessment,
    RequirementCoverage,
)
from core.review.timing import TimingRecord
from core.review.trace import PipelineTrace


@dataclass
class Bundle:
    id: str
    paths: List[str] = field(default_factory=list)
    units: List[Any] = field(default_factory=list)
    symbols: List[str] = field(default_factory=list)
    kind: str = "source"
    risk_signals: List[Dict[str, Any]] = field(default_factory=list)
    requirements: List[Dict[str, Any]] = field(default_factory=list)
    change_context: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        units = []
        for u in self.units:
            if hasattr(u, "model_dump"):
                units.append(u.model_dump())
            elif isinstance(u, dict):
                units.append(dict(u))
            else:
                units.append(u)
        return {
            "id": self.id,
            "paths": list(self.paths),
            "units": units,
            "symbols": list(self.symbols),
            "kind": self.kind,
            "risk_signals": [dict(signal) for signal in self.risk_signals],
            "requirements": [dict(requirement) for requirement in self.requirements],
            "change_context": dict(self.change_context),
        }

@dataclass
class Candidate:
    bundle_id: str
    file: str
    symbol: str = ""
    start_line: int = 0
    title: str = ""
    claim: str = ""
    existing_code: str = ""
    invariant: str = ""
    violating_condition: str = ""
    expected: str = ""
    actual: str = ""
    execution_path: List[str] = field(default_factory=list)
    evidence: List[str] = field(default_factory=list)
    counter_evidence: List[str] = field(default_factory=list)
    verify_status: str = "candidate"  # candidate|verified|disproved|uncertain
    severity: str = "medium"
    confidence: float = 0.5
    source: str = "agent"  # agent | rule
    evidence_paths: List[str] = field(default_factory=list)
    kind: str = "defect"  # defect | note
    risk_signals: List[Dict[str, Any]] = field(default_factory=list)
    hypothesis_id: Optional[str] = None
    candidate_id: Optional[str] = None
    evidence_context: EvidenceContext | None = None

    def __post_init__(self):
        if self.evidence_context is not None:
            self.evidence_context = EvidenceContext.model_validate(self.evidence_context)

    def to_dict(self) -> Dict[str, Any]:
        result = asdict(self)
        result['evidence_context'] = self.evidence_context.model_dump(mode='json') if self.evidence_context else None
        return result


@dataclass
class Comment:
    bundle_id: str
    file: str
    symbol: str = ""
    start_line: int = 0
    title: str = ""
    claim: str = ""
    severity: str = "medium"
    source: str = "agent"
    evidence_paths: List[str] = field(default_factory=list)
    line: int = 0
    verification: str = "supported"
    kind: str = "defect"
    tests_run: bool = False
    existing_code: str = ""
    invariant: str = ""
    violating_condition: str = ""
    expected: str = ""
    actual: str = ""
    execution_path: List[str] = field(default_factory=list)
    evidence: List[str] = field(default_factory=list)
    counter_evidence: List[str] = field(default_factory=list)
    verify_status: str = "candidate"
    confidence: float = 0.5

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def comment_from_candidate(cand: Candidate, line: int) -> Comment:
    status = str(getattr(cand, "verify_status", "") or "candidate")
    verification = {
        "verified": "supported",
        "uncertain": "uncertain",
        "disproved": "unsupported",
        "candidate": "uncertain",
    }.get(status, "uncertain")
    return Comment(
        bundle_id=cand.bundle_id,
        file=cand.file,
        symbol=cand.symbol,
        start_line=int(cand.start_line or 0),
        title=cand.title,
        claim=cand.claim,
        severity=cand.severity,
        source=cand.source,
        evidence_paths=list(cand.evidence_paths or cand.evidence or []),
        line=int(line),
        verification=verification,
        kind=str(cand.kind or "defect"),
        existing_code=str(getattr(cand, "existing_code", "") or ""),
        invariant=str(getattr(cand, "invariant", "") or ""),
        violating_condition=str(getattr(cand, "violating_condition", "") or ""),
        expected=str(getattr(cand, "expected", "") or ""),
        actual=str(getattr(cand, "actual", "") or ""),
        execution_path=list(getattr(cand, "execution_path", None) or []),
        evidence=list(getattr(cand, "evidence", None) or []),
        counter_evidence=list(getattr(cand, "counter_evidence", None) or []),
        verify_status=status,
        confidence=float(getattr(cand, "confidence", 0.5) or 0.5),
    )


def _unique_ids(values: Iterable[str], label: str) -> set[str]:
    ids: set[str] = set()
    for value in values:
        if value in ids:
            raise ValueError(f"duplicate {label}: {value}")
        ids.add(value)
    return ids


def _require_known(refs: Iterable[str], known: Iterable[str], label: str) -> None:
    missing = set(refs).difference(known)
    if missing:
        raise ValueError(f"unknown {label}: {', '.join(sorted(missing))}")


@dataclass
class ReviewResult:
    decision: Optional[str] = "COMMENT"
    policy_reason: str = ""
    comments: List[Comment] = field(default_factory=list)
    dropped: List[Dict[str, Any]] = field(default_factory=list)
    bundles: List[Bundle] = field(default_factory=list)
    coverage: Dict[str, Any] = field(default_factory=dict)
    execution: Dict[str, Any] = field(default_factory=dict)

    # ── New canonical fields (Sprint 1) ──────────────────────────────────────
    # findings is the authoritative list; comments is kept for backward compat.
    findings: List["ReviewFinding"] = field(default_factory=list)
    pipeline_trace: Optional[Any] = None
    timing: Optional[Any] = None
    agent_runs: List[Dict[str, Any]] = field(default_factory=list)
    pipeline_health: Dict[str, Any] = field(default_factory=dict)
    schema_version: str = REVIEW_RESULT_SCHEMA_VERSION
    run_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    target: ReviewTarget = field(default_factory=ReviewTarget)
    health: ReviewHealth = field(default_factory=ReviewHealth)
    inspection: ReviewCoverage = field(default_factory=ReviewCoverage)
    policy_reasons: List[str] = field(default_factory=list)
    unresolved: List[Dict[str, Any]] = field(default_factory=list)
    approval_eligible: bool = False
    provenance: Dict[str, Any] = field(default_factory=dict)
    intent_sources: list[IntentSource] = field(default_factory=list)
    requirements: list[Requirement] = field(default_factory=list)
    requirement_assessments: list[RequirementAssessment] = field(default_factory=list)
    investigations: list[InvestigationRecord] = field(default_factory=list)
    evidence: list[EvidenceRecord] = field(default_factory=list)
    source_observations: list[SourceObservation] = field(default_factory=list)
    finding_verifications: list[FindingVerificationRecord] = field(default_factory=list)
    advisories: list[Advisory] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.advisories = [Advisory.model_validate(item) for item in self.advisories]
        if self.schema_version not in SUPPORTED_REVIEW_RESULT_SCHEMA_VERSIONS:
            raise ValueError("unsupported review result schema")
        if self.schema_version != REVIEW_RESULT_SCHEMA_VERSION:
            self.approval_eligible = False
        self._validate_contract_links()

    @property
    def requirement_coverage(self) -> RequirementCoverage:
        counts = Counter(assessment.status for assessment in self.requirement_assessments)
        assessed = counts["verified"] + counts["violated"] + counts["unverified"]
        return RequirementCoverage(
            total=len(self.requirements), verified=counts["verified"], violated=counts["violated"],
            unverified=counts["unverified"],
            not_assessed=len(self.requirements) - assessed - counts["not_applicable"],
            not_applicable=counts["not_applicable"],
        )

    def _validate_contract_links(self) -> None:
        source_ids = _unique_ids((source.id for source in self.intent_sources), "intent source ID")
        requirement_ids = _unique_ids((requirement.id for requirement in self.requirements), "requirement ID")
        claim_refs = _unique_ids(
            [*requirement_ids, *(finding.id for finding in self.findings),
             *(investigation.id for investigation in self.investigations)], "claim ID",
        )
        evidence_ids = _unique_ids((item.id for item in self.evidence), "evidence ID")
        investigation_ids = _unique_ids((item.id for item in self.investigations), "investigation ID")
        evidence = {item.id: item for item in self.evidence}
        _unique_ids((item.id for item in self.source_observations), "observation ID")
        observations = {item.id: SourceObservation.model_validate(item) for item in self.source_observations}
        advisory_ids = _unique_ids((item.id for item in self.advisories), "advisory ID")
        if advisory_ids & claim_refs:
            raise ValueError("advisory identity overlaps a claim identity")
        if self.advisories and self.schema_version != REVIEW_RESULT_SCHEMA_VERSION:
            raise ValueError("historical schema cannot carry qualified advisories")
        for item in self.advisories:
            Advisory.model_validate(item).validate_sources(observations)
        for observation in observations.values():
            expected = self.target.head_sha if observation.revision_side == "head" else (self.target.comparison_base_sha or self.target.base_sha)
            if observation.revision_sha != expected.lower():
                raise ValueError("source observation does not match reviewed revision")
            snapshot_ids = {self.provenance.get("snapshot_id"), self.provenance.get("verification_snapshot_id")} - {None, ""}
            if snapshot_ids and observation.snapshot_id not in snapshot_ids:
                raise ValueError("source observation does not match reviewed snapshot")
        _unique_ids((item.id for item in self.finding_verifications), "finding verification ID")
        if self.schema_version == REVIEW_RESULT_SCHEMA_VERSION:
            _unique_ids((item.candidate_id for item in self.finding_verifications), "candidate verification")
        for verification in self.finding_verifications:
            checked = FindingVerificationRecord.model_validate(verification)
            checked.validate_sources(observations)
            if self.schema_version == REVIEW_RESULT_SCHEMA_VERSION:
                checked.validate_current(observations)
                from core.verification.pure_contract import validate_current_expectation
                validate_current_expectation(checked, observations, self.requirements)
                if (checked.source_rule_id in {'python-constructed-method-contract-v1',
                                               'python-constructor-consumer-contract-v1',
                                               'python-default-consumer-contract-v1',
                                               'python-cross-object-contract-v1'}
                        and any(r.acceptance_criterion != checked.claim.invariant
                                for r in self.requirements if checked.claim.file in r.paths)):
                    raise ValueError("method contract conflicts with an applicable requirement")
                if checked.heuristic_check is not None:
                    expected_diff = (self.provenance.get("input_snapshot") or {}).get("diff_sha256") or self.target.diff_sha256
                    if checked.heuristic_check.diff_sha256 != expected_diff:
                        raise ValueError("heuristic verification differs from reviewed diff")
                if checked.behavior:
                    _require_known(checked.behavior.requirement_refs,requirement_ids,"explicit user requirement")
                    if checked.behavior.expectation_authority == "explicit_requirement" and not all(
                        next(r for r in self.requirements if r.id == ref).acceptance_criterion == checked.claim.invariant
                        for ref in checked.behavior.requirement_refs):
                        raise ValueError("behavior authority does not bind the exact requirement")
            if checked.execution_check is not None:
                from core.review.behavioral_execution import CheckSpec
                spec=CheckSpec.model_validate(checked.execution_check['spec'])
                if spec.review_id!=self.run_id:raise ValueError('execution belongs to another review')
                if spec.expectation_ref is not None:
                    ref=spec.expectation_ref
                    req=next((r for r in self.requirements if r.id==ref.requirement_id and checked.claim.file in r.paths and r.acceptance_criterion==checked.claim.invariant),None)
                    source=next((s for s in self.intent_sources if s.id==ref.source_id and s.content_hash==ref.source_hash and s.authority_level=='authoritative' and ref.requirement_id in s.trusted_for),None)
                    if req is None or source is None or source.id not in req.source_refs:raise ValueError('execution expectation lacks original authority')
            if checked.contract_check is not None:
                contract=checked.contract_check
                if not any(r.id==contract.requirement_id and r.acceptance_criterion==contract.requirement_text for r in self.requirements):
                    raise ValueError("neutral contract verification lacks its explicit user requirement")
            published = [finding for finding in self.findings if self._is_product_finding(finding)
                         and finding.candidate_id == checked.candidate_id]
            if published and checked.verdict != "supported":
                raise ValueError("published finding requires supported final verification")
            # ReviewFinding carries every claim field except symbol. Bind the full
            # serialized behavior rather than accepting another claim at the same path.
            if any(any((tuple(getattr(finding, name)) if name == "execution_path" else getattr(finding, name))
                       != getattr(checked.claim, name) for name in CLAIM_FIELDS if name != "symbol")
                   for finding in published):
                raise ValueError("final verification addresses a different published claim")
        _unique_ids((item.requirement_id for item in self.requirement_assessments), "assessment")

        for requirement in self.requirements:
            _require_known(requirement.source_refs, source_ids, "intent source")
        for item in self.evidence:
            _require_known(item.observation_refs, observations, "source observation")
            for ref in item.observation_refs:
                observation = observations[ref]
                if (observation.status not in {"success", "truncated"}
                        or observation.revision_sha != item.revision_sha
                        or observation.revision_side != item.revision_side
                        or observation.excerpt_sha256 != item.content_hash):
                    raise ValueError("evidence does not match its source observation")
            _require_known((*item.supports_claim_refs, *item.contradicts_claim_refs), claim_refs, "claim")
            if item.revision_sha is not None:
                expected = self.target.head_sha if item.revision_side == "head" else (self.target.comparison_base_sha or self.target.base_sha)
                if item.revision_sha.lower() != expected.lower():
                    raise ValueError(f"evidence {item.id} does not match the reviewed {item.revision_side} revision")

        for assessment in self.requirement_assessments:
            _require_known((assessment.requirement_id,), requirement_ids, "requirement")
            _require_known(assessment.evidence_refs, evidence_ids, "evidence")
            if assessment.status not in {"verified", "violated"}:
                continue
            witnesses = [evidence[ref] for ref in assessment.evidence_refs if evidence[ref].is_head_behavior_evidence]
            if assessment.status == "verified":
                establishing = {claim for item in witnesses for claim in item.supports_claim_refs}
                direction = "supporting"
            else:
                establishing = {claim for item in witnesses for claim in item.contradicts_claim_refs}
                direction = "contradicting"
            if assessment.requirement_id not in establishing:
                raise ValueError(f"requirement {assessment.requirement_id} requires {direction} evidence for HEAD")

        verified = [finding for finding in self.findings if self._is_product_finding(finding)]
        verified_claims = {finding.id for finding in verified}
        verified_hypotheses = {finding.hypothesis_id for finding in verified}
        investigated_claims: set[str] = set()
        for investigation in self.investigations:
            _require_known(investigation.requirement_refs, requirement_ids, "requirement")
            _require_known(investigation.claim_refs, claim_refs, "claim")
            _require_known(investigation.evidence_refs, evidence_ids, "evidence")
            investigated_claims.update(investigation.claim_refs)
            has_verified_finding = (
                investigation.id in verified_hypotheses or bool(verified_claims.intersection(investigation.claim_refs))
            )
            if has_verified_finding and investigation.status != "confirmed":
                raise ValueError(f"a verified finding requires a confirmed investigation: {investigation.id}")
            validate_investigation_evidence(investigation, evidence)

        for finding in self.findings:
            _require_known(finding.evidence_ids, evidence_ids, "evidence")
        for finding in verified:
            typed_investigation = finding.id in investigated_claims or finding.hypothesis_id in investigation_ids
            if (typed_investigation or finding.evidence_ids) and not any(
                evidence[ref].is_head_behavior_evidence and finding.id in evidence[ref].supports_claim_refs
                for ref in finding.evidence_ids
            ):
                raise ValueError(f"verified finding {finding.id} requires supporting evidence for HEAD")
        if self.schema_version == REVIEW_RESULT_SCHEMA_VERSION:
            _unique_ids((finding.candidate_id for finding in verified), "product candidate verification")
            _unique_ids((finding.verification_id for finding in verified), "product finding verification")
            _unique_ids((finding.fingerprint for finding in verified), "product finding fingerprint")
            for finding in verified:
                records = [r for r in self.finding_verifications if r.candidate_id == finding.candidate_id]
                if len(records) != 1 or records[0].verdict != "supported" or records[0].status != "completed":
                    raise ValueError("product finding requires its own supported verification record")
                record = records[0]
                if any(g.required for g in record.evidence_gaps):
                    raise ValueError("current finding cannot promote with required evidence gaps")
                context = record.evidence_context
                if context is None or context.snapshot_id != record.snapshot_id:
                    raise ValueError('current product finding requires snapshot-bound evidence context')
                if not context.origins or not any(o.bundle_id == finding.bundle_id for o in context.origins):
                    raise ValueError('candidate evidence origins do not match bundle')
                for origin in context.origins:
                    known = any(run.get('bundle_id') == origin.bundle_id and (
                        (origin.kind == ('contrast' if run.get('stage_status', {}).get('discovery') == 'PURE_CONTRACT_INTERPRETATION' else 'hypothesis') and any(h.get('id') == origin.origin_id for h in run.get('hypotheses', ()))) or
                        origin.model_dump(mode='json') in run.get('candidate_origins', ())) for run in self.agent_runs)
                    if origin.kind == 'requirement':
                        known = any(run.get('id') == origin.origin_id and run.get('requirement_id') in {r.requirement_id for r in context.requirements}
                                    for run in self.provenance.get('requirement_runs', ()))
                    elif origin.kind == 'rule':
                        known = origin.origin_id == (finding.hypothesis_id or 'rule') and finding.source == 'rule'
                    if not known:
                        raise ValueError('current finding has unknown producer origin')
                for ref in context.sources:
                    if ref.observation_id not in observations or observations[ref.observation_id].snapshot_id != context.snapshot_id:
                        raise ValueError('current finding has dangling source references')
                for path in context.required_paths:
                    if not all(any(o.path == path and o.revision_side == side and o.snapshot_id == context.snapshot_id and o.status in {'success','absent'} for o in observations.values()) for side in ('base','head')):
                        raise ValueError('current finding lacks required source path coverage')
                from core.review.evidence_transport import authenticate_fact_reference
                if any(not authenticate_fact_reference(ref, tuple(observations.values())) for ref in context.facts):
                    raise ValueError('current finding has unauthenticated transported calculation')
                applicable_ids = {r.id for r in self.requirements if finding.file in r.paths}
                if {r.requirement_id for r in context.requirements} != applicable_ids:
                    raise ValueError('current finding omitted applicable original requirements')
                for ref in context.requirements:
                    req = next((r for r in self.requirements if r.id == ref.requirement_id), None)
                    source = next((s for s in self.intent_sources if s.id == ref.source_id), None)
                    if (req is None or source is None or source.content_hash != ref.source_hash or
                        source.authority_level != 'authoritative' or req.id not in source.trusted_for or
                        source.id not in req.source_refs or finding.file not in req.paths):
                        raise ValueError('current finding requirement authority/applicability mismatch')
                if record.assessment is None or record.assessment.disposition != "source_supported":
                    raise ValueError("product finding requires eligible verification disposition")
                if finding.verification_id != record.id or finding.evidence_level != record.evidence_level:
                    raise ValueError("finding verification identity or strength mismatch")
                if record.behavior.hypothesis_refs and record.behavior.hypothesis_refs != (finding.hypothesis_id,):
                    raise ValueError("verification hypothesis origin mismatch")

    @staticmethod
    def _is_product_finding(finding: ReviewFinding) -> bool:
        return finding.kind == "defect" and finding.verification_status == "verified"

    @property
    def product_findings(self) -> List[ReviewFinding]:
        self._validate_contract_links()
        if self.schema_version != REVIEW_RESULT_SCHEMA_VERSION:
            return []
        from dataclasses import replace
        assessments={a['finding_id']:a for a in self.finding_assessments}
        return [replace(finding,blocking=assessments[finding.id]['blocking']) for finding in self.findings if self._is_product_finding(finding)]

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> ReviewResult:
        """Load a canonical or CLI-wrapped v2 result and upgrade it to the current schema."""
        raw = payload.get("result", payload)
        if not isinstance(raw, Mapping) or raw.get("schema_version") not in SUPPORTED_REVIEW_RESULT_SCHEMA_VERSIONS:
            raise ValueError("unsupported review result schema")
        if "decision" not in raw:
            raise ValueError("review result is missing decision")

        data = {item.name: raw[item.name] for item in fields(cls) if item.name in raw}
        data.update(
            schema_version=raw["schema_version"],
            target=ReviewTarget.model_validate(raw.get("target", {})),
            health=ReviewHealth.model_validate(raw.get("health", {})),
            inspection=ReviewCoverage.model_validate(raw.get("inspection", {})),
            comments=[Comment(**item) for item in raw.get("comments", [])],
            bundles=[Bundle(**item) for item in raw.get("bundles", [])],
            findings=[ReviewFinding.from_dict(item) for item in raw.get("findings", [])],
            pipeline_trace=PipelineTrace.from_list(raw["pipeline_trace"]) if raw.get("pipeline_trace") else None,
            timing=TimingRecord.from_dict(raw["timing"]) if raw.get("timing") else None,
            intent_sources=[IntentSource.model_validate(item) for item in raw.get("intent_sources", [])],
            requirements=[Requirement.model_validate(item) for item in raw.get("requirements", [])],
            requirement_assessments=[
                RequirementAssessment.model_validate(item) for item in raw.get("requirement_assessments", [])
            ],
            investigations=[InvestigationRecord.model_validate(item) for item in raw.get("investigations", [])],
            evidence=[EvidenceRecord.model_validate(item) for item in raw.get("evidence", [])],
            source_observations=[SourceObservation.model_validate(item) for item in raw.get("source_observations", [])],
            finding_verifications=[FindingVerificationRecord.model_validate(item) for item in raw.get("finding_verifications", [])],
        )
        result = cls(**data)
        if "requirement_coverage" in raw:
            expected = result.requirement_coverage.model_dump()
            recorded = raw["requirement_coverage"]
            if not isinstance(recorded, Mapping) or any(
                key not in expected or expected[key] != value for key, value in recorded.items()
            ) or not all(key in recorded for key in ("total", "verified", "violated", "unverified", "not_assessed")):
                raise ValueError("requirement_coverage does not match the recorded assessments")
        return result

    @property
    def finding_assessments(self):
        from core.review.contract import finding_assessment
        records={r.id:r for r in self.finding_verifications}
        return [finding_assessment(f,records.get(f.verification_id),self.source_observations) for f in self.findings]

    @property
    def policy_outcome(self):
        from core.review.contract import evaluate_policy
        from core.review.admission import touches_persistence,touches_synchronization
        units=[u for b in self.bundles for u in b.units]
        flags=self.provenance.get('policy_inputs',{})
        return evaluate_policy(health=self.health,coverage=self.inspection,findings=self.findings,
            unresolved=self.unresolved,execution=self.execution,verification_records=self.finding_verifications,
            source_observations=self.source_observations,classification=flags.get('classification',''),
            persistence_changed=bool(flags.get('persistence_changed')) or any(touches_persistence(u) for u in units),
            synchronization_changed=bool(flags.get('synchronization_changed')) or any(touches_synchronization(u) for u in units))

    def to_dict(self) -> Dict[str, Any]:
        trace = self.pipeline_trace
        timing = self.timing
        return {
            "policy":self.policy_outcome.model_dump(),
            "finding_assessments":self.finding_assessments,
            "schema_version": self.schema_version,
            "run_id": self.run_id,
            "target": self.target.model_dump(),
            "health": self.health.model_dump(),
            "inspection": {**self.inspection.model_dump(), "ratio": self.inspection.inspection_ratio},
            "policy_reasons": list(self.policy_reasons),
            "unresolved": list(self.unresolved),
            "approval_eligible": self.approval_eligible,
            "provenance": dict(self.provenance),
            "product_findings": [f.to_dict() for f in self.product_findings],
            "advisories": [item.model_dump(mode='json') for item in self.advisories],
            "decision": self.decision,
            "policy_reason": self.policy_reason,
            "comments": [c.to_dict() for c in self.comments],
            "dropped": list(self.dropped),
            "bundles": [b.to_dict() for b in self.bundles],
            "coverage": dict(self.coverage or {}),
            "execution": dict(self.execution or {}),
            "findings": [{**f.to_dict(),"blocking":next(a["blocking"] for a in self.finding_assessments if a["finding_id"]==f.id)} for f in self.findings] if self.findings else [],
            "pipeline_trace": trace.to_list() if trace is not None and hasattr(trace, "to_list") else [],
            "timing": timing.to_dict() if timing is not None and hasattr(timing, "to_dict") else {},
            "agent_runs": list(self.agent_runs),
            "pipeline_health": dict(self.pipeline_health),
            "intent_sources": [source.model_dump(mode="json") for source in self.intent_sources],
            "requirements": [requirement.model_dump(mode="json") for requirement in self.requirements],
            "requirement_assessments": [
                assessment.model_dump(mode="json") for assessment in self.requirement_assessments
            ],
            "investigations": [item.model_dump(mode="json") for item in self.investigations],
            "evidence": [item.model_dump(mode="json") for item in self.evidence],
            "source_observations": [item.model_dump(mode="json") for item in self.source_observations],
            "finding_verifications": [item.model_dump(mode="json") for item in self.finding_verifications],
            "requirement_coverage": self.requirement_coverage.model_dump(mode="json"),
        }
