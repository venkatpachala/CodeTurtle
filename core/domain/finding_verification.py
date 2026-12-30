"""Inspectable finding decisions; source grounding is distinct from semantic truth."""
from __future__ import annotations

from typing import Annotated, Literal
import hashlib
import json

from pydantic import Field, JsonValue, StringConstraints, model_validator

from core.domain.observations import SourceCitation, SourceObservation
from core.domain.review_contracts import ContentHash, DomainRecord, NonBlank, Refs

CLAIM_FIELDS = ("file", "symbol", "claim", "existing_code", "invariant", "violating_condition", "expected", "actual", "execution_path")

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)]
Value = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class OriginReference(DomainRecord):
    snapshot_id: ContentHash
    bundle_id: NonBlank
    origin_id: NonBlank
    kind: Literal["hypothesis", "requirement", "rule", "contrast"]


class RequirementReference(DomainRecord):
    snapshot_id: ContentHash
    requirement_id: NonBlank
    source_id: NonBlank
    source_hash: ContentHash


class SourceReference(DomainRecord):
    snapshot_id: ContentHash
    observation_id: NonBlank
    required: bool = True

    @classmethod
    def from_observation(cls, observation: SourceObservation):
        return cls(snapshot_id=observation.snapshot_id, observation_id=observation.id)


class FactReference(DomainRecord):
    snapshot_id: ContentHash
    path: NonBlank
    base_sha256: ContentHash
    head_sha256: ContentHash
    fact_id: NonBlank
    fact_sha256: ContentHash


class EvidenceGap(DomainRecord):
    status: Literal['not_provided', 'unavailable', 'unsupported', 'incomplete', 'conflict']
    cause: NonBlank
    reference: str = ''
    required: bool = True


class EvidenceContext(DomainRecord):
    """Backend-owned references, never a model verdict or a second evidence store."""
    snapshot_id: ContentHash
    required_paths: tuple[NonBlank, ...] = Field(default=(), max_length=32)
    requirements: tuple[RequirementReference, ...] = Field(default=(), max_length=32)
    sources: tuple[SourceReference, ...] = Field(default=(), max_length=96)
    facts: tuple[FactReference, ...] = Field(default=(), max_length=16)
    origins: tuple[OriginReference, ...] = Field(default=(), max_length=32)

    @model_validator(mode="after")
    def scoped_unique_references(self):
        for group in (self.requirements, self.sources, self.facts, self.origins):
            if any(ref.snapshot_id != self.snapshot_id for ref in group):
                raise ValueError("foreign snapshot reference")
            identities = [ref.model_dump_json() for ref in group]
            if len(identities) != len(set(identities)):
                raise ValueError("duplicate evidence reference")
        return self


class Outcome(DomainRecord):
    kind: Literal["literal", "return_value", "raises", "side_effect", "unknown"]
    property: Value
    value: Annotated[str, StringConstraints(max_length=120)]

    @property
    def identity(self):
        return self.kind, self.property, self.value

    def describe(self):
        return f"{self.kind} {self.property}={self.value}"


class BehavioralClaim(DomainRecord):
    raw_trigger: str
    raw_expected: str
    raw_actual: str
    trigger_kind: Literal["direct_invocation", "predicate", "description", "unknown"] = "unknown"
    symbol: str = ""
    inputs_json: str | None = Field(default=None, max_length=8000)
    expected: Outcome | None = None
    actual: Outcome | None = None
    actual_basis: Literal["alleged", "bounded_calculation", "unknown"] = "unknown"
    requirement_refs: Refs = ()
    hypothesis_refs: Refs = ()
    expectation_authority: Literal["explicit_requirement", "source_inference", "unknown"] = "unknown"

    @model_validator(mode="after")
    def concrete_inputs(self):
        if self.inputs_json is not None:
            data = json.loads(self.inputs_json, parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite input")))
            if not isinstance(data, dict) or self.trigger_kind != "direct_invocation" or not self.symbol:
                raise ValueError("structured inputs require a direct invocation and symbol")
            if json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False) != self.inputs_json:
                raise ValueError("inputs must use canonical JSON")
        if self.trigger_kind == "direct_invocation" and self.inputs_json is None:
            raise ValueError("direct invocation requires independently structured inputs")
        if self.expectation_authority == "explicit_requirement" and not self.requirement_refs:
            raise ValueError("explicit expectation requires requirement provenance")
        if self.actual_basis == "bounded_calculation" and self.actual is None:
            raise ValueError("calculated behavior requires a typed outcome")
        return self

    @classmethod
    def from_claim(cls, claim, *, hypothesis_id=None):
        return cls(raw_trigger=claim.violating_condition, raw_expected=claim.expected, raw_actual=claim.actual,
                   symbol=claim.symbol, hypothesis_refs=(hypothesis_id,) if hypothesis_id else ())


