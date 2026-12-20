"""Versioned product contract and deterministic release policy.

These records describe observed work, not model confidence. They contain no
credentials, network operations, or repository execution.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


REVIEW_RESULT_SCHEMA_VERSION = "2.6"
SUPPORTED_REVIEW_RESULT_SCHEMA_VERSIONS = ("2.0", "2.1", "2.2", "2.3", "2.4", "2.5", REVIEW_RESULT_SCHEMA_VERSION)


class ReviewTarget(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    repo: str = ""
    number: int = Field(default=0, ge=0)
    base_sha: str = ""
    head_sha: str = ""
    diff_sha256: str = ""
    comparison_base_sha: str = ""


class StageOutcome(BaseModel):
    stage: str
    status: Literal["succeeded", "degraded", "failed", "skipped", "timed_out"]
    code: str = ""
    detail: str = ""
    retryable: bool = False


class UnitAssessment(BaseModel):
    unit_id: str
    path: str
    status: Literal["inspected", "omitted", "unknown"] = "unknown"
    behavioral_delta: str = ""
    hypothesis_outcome: str = ""
    evidence_refs: list[str] = Field(default_factory=list)
    reason: str = ""
    original_chars: int | None = None
    captured_chars: int | None = None
    excerpt_truncated: bool = False

    @model_validator(mode="after")
    def inspection_requires_evidence(self) -> "UnitAssessment":
        if self.status == "inspected" and not (
            self.behavioral_delta.strip() and self.hypothesis_outcome.strip() and self.evidence_refs
        ):
            raise ValueError("inspection requires delta, hypothesis outcome, and evidence references")
        return self


class ReviewHealth(BaseModel):
    status: Literal["completed", "partial", "failed", "skipped"] = "partial"
    stages: list[StageOutcome] = Field(default_factory=list)


class ReviewCoverage(BaseModel):
    eligible: int = Field(default=0, ge=0)
    packed: int = Field(default=0, ge=0)
    inspected: int = Field(default=0, ge=0)
    assessments: list[UnitAssessment] = Field(default_factory=list)
    excluded_by_kind: dict[str, int] = Field(default_factory=dict)

    @model_validator(mode="after")
    def valid_counts(self) -> "ReviewCoverage":
        if not 0 <= self.inspected <= self.packed <= self.eligible:
            raise ValueError("coverage must satisfy inspected <= packed <= eligible")
        if len({a.unit_id for a in self.assessments}) != len(self.assessments):
            raise ValueError("duplicate unit assessment")
        return self

    @property
    def inspection_ratio(self) -> float | None:
        return self.inspected / self.eligible if self.eligible else None


class PolicyOutcome(BaseModel):
    decision: Literal["MERGE", "COMMENT", "REQUEST_CHANGES"] | None
    reasons: list[str]
    approval_eligible: bool = False
    review_disposition: Literal['BLOCK','NEEDS_REVIEW','INCONCLUSIVE','NO_BLOCKERS_FOUND'] = 'NEEDS_REVIEW'

    @property
    def exit_code(self):
        return {'NO_BLOCKERS_FOUND':0,'BLOCK':1,'NEEDS_REVIEW':2,'INCONCLUSIVE':3}[self.review_disposition]


def finding_assessment(finding, record=None, observations=()):
    """Derived policy projection, never another evidence store or model verdict.

    Only independently checked introduced static/executed defects of at least
    high or critical severity block. Model-interpreted expectations remain source support.
    Callers retain responsibility for authenticating inputs against Git.
    """
    row=dict(finding_id=finding.id,candidate_id=finding.candidate_id,hypothesis_id=finding.hypothesis_id,
        verification_id=finding.verification_id,disposition='UNVERIFIED',attribution='UNKNOWN',
        verification_method='unavailable',evidence_level='unknown',requirement_refs=[],
        expectation_authority='unknown',blocking=False,reason='canonical_verification_unavailable')
    if record is None:return row
    row.update(verification_method=record.verification_method,evidence_level=record.evidence_level)
    try:
        obs={o.id:o for o in observations}
        record.validate_current(obs)
        if record.candidate_id!=finding.candidate_id or record.id!=finding.verification_id or record.claim is None:
            raise ValueError('finding_verification_identity_mismatch')
        from core.domain.finding_verification import CLAIM_FIELDS
        if any((tuple(getattr(finding,k)) if k=='execution_path' else getattr(finding,k))!=getattr(record.claim,k) for k in CLAIM_FIELDS if k!='symbol'):
            raise ValueError('finding_claim_mismatch')
        if record.evidence_context is None or record.evidence_context.snapshot_id!=record.snapshot_id:
            raise ValueError('snapshot_context_unavailable')
        if any(ref not in obs or obs[ref].snapshot_id!=record.snapshot_id for ref in record.observation_refs):
            raise ValueError('observation_snapshot_mismatch')
        if record.behavior and record.behavior.hypothesis_refs and record.behavior.hypothesis_refs!=(finding.hypothesis_id,):
            raise ValueError('hypothesis_mismatch')
    except (ValueError,TypeError,KeyError) as exc:
        row['reason']='invalid_canonical_verification: '+str(exc)[:180]
        return row
    if record.behavior:
        row.update(requirement_refs=list(record.behavior.requirement_refs),expectation_authority=record.behavior.expectation_authority)
    if record.status!='completed' or record.verdict=='unresolved' or any(g.required for g in record.evidence_gaps):
        row.update(disposition='DEFERRED' if record.status=='budget_exhausted' else 'UNRESOLVED',reason=record.reason)
        return row
    if record.verdict=='refuted':
        row.update(disposition='REFUTED',reason=record.reason)
    else:
        row.update(disposition='SOURCE_SUPPORTED',reason='source_support_is_not_independent_confirmation')
    if record.verification_method=='source_rule' and not record.evidence_context.requirements:
        row.update(disposition='STATIC_CONFIRMED' if record.verdict=='supported' else 'REFUTED',
            attribution='INTRODUCED' if record.verdict=='supported' else 'PRE_EXISTING' if record.decision.refutation_basis=='preexisting_failure' else 'UNKNOWN',expectation_authority='bounded_rule_contract',reason='replayed_bounded_source_rule')
    elif record.verification_method=='isolated_execution':
        classification=record.execution_check['classification']
        row.update(disposition='RUNTIME_CONFIRMED' if record.verdict=='supported' else 'REFUTED',
            attribution={'introduced_failure':'INTRODUCED','preexisting_failure':'PRE_EXISTING','intentional_repair':'INTENDED_CHANGE'}.get(classification,'UNKNOWN'),
            reason='scoped_execution_'+classification)
    elif record.decision and record.decision.refutation_basis=='preexisting_failure':
        row['attribution']='PRE_EXISTING'
    row['blocking']=(finding.kind=='defect' and finding.verification_status=='verified' and
        record.verdict=='supported' and row['attribution']=='INTRODUCED' and row['disposition'] in {'STATIC_CONFIRMED','RUNTIME_CONFIRMED'} and
        finding.severity.lower() in {'high','critical'})
    if row['blocking']:row['reason']='independently_established_introduced_blocker'
    return row


def evaluate_policy(*, health: ReviewHealth, coverage: ReviewCoverage,
                    findings: list, unresolved: list[dict], execution: dict,
                    classification: str = "", persistence_changed: bool = False,
                    synchronization_changed: bool = False, verification_records=(), source_observations=()) -> PolicyOutcome:
    """Single v4 verdict function. A failed analysis has no code verdict."""
    reasons: list[str] = []
    verification_records=tuple(verification_records)
    source_observations=tuple(source_observations)
    records={r.id:r for r in verification_records}
    invalid_identities=(len(records)!=len(verification_records) or len({r.candidate_id for r in verification_records})!=len(verification_records))
    if invalid_identities:records={}
    assessments=[finding_assessment(f,records.get(f.verification_id),source_observations) for f in findings]
    record_gaps=['ambiguous_verification_identity'] if invalid_identities else []
    represented={f.candidate_id for f in findings}
    for record in verification_records:
        try:
            record.validate_current({o.id:o for o in source_observations})
            if record.status!='completed' or record.verdict=='unresolved' or any(g.required for g in record.evidence_gaps) or (record.verdict=='supported' and record.candidate_id not in represented):record_gaps.append(record.id)
        except (ValueError,TypeError,KeyError):record_gaps.append(record.id)
    blockers=[f for f,a in zip(findings,assessments) if a['blocking']]
    verified=[f for f,a in zip(findings,assessments) if f.verification_status=='verified' and a['disposition'] in {'SOURCE_SUPPORTED','STATIC_CONFIRMED','RUNTIME_CONFIRMED'}]
    if blockers:reasons.append('verified_blocker')
    if health.status in {'failed','skipped'}:
        reasons.append('analysis_'+health.status)
        if not blockers:return PolicyOutcome(decision=None,reasons=reasons,review_disposition='INCONCLUSIVE')
    if health.status != "completed":
        reasons.append("partial_analysis")
    if classification == "lockfile-only":
        reasons.append("lockfile_only")
    if coverage.eligible == 0:
        reasons.append("no_eligible_units")
    elif coverage.inspected != coverage.eligible:
        reasons.append("insufficient_inspection")
    if unresolved or record_gaps or any(f.verification_status in {"candidate", "uncertain"} for f in findings) or any(a["disposition"] in {"UNVERIFIED","UNRESOLVED","DEFERRED"} for a in assessments):
        reasons.append("unresolved_hypotheses")
    slices = [execution, *[x for x in (execution.get("python"), execution.get("js")) if isinstance(x, dict)]]
    failed_execution = any((x.get("failed") or 0) > 0 or
                           (not x.get("skipped", True) and x.get("exit_code") not in (None, 0)) for x in slices)
    inconclusive_execution = any(not x.get("skipped",True) and x.get("exit_code") is None for x in slices) or any(x.get("skip_reason") not in (None, "", "flag_off", "lockfile-only", "no_test_targets")
                                 for x in slices)
    failed_verification=any(r.status in {'provider_error','internal_error'} for r in verification_records)
    if failed_verification:reasons.append('verification_failed')
    inconclusive_execution=inconclusive_execution or any(r.verification_method=='isolated_execution' and (r.status!='completed' or r.verdict=='unresolved') for r in verification_records)
    if failed_execution or inconclusive_execution:
        reasons.append("execution_unattributed" if failed_execution else "execution_inconclusive")
    if persistence_changed:
        reasons.append("persistence_change_requires_review")
    if synchronization_changed:
        reasons.append("synchronization_change_requires_review")
    if blockers:
        return PolicyOutcome(decision="REQUEST_CHANGES", reasons=reasons,review_disposition="BLOCK")
    if reasons:
        return PolicyOutcome(decision="COMMENT", reasons=reasons,review_disposition="INCONCLUSIVE" if failed_execution or inconclusive_execution or failed_verification else "NEEDS_REVIEW")
    if verified:
        return PolicyOutcome(decision="COMMENT", reasons=["verified_nonblocking"],review_disposition="NEEDS_REVIEW")
    return PolicyOutcome(decision="MERGE", reasons=["complete_no_findings"], approval_eligible=True,review_disposition="NO_BLOCKERS_FOUND")