class DispositionAssessment(DomainRecord):
    work_status: Literal["not_reached", "completed", "failed", "deferred", "unknown"] = "unknown"
    reported_conclusion: str | None = Field(default=None, max_length=100)
    protocol_status: Literal["not_checked", "valid", "parse_invalid", "schema_invalid", "relational_invalid", "unknown"] = "not_checked"
    evidence_status: Literal["not_checked", "valid", "invalid", "incomplete", "unknown"] = "not_checked"
    semantic_check: Literal["not_established", "bounded_supported", "bounded_refuted", "executed_scoped", "unknown"] = "not_established"
    disposition: Literal["suspected", "source_supported", "refuted", "unresolved", "invalid", "deferred", "not_reached", "unknown"] = "unknown"
    reason_category: Literal["parse", "schema", "relational", "citation", "snapshot", "claim", "context", "budget", "provider", "internal", "unsupported", "legacy", "unknown"] = "unknown"
    reason_code: str = ""

    @model_validator(mode="after")
    def coherent(self):
        if self.disposition in {"source_supported", "refuted"} and (
            self.work_status != "completed" or self.protocol_status != "valid" or self.evidence_status != "valid"
        ):
            raise ValueError("conclusive disposition requires completed valid protocol and evidence")
        if self.work_status in {"deferred", "not_reached"} and self.disposition != self.work_status:
            raise ValueError("deferred/not-reached work cannot be conclusive")
        if self.work_status == "failed" and self.disposition not in {"invalid", "unresolved"}:
            raise ValueError("failed work cannot be conclusive")
        if self.semantic_check.startswith("bounded_") and self.evidence_status != "valid":
            raise ValueError("bounded semantic result requires checked evidence")
        return self


def disposition_for(status, verdict="unresolved", *, reported=None, protocol="not_checked", evidence="not_checked", category="unknown", code=""):
    work = "completed" if status == "completed" else "deferred" if status == "budget_exhausted" else "failed"
    final = ("source_supported" if verdict == "supported" else "refuted" if verdict == "refuted" else "unresolved") if work == "completed" else "deferred" if work == "deferred" else "invalid" if status in {"invalid_response", "invalid_claim"} else "unresolved"
    return DispositionAssessment(work_status=work, reported_conclusion=reported, protocol_status=protocol,
        evidence_status=evidence, disposition=final, reason_category=category, reason_code=code or status)


def response_conclusion(raw):
    # Diagnostic extraction only. Never treats a parsed value as a valid decision.
    try:
        from core.agent.parse import parse_agent_document
        value = parse_agent_document(raw)
        if isinstance(value, dict):
            item = value.get("verdict", value.get("conclusion", value.get("outcome")))
            return item[:100] if isinstance(item, str) else None
    except (ValueError, TypeError):
        pass
    return None


class FindingClaim(DomainRecord):
    file: NonBlank
    symbol: str
    claim: str
    # Operation text is exact source evidence. Trimming indentation changes the
    # signed claim and breaks publication/serialization identity checks.
    existing_code: str = Field(min_length=1)
    invariant: NonBlank
    violating_condition: NonBlank
    expected: str
    actual: str
    execution_path: tuple[str, ...]

    @model_validator(mode="after")
    def nonblank_operation(self):
        if not self.existing_code.strip():
            raise ValueError("operation source cannot be blank")
        return self

    @property
    def fingerprint(self) -> str:
        return hashlib.sha256(json.dumps(self.model_dump(mode="json"), sort_keys=True).encode()).hexdigest()


class FindingDecision(DomainRecord):
    verdict: Literal["supported", "refuted", "unresolved"]
    checked_trigger: NonBlank
    rationale: NonBlank
    path_analysis: NonBlank
    supporting_citations: tuple[SourceCitation, ...] = Field(max_length=8)
    counter_citations: tuple[SourceCitation, ...] = Field(max_length=8)
    missing_evidence: tuple[NonBlank, ...] = Field(max_length=12)
    refutation_basis: Literal["none", "head_guard", "unreachable_trigger", "equivalent_behavior", "preexisting_failure", "scoped_execution"] = "none"

    @model_validator(mode="after")
    def conclusive_requires_evidence(self) -> FindingDecision:
        if self.verdict != "unresolved" and self.missing_evidence:
            raise ValueError("missing evidence requires unresolved verdict")
        if self.verdict == "supported" and not self.supporting_citations:
            raise ValueError("support requires source citations")
        if self.verdict == "refuted" and (not self.counter_citations or self.refutation_basis == "none"):
            raise ValueError("refutation requires counterevidence and an explicit basis")
        return self


class VerificationAttempt(DomainRecord):
    prompt_sha256: ContentHash
    response: str | None = Field(max_length=16_000)
    attempt: int = Field(ge=1, le=2)
    stage: str = "legacy_unknown"
    assessment: DispositionAssessment | None = None
    response_sha256: ContentHash | None = None
    response_characters: int | None = Field(default=None, ge=0)
    retained_sha256: ContentHash | None = None
    response_clipped: bool = False

    @classmethod
    def capture(cls, prompt, response, attempt, stage, assessment):
        return cls(prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest(), response=response[:16000] if response is not None else None,
            attempt=attempt, stage=stage, assessment=assessment,
            response_sha256=hashlib.sha256(response.encode()).hexdigest() if response is not None else None,
            response_characters=len(response) if response is not None else None,
            retained_sha256=hashlib.sha256(response[:16000].encode()).hexdigest() if response is not None else None,
            response_clipped=response is not None and len(response)>16000)

    @model_validator(mode="after")
    def check_capture(self):
        if self.assessment is not None and self.stage != "legacy_unknown":
            if self.response is not None and any(x is None for x in (self.response_sha256,self.response_characters,self.retained_sha256)):
                raise ValueError("current response requires complete capture metadata")
            provider_failure = self.assessment.work_status == "failed" and self.assessment.reason_category == "provider"
            budget_deferral = (self.assessment.work_status == "deferred" and
                self.assessment.disposition == "deferred" and self.assessment.reason_category == "budget")
            if self.response is None and (self.response_clipped or not (provider_failure or budget_deferral)):
                raise ValueError("absent response requires an actual provider failure or budget deferral")
        if self.response is not None and self.retained_sha256 is not None:
            if hashlib.sha256(self.response.encode()).hexdigest() != self.retained_sha256:
                raise ValueError("retained response hash mismatch")
            if self.response_characters is None or self.response_characters < len(self.response):
                raise ValueError("invalid response length")
            if self.response_clipped != (self.response_characters > len(self.response)):
                raise ValueError("response clipping disagrees with recorded lengths")
            if not self.response_clipped and self.response_sha256 != self.retained_sha256:
                raise ValueError("full response hash mismatch")
        if self.response is None and any(x is not None for x in (self.response_sha256,self.response_characters,self.retained_sha256)):
            raise ValueError("absent response cannot have usage or hashes")
        return self


class SourceHeuristicCheck(DomainRecord):
    predicate: Literal["removed_zero_guard", "config_lookup", "duplicate_override", "external_cli"]
    version: Literal["1"] = "1"
    candidate_json: str = Field(max_length=64000)
    diff_text: str = Field(max_length=512000)
    diff_sha256: ContentHash

    def replay(self, claim):
        if self.predicate in {"duplicate_override","external_cli"}:
            raise ValueError("source heuristic signal origin has no authenticated contract")
        from core.runtime.models import Candidate
        from core.runtime.verify_loop import source_proves_config_regression, source_proves_duplicate_override, source_proves_external_cli_contract
        from core.rules.python_contracts import proves_removed_zero_guard
        from core.verification.diff_index import build_diff_index
        candidate = Candidate(**json.loads(self.candidate_json))
        if FindingClaim(**{k:getattr(candidate,k) for k in CLAIM_FIELDS}) != claim:
            raise ValueError("heuristic check addresses another claim")
        if hashlib.sha256(self.diff_text.encode()).hexdigest() != self.diff_sha256:
            raise ValueError("heuristic diff integrity mismatch")
        index = build_diff_index(self.diff_text)
        checks = {"removed_zero_guard": lambda: proves_removed_zero_guard(candidate,index),
                  "config_lookup": lambda: source_proves_config_regression(candidate,index),
                  "duplicate_override": lambda: source_proves_duplicate_override(candidate),
                  "external_cli": lambda: source_proves_external_cli_contract(candidate)}
        if not checks[self.predicate]():
            raise ValueError("source heuristic cannot be replayed")


class PureContractCheck(DomainRecord):
    requirement_id: NonBlank
    requirement_text: NonBlank
    required_value: str
    inputs: dict[str, JsonValue]
    selected_option: Literal["option_1", "option_2"]
    options: dict[str, str]

    @model_validator(mode="after")
    def binds_choice(self):
        if set(self.options)!={"option_1","option_2"} or self.options[self.selected_option]!=self.required_value:
            raise ValueError("contract choice does not select its recorded required value")
        return self


class FindingVerificationRecord(DomainRecord):
    id: NonBlank
    candidate_id: NonBlank
    candidate_fingerprint: ContentHash | None
    claim: FindingClaim | None
    snapshot_id: ContentHash | None = None
    verdict: Literal["supported", "refuted", "unresolved"] = "unresolved"
    status: Literal["completed", "invalid_response", "invalid_claim", "provider_error", "internal_error", "budget_exhausted", "context_unavailable"]
    reason: NonBlank
    observation_refs: Refs = ()
    decision: FindingDecision | None = None
    attempts: tuple[VerificationAttempt, ...] = ()
    hints: tuple[str, ...] = ()
    prompt_version: NonBlank
    verification_method: Literal["model", "source_rule", "source_heuristic", "isolated_execution"] = "model"
    source_rule_id: str = ""
    contract_check: PureContractCheck | None = None
    execution_check: dict[str, JsonValue] | None = None
    behavior: BehavioralClaim | None = None
    assessment: DispositionAssessment | None = None
    raw_claim_sha256: ContentHash | None = None
    raw_claim_encoding: Literal["json", "unsupported_types"] = "json"
    heuristic_check: SourceHeuristicCheck | None = None
    evidence_context: EvidenceContext | None = None
    evidence_gaps: tuple[EvidenceGap, ...] = Field(default=(), max_length=256)
    heuristic_id: Literal["removed_zero_guard", "config_lookup", "duplicate_override", "external_cli"] | None = None

    @model_validator(mode="after")
    def validate_outcome(self) -> FindingVerificationRecord:
        if self.verification_method=='isolated_execution':
            if self.execution_check is None or self.attempts or self.contract_check or self.heuristic_check or self.source_rule_id:
                raise ValueError('isolated execution requires its own receipt, never model/rule provenance')
            if self.execution_check.get('classification') in ('unavailable','deferred','inconclusive') and (self.verdict!='unresolved' or self.decision is not None):raise ValueError('incomplete execution cannot be conclusive')
            if self.verdict!='unresolved' and self.execution_check.get('verdict')!=self.verdict:raise ValueError('execution disposition mismatch')
        elif self.execution_check is not None:raise ValueError('execution receipt requires executable method')
        if self.assessment:
            if self.assessment.semantic_check=='executed_scoped' and self.verification_method!='isolated_execution':raise ValueError('execution status requires an executable method')
            expected_work = "completed" if self.status == "completed" else "deferred" if self.status == "budget_exhausted" else "failed"
            expected_final = "source_supported" if self.verdict == "supported" else "refuted" if self.verdict == "refuted" else "unresolved" if self.status == "completed" or self.status in {"provider_error","internal_error","context_unavailable"} else "deferred" if self.status == "budget_exhausted" else "invalid"
            if self.assessment.work_status != expected_work or self.assessment.disposition != expected_final:
                raise ValueError("verification status and disposition disagree")
            if self.assessment.semantic_check.startswith("bounded_"):
                expected = {"supported":"bounded_supported","refuted":"bounded_refuted"}.get(self.verdict)
                if self.verification_method != "source_rule" or self.status != "completed" or self.assessment.semantic_check != expected:
                    raise ValueError("bounded semantic result requires its completed direction-consistent source rule")
            if self.decision is not None and self.verification_method == "model":
                if not self.attempts or self.attempts[-1].assessment is None:
                    raise ValueError("current model decision requires its typed attempt")
                last = self.attempts[-1].assessment
                if last.work_status != "completed" or last.protocol_status != "valid":
                    raise ValueError("model decision cannot follow invalid or deferred attempt")
                if self.contract_check is None and (last.evidence_status != "valid" or last.disposition != self.assessment.disposition):
                    raise ValueError("final model decision disagrees with attempt evidence or disposition")
        if self.claim is None:
            if self.status != "invalid_claim" or self.candidate_fingerprint is not None or not self.raw_claim_sha256 or self.verdict != "unresolved" or self.decision or self.heuristic_check or self.contract_check or self.attempts or self.behavior or self.verification_method == "source_rule" or self.source_rule_id:
                raise ValueError("invalid claim cannot carry conclusive verification")
            return self
        if self.behavior and (self.behavior.raw_trigger,self.behavior.raw_expected,self.behavior.raw_actual) != (self.claim.violating_condition,self.claim.expected,self.claim.actual):
            raise ValueError("behavior does not bind the original claim")
        if self.verification_method == "source_heuristic":
            if self.heuristic_id is None or self.decision or self.attempts or self.source_rule_id or self.contract_check:
                raise ValueError("source heuristic requires its actual method payload without model decisions")
            if self.verdict == "supported" and (self.status != "completed" or self.heuristic_check is None or self.heuristic_check.predicate != self.heuristic_id):
                raise ValueError("supported heuristic requires authenticated method inputs")
        elif self.heuristic_check is not None:
            raise ValueError("heuristic payload requires heuristic method")
        if self.verification_method == "source_rule":
            if not self.source_rule_id or self.attempts or self.status != "completed" or self.verdict == "unresolved":
                raise ValueError("source-rule verification requires a conclusive completed result without model attempts")
        elif self.source_rule_id:
            raise ValueError("model verification cannot claim a source rule")
        if self.candidate_fingerprint != self.claim.fingerprint:
            raise ValueError("verification claim fingerprint mismatch")
        if self.decision and self.decision.checked_trigger != self.claim.violating_condition:
            raise ValueError("verification decision addresses another trigger")
        if self.decision and (self.status != "completed" or self.verdict != self.decision.verdict):
            raise ValueError("verification decision and recorded outcome disagree")
        if self.verdict != "unresolved" and (
            self.status != "completed" or (self.verification_method != "source_heuristic" and (self.decision is None or self.decision.verdict != self.verdict))
            or self.snapshot_id is None or not self.observation_refs
        ):
            raise ValueError("conclusive finding verdict requires completed grounded decision")
        if self.assessment:
            expected = "source_supported" if self.verdict == "supported" else "refuted" if self.verdict == "refuted" else None
            if expected and self.assessment.disposition != expected:
                raise ValueError("final disposition disagrees with verification verdict")
            if self.status != "completed" and self.assessment.disposition in {"source_supported","refuted"}:
                raise ValueError("incomplete verification cannot be conclusive")
            if self.assessment.semantic_check.startswith("bounded_") and self.verification_method != "source_rule":
                raise ValueError("model or heuristic opinion cannot claim bounded semantic proof")
        return self

    @property
    def evidence_level(self):
        if self.assessment is None:
            return "legacy_unknown"
        if self.verification_method=='isolated_execution':return 'scoped_execution_with_authorized_expectation' if self.verdict!='unresolved' else 'scoped_execution_unresolved'
        return "bounded_source_rule" if self.verification_method == "source_rule" else "source_heuristic" if self.verification_method == "source_heuristic" else "bounded_transition_model_contract" if self.contract_check else "source_supported"

    def validate_current(self, observations):
        type(self).model_validate(self)
        if self.assessment is None or (self.claim is not None and self.behavior is None):
            raise ValueError("current verification requires explicit behavior and disposition")
        for attempt in self.attempts:
            VerificationAttempt.model_validate(attempt)
            if attempt.assessment is None or attempt.stage == "legacy_unknown":
                raise ValueError("current verification requires typed actual attempts")
        if self.verification_method == "model" and self.decision is not None:
            if not self.attempts or self.attempts[-1].response is None or self.attempts[-1].response_clipped:
                raise ValueError("model decision requires its actual complete response")
            from core.agent.parse import parse_agent_document
            if self.contract_check is None:
                document = parse_agent_document(self.attempts[-1].response)
                if any(key in document for key in ("catalog_id", "supporting_refs", "counter_refs")):
                    from core.verification.citation_catalog import PROTOCOL, LEGACY_PROTOCOL, materialize
                    if self.prompt_version not in (PROTOCOL,LEGACY_PROTOCOL):
                        raise ValueError("citation selection requires explicit current protocol")
                    permitted = tuple(observations[ref] for ref in self.observation_refs if ref in observations)
                    captured = materialize(document, self.claim, permitted, self.snapshot_id, self.attempts[-1].attempt,
                                           request_context=self.evidence_context, hints=self.hints, protocol=self.prompt_version)
                else:
                    captured = FindingDecision.model_validate(document)
                if captured != self.decision:
                    raise ValueError("model decision differs from its captured response")
            else:
                from core.intelligence.contract_question import ContractAnswer
                if ContractAnswer.model_validate(parse_agent_document(self.attempts[-1].response)).selected != self.contract_check.selected_option:
                    raise ValueError("contract choice differs from its captured response")
        if self.behavior:
            b = self.behavior
            # Legacy/model prose is never parsed into concrete behavioral facts.
            if b.trigger_kind != "unknown" or b.inputs_json is not None or b.expected is not None or b.actual is not None or b.actual_basis != "unknown":
                if self.contract_check is None:
                    raise ValueError("structured behavior lacks authenticated bounded inputs")
                if (b.trigger_kind != "direct_invocation" or b.inputs_json != json.dumps(self.contract_check.inputs,sort_keys=True,separators=(",",":"),ensure_ascii=False)
                    or b.symbol != self.claim.symbol or b.actual_basis != "bounded_calculation" or b.expected is None or b.actual is None
                    or b.expected.value != self.claim.expected or b.actual.value != self.claim.actual):
                    raise ValueError("structured behavior does not bind bounded transition")
        from core.verification.pure_contract import validate_current_expectation
        validate_current_expectation(self, observations)
        self.validate_sources(observations)

    def validate_sources(self, observations: dict[str, SourceObservation]) -> None:
        from core.intelligence.conditional_invocation import requires_receiver_confirmation

        if (self.verdict == "supported" and requires_receiver_confirmation(self.claim.violating_condition)
                and self.source_rule_id != "python-constructed-method-contract-v1"):
            raise ValueError("conditional invocation requires independent receiver, dispatch and authority evidence")
        if self.execution_check is not None:
            from core.review.behavioral_execution import CheckSpec,validate_execution_receipt
            spec=CheckSpec.model_validate(self.execution_check['spec'])
            if spec.target_path!=self.claim.file or spec.symbol!=self.claim.symbol:
                raise ValueError('execution target differs from claim')
            if spec.claim_fingerprint!=self.claim.fingerprint or spec.snapshot_id!=self.snapshot_id:
                raise ValueError('execution does not bind recorded claim/snapshot')
            for side,revision,file_hash in (('base',spec.base_revision,spec.base_file_sha256),('head',spec.head_revision,spec.head_file_sha256)):
                if not any(o.path==spec.target_path and o.snapshot_id==spec.snapshot_id and o.revision_side==side and o.revision_sha==revision and o.file_sha256==file_hash for o in observations.values()):raise ValueError('execution source identity is unavailable')
            expected_hypotheses=self.behavior.hypothesis_refs if self.behavior and self.behavior.hypothesis_refs else (self.candidate_id,self.claim.fingerprint)
            if spec.hypothesis_id not in expected_hypotheses:raise ValueError('execution hypothesis identity mismatch')
            if self.verdict!='unresolved' or self.execution_check.get('classification') not in ('unavailable','deferred'):
                validate_execution_receipt(self.execution_check,self.claim,self.snapshot_id)
            if self.verdict!='unresolved' and (spec.expected is None or spec.expectation_ref is None):raise ValueError('conclusive execution requires expectation authority')
        for ref in self.observation_refs:
            if ref not in observations or observations[ref].snapshot_id != self.snapshot_id:
                raise ValueError("verification references missing or foreign snapshot observations")
        permitted = {ref: observations[ref] for ref in self.observation_refs}
        if self.heuristic_check is not None:
            self.heuristic_check.replay(self.claim)
            if not any(o.path == self.claim.file and o.revision_side == "head" and o.status == "success" and self.claim.existing_code.strip() in o.text for o in permitted.values()):
                raise ValueError("heuristic lacks authenticated HEAD operation")
        if self.decision is None:
            return
        if self.contract_check is not None:
            check=self.contract_check.model_dump(mode="json")
            from core.verification.pure_contract import direct_call_inputs
            try:
                from core.verification.citation_catalog import PROTOCOL
                parameters=None
                if self.prompt_version==PROTOCOL:
                    from core.intelligence.behavior import _functions
                    head=next(o for o in permitted.values() if o.path==self.claim.file and o.revision_side=='head' and o.scope=='file' and o.status=='success')
                    parameters=_functions(head.text)[self.claim.symbol][2]
                invocation = direct_call_inputs(self.claim.violating_condition,self.claim.symbol,parameters)
                if invocation is None or json.dumps(invocation,sort_keys=True) != json.dumps(check["inputs"],sort_keys=True):
                    raise ValueError("recorded trigger invocation cannot be replayed with authenticated inputs")
            except (TypeError,RecursionError,StopIteration,KeyError,ValueError,SyntaxError) as exc:
                raise ValueError("recorded trigger invocation cannot be replayed: unsupported inputs or source") from exc
            if (self.verification_method!="model" or check.get("required_value")!=self.claim.expected
                    or check.get("requirement_text")!=self.claim.invariant or self.verdict!="supported"):
                raise ValueError("neutral contract verification does not bind the recorded claim")
            # The semantic contract choice remains a model opinion. Recheck the
            # computed program transition from the recorded complete sources.
            from core.intelligence.behavior import compare_pure
            base=next((o for o in permitted.values() if o.path==self.claim.file and o.revision_side=="base" and o.scope=="file" and o.status=="success"),None)
            head=next((o for o in permitted.values() if o.path==self.claim.file and o.revision_side=="head" and o.scope=="file" and o.status=="success"),None)
            from core.verification.citation_catalog import PROTOCOL
            facts=compare_pure(base.text,head.text,max_facts=4) if base is not None and head is not None else []
            if self.prompt_version==PROTOCOL and base is not None and head is not None:
                from core.intelligence.behavior import compare_invocation
                exact=compare_invocation(base.text,head.text,self.claim.symbol,check['inputs'])
                facts=[exact] if exact is not None else []
            if base is None or head is None or not any(f["symbol"]==self.claim.symbol and json.dumps(f["inputs"],sort_keys=True)==json.dumps(check.get("inputs"),sort_keys=True)
                and f["base"]["value"]==self.claim.expected and f["head"]["value"]==self.claim.actual
                and (f["head_operation"].strip()==self.claim.existing_code.strip() if self.prompt_version==PROTOCOL else f["head_operation"]==self.claim.existing_code)
                and (self.behavior is None or self.behavior.actual is None or
                     (self.behavior.actual.kind==f["head"]["kind"] and self.behavior.expected.kind==f["base"]["kind"]
                      and self.behavior.actual.property==self.behavior.expected.property=="result"))
                for f in facts):
                raise ValueError("neutral contract transition cannot be replayed from recorded source")
        if self.verification_method == "source_rule":
            from core.verification.none_len_contract import RULE_ID, verify_none_len
            from core.runtime.models import Candidate
            verifier = verify_none_len
            expected_rule = RULE_ID
            if self.source_rule_id == 'python-constructed-method-contract-v1':
                from core.verification.method_contract import RULE_ID as expected_rule, verify_method as verifier
            elif self.source_rule_id == 'python-constructor-consumer-contract-v1':
                from core.verification.constructor_consumer_contract import (
                    RULE_ID as expected_rule, verify_constructor_consumer as verifier,
                )
            elif self.source_rule_id == 'python-default-consumer-contract-v1':
                from core.verification.default_consumer_contract import (
                    RULE_ID as expected_rule, verify_default_consumer as verifier,
                )
            elif self.source_rule_id == 'python-cross-object-contract-v1':
                from core.verification.cross_object_contract import (
                    RULE_ID as expected_rule, verify_cross_object as verifier,
                )
            replay_candidate = Candidate(bundle_id="source-recheck", **self.claim.model_dump(mode="json"))
            if self.source_rule_id in {'python-constructor-consumer-contract-v1',
                                       'python-default-consumer-contract-v1',
                                       'python-cross-object-contract-v1'}:
                anchors = [citation.start_line for citation in self.decision.supporting_citations
                           if citation.validate_against(permitted).revision_side == 'head'
                           and citation.validate_against(permitted).path == self.claim.file
                           and citation.quote == self.claim.existing_code]
                if len(anchors) != 1:
                    raise ValueError('consumer claim needs one exact changed origin citation')
                replay_candidate.start_line = anchors[0]
            checked = verifier(replay_candidate, tuple(permitted.values()))
            if self.source_rule_id != expected_rule or checked is None or checked != self.decision:
                raise ValueError("source-rule verdict cannot be reproduced from its recorded observations")
        support = [(citation, citation.validate_against(permitted)) for citation in self.decision.supporting_citations]
        counter = [(citation, citation.validate_against(permitted)) for citation in self.decision.counter_citations]
        if self.verdict == "supported" and not any(
            obs.path == self.claim.file and obs.revision_side == "head" and obs.status == "success"
            and " ".join(self.claim.existing_code.split()) in " ".join(citation.quote.split())
            for citation, obs in support
        ):
            raise ValueError("supported verification lacks candidate HEAD evidence")
        if self.verdict == "refuted" and not any(obs.revision_side == "head" and obs.status == "success" for _, obs in counter):
            raise ValueError("refuted verification lacks active HEAD counterevidence")
        from core.verification.source_verifier import validate_finding_decision
        from core.runtime.models import Candidate
        validate_finding_decision(self.decision,Candidate(bundle_id="record-recheck",**self.claim.model_dump(mode="json")),permitted,(),
                                  require_comparison=self.prompt_version=='finding-source-v8-owned-identity' and self.verification_method=='model',
                                  execution_authorized=self.verification_method=='isolated_execution')
