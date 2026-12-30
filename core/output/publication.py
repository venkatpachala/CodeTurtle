"""Canonical preview and grouped GitHub delivery. No silent success paths."""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass, field
from typing import Any

from core.runtime.models import ReviewResult
from core.verification.diff_index import build_diff_index


@dataclass(frozen=True)
class PublicationPlan:
    repo: str
    number: int
    head_sha: str
    base_sha: str
    event: str
    body: str
    comments: list[dict] = field(default_factory=list)
    summary_only_findings: list[str] = field(default_factory=list)
    marker: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class PublicationResult:
    status: str
    review_id: int | None = None
    url: str = ""
    error_code: str = ""
    error: str = ""

    @property
    def ok(self) -> bool:
        return self.status in {"published", "already_published", "dry_run"}

    def to_dict(self) -> dict:
        return asdict(self)


def should_post(*, dry_run: bool, comment: bool) -> bool:
    return comment or not dry_run


def build_publication_plan(result: ReviewResult, *, full_diff: str,
                           approve: bool = False, inline_max: int = 8) -> PublicationPlan:
    from core.review.contract import REVIEW_RESULT_SCHEMA_VERSION
    if result.schema_version != REVIEW_RESULT_SCHEMA_VERSION:
        raise ValueError("historical review requires revalidation before publication")
    result._validate_contract_links()
    policy=result.policy_outcome
    if result.decision!=policy.decision or result.approval_eligible!=policy.approval_eligible:
        raise ValueError('stored decision differs from canonical policy replay')
    if result.decision is None:
        raise ValueError("analysis has no publishable verdict")
    if result.decision not in {"MERGE", "COMMENT", "REQUEST_CHANGES"}:
        raise ValueError("invalid decision")
    target = result.target
    if not target.repo or target.number <= 0 or not re.fullmatch(r"[0-9a-fA-F]{40}", target.head_sha):
        raise ValueError("publication requires repository, PR number, and exact HEAD SHA")
    from core.review.checkpoints import reviewer_identity, validate_reviewer_provenance
    from core.input.preparation import validate_publication_input
    validate_reviewer_provenance(result.provenance, reviewer_identity())
    validate_publication_input(result, full_diff)
    if target.diff_sha256 != hashlib.sha256(full_diff.encode()).hexdigest():
        raise ValueError("publication diff differs from reviewed diff")
    event = "REQUEST_CHANGES" if result.decision == "REQUEST_CHANGES" else "COMMENT"
    if approve:
        if result.decision != "MERGE" or not result.approval_eligible:
            raise ValueError("approval is not eligible")
        event = "APPROVE"
    identity = hashlib.sha256(json.dumps([target.repo, target.number, target.head_sha, target.base_sha,
        event, sorted(f.fingerprint for f in result.product_findings)], sort_keys=True).encode()).hexdigest()
    marker = f"<!-- codeturtle-review-v2:{identity} -->"
    ratio = result.inspection.inspection_ratio
    ratio_text = "N/A" if ratio is None else f"{ratio:.0%}"
    lines = [marker, f"<!-- codeturtle-sha:{target.head_sha} -->", "", "## CodeTurtle review", "",
        f"**Recommendation:** {result.decision}", f"**Analysis:** {result.health.status}",
        f"**Inspection:** {result.inspection.inspected}/{result.inspection.eligible} ({ratio_text})",
        f"**Reasons:** {', '.join(policy.reasons)}",
        "", "This is a review recommendation. No merge operation was performed.",
        "Evidence strength and BASE/HEAD attribution are scoped per finding below."]
    if result.unresolved:
        lines.extend(["", f"{len(result.unresolved)} unresolved investigation(s); human review required."])
    for stage in result.health.stages:
        if stage.status != "succeeded":
            lines.append(f"- {stage.stage}: {stage.status} ({stage.code})")
    index = build_diff_index(full_diff)
    comments, summary_only = [], []
    for finding in result.product_findings:
        lines.extend(["", render_finding_report(result,finding)])
        path = finding.file.replace("\\", "/")
        if (path in index.file_set() and finding.line and index.line_in_new_file(path, finding.line)
                and len(comments) < max(0, inline_max)):
            comment = finding.to_github_comment()
            comment['body']=render_finding_report(result,finding)
            comment["body"] += f"\n<!-- codeturtle-finding:{finding.fingerprint} -->"
            comments.append(comment)
        else:
            summary_only.append(finding.id)
    if not result.product_findings:
        lines.extend(["", "No substantiated defects found within the reported analysis scope."])
    body = "\n".join(lines)
    if len(body.encode()) > 60000:
        raise ValueError("review body exceeds publication budget; reduce review scope")
    return PublicationPlan(target.repo, target.number, target.head_sha, target.base_sha,
                           event, body, comments, summary_only, marker)


def render_finding_report(result,finding, *, detailed=True):
    """Join canonical evidence into existing presentation; nothing here verifies."""
    assessment=next(a for a in result.finding_assessments if a['finding_id']==finding.id)
    record=next((r for r in result.finding_verifications if r.id==finding.verification_id),None)
    if not detailed:
        lines = [f"### {finding.id} — {finding.title} ({finding.severity})",
                 f"`{finding.file}:{finding.line or '?'}`", finding.claim]
        if finding.violating_condition:
            lines.append(f"**Trigger** — {finding.violating_condition}")
        if finding.invariant:
            lines.append(f"**Contract** — {finding.invariant}")
        if finding.execution_path and all(_inline_label(part) for part in finding.execution_path):
            lines.append("**Reported call path** — " + " → ".join(f"`{part}`" for part in finding.execution_path))
        paired_return = record is not None and record.verdict == 'supported' and record.source_rule_id in {
            'python-default-consumer-contract-v1', 'python-constructor-consumer-contract-v1',
            'python-cross-object-contract-v1',
        }
        if paired_return:
            lines.append(f"**BASE return** {finding.expected} · **HEAD return** {finding.actual}")
        elif finding.expected and finding.actual:
            lines.append(f"**Expected** {finding.expected} · **Observed** {finding.actual}")
        lines.extend([f"**Verification method:** {assessment['verification_method']} ({assessment['evidence_level']})",
                      f"**Disposition:** {assessment['disposition']} · **Blocking:** {assessment['blocking']}"])
        if record is not None and record.decision is not None:
            catalog = {o.id: o for o in result.source_observations}
            source = []
            for citation in record.decision.supporting_citations:
                obs = catalog.get(citation.observation_id)
                if obs is not None:
                    source.append(f"{obs.revision_side.upper()} `{obs.path}:{citation.start_line}-{citation.end_line}`")
            if source:
                lines.append("**Supporting source** — " + ", ".join(dict.fromkeys(source)))
            lines.append(record.decision.rationale)
            if record.source_rule_id == 'python-default-consumer-contract-v1':
                lines.append("**Suggested correction** — Restore the previous default for omitted arguments "
                             "and test the downstream return value.")
            elif record.source_rule_id in {
                'python-constructor-consumer-contract-v1', 'python-cross-object-contract-v1',
            }:
                lines.append("**Suggested correction** — Restore the constructor's previous assignment "
                             "and test the consumer on a fresh instance.")
        lines.append(f"**Attribution** — {assessment['attribution']}")
        lines.append("Verification applies to the reported trigger and captured source.")
        return "\n\n".join(lines)
    lines=[f"### {finding.id}: {finding.title} ({finding.severity})",f"`{finding.file}:{finding.line or '?'}`",finding.render_comment(),
        f"**Disposition:** {assessment['disposition']}; **Attribution:** {assessment['attribution']}",
        f"**Verification method:** {assessment['verification_method']} ({assessment['evidence_level']})",
        f"**Requirement authority:** {assessment['expectation_authority']}; refs: {', '.join(assessment['requirement_refs']) or 'none'}",
        f"**Blocking:** {assessment['blocking']} — {assessment['reason']}",
        f"**Identity:** candidate {finding.candidate_id}; hypothesis {finding.hypothesis_id}; verification {finding.verification_id}"]
    if record:
        lines.append(f"**Snapshot:** {record.snapshot_id}")
        if record.decision:
            catalog={o.id:o for o in result.source_observations}
            for label,citations in [('Supporting',record.decision.supporting_citations),('Opposing',record.decision.counter_citations)]:
                for citation in citations:
                    obs=catalog.get(citation.observation_id)
                    if obs:lines.append(f"- {label}: {obs.revision_side.upper()} `{obs.path}:{citation.start_line}-{citation.end_line}` @ `{obs.revision_sha}`")
        if record.execution_check:
            check=record.execution_check;spec=check['spec']
            lines.extend([f"**Reproduction input:** `{spec['inputs_json']}`",f"**Observed classification:** {check['classification']}",
                f"**Execution scope:** one supplied pure invocation, repeated in isolation; environment `{spec['environment_id']}`"])
            for side,observations in check['sides'].items():
                for obs in observations:lines.append(f"- {side.upper()}: {obs.get('outcome')} ({obs.get('status')}); target reached: {obs.get('target_reached')}")
            lines.append('Single-input execution is not a universal property. Stored cold receipts require authorized reexecution to regain proof.')
        for gap in record.evidence_gaps:lines.append(f"- Unresolved evidence: {gap.cause}")
    lines.append('Model confidence is uncalibrated; source authenticity is distinct from semantic correctness.')
    return '\n'.join(lines)


def _inline_label(value):
    return isinstance(value, str) and 0 < len(value) <= 256 and value.isprintable() and "`" not in value


# Only summarize known diagnostic codes. Model prose and unqualified claims
# stay in the structured artifact, never in the developer's action list.
_REVIEW_GAPS = (
    ({"mandatory_packet_overflow"},
     "The complete required evidence exceeded the request limit. Review the full operations on both revisions."),
    ({"paired_producer_overflow"},
     "The paired assignments did not fit together. Check both initializations against the consumer."),
    ({"requested_source_omitted", "navigation_request_omission"},
     "A requested answer was left out of the follow-up. Check the pending source in the structured review."),
    ({"review_prompt_limit"},
     "The next request exceeded the review's prompt allowance."),
    ({"review_call_limit", "deadline_exceeded", "model_input_budget"},
     "The review reached a resource limit before the comparison could finish."),
    ({"source_clipped", "required_context_clipped", "incomplete source scope",
      "required source path unavailable or incomplete", "incomplete_tool_observation"},
     "Some required source was incomplete. Check the enclosing guards and return or error paths."),
    ({"no_bounded_downstream_consumer"},
     "The review could not trace a value to its use. Compare the receiving operation on BASE and HEAD with the same input."),
    ({"ambiguous_or_missing_changed_anchor", "seed_definition_ambiguous"},
     "A source location could not be resolved uniquely. Confirm which definition the caller uses."),
    ({"BASE_HEAD_attribution_required", "semantic_interpretation_required"},
     "Compare outcomes for the same input on BASE and HEAD and check the documented contract."),
    ({"required_question_request_omission"},
     "A required source question was left open. Check the missing dependency in the structured review."),
)


def _captured_examples(investigation, catalog):
    """Keep excerpts from different investigations out of the same comparison."""
    references = {}
    evidence_rows = investigation.get("evidence")
    for evidence in evidence_rows if isinstance(evidence_rows, (list, tuple)) else ():
        if not isinstance(evidence, dict) or evidence.get("authenticity") != "authenticated":
            continue
        refs = evidence.get("observation_refs")
        for ref in refs if isinstance(refs, (list, tuple)) else ():
            obs = catalog.get(ref) if isinstance(ref, str) else None
            if (obs and obs.snapshot_id == investigation.get("snapshot_id")
                    and obs.revision_side == evidence.get("side")
                    and obs.status in {"success", "truncated"} and obs.text and _inline_label(obs.path)):
                suffix = " (partial)" if obs.status == "truncated" else ""
                references.setdefault(obs.revision_side,
                    f"{obs.revision_side.upper()} `{obs.path}:{obs.start_line}-{obs.end_line}`{suffix}")
    return ", ".join(references.values())


def _review_gaps(result, investigations):
    reasons = {str(item.get("reason")) for item in result.unresolved
               if item.get("stage") != "contract_assessment" and item.get("operation") not in
               {"contract_evidence", "unit_analysis", "hypothesis_investigation"}}
    for item in investigations:
        if item.get("iteration", {}).get("termination") == "requested_source_omitted":
            reasons.add("requested_source_omitted")
    for run in result.agent_runs:
        for packet in run.get("context_packing", ()):
            for omission in packet.get("omissions", ()):
                if omission.get("reason") in {"mandatory_packet_overflow", "paired_producer_overflow"}:
                    reasons.add(omission["reason"])
    reasons.update(str(item.get("error")) for item in result.unresolved if item.get("error"))
    paths = dict.fromkeys(path for item in result.unresolved
                          if _inline_label(path := item.get("file") or item.get("path")))
    location = ", ".join(f"`{path}`" for path in list(paths)[:3])
    if len(paths) > 3:
        location += f" and {len(paths) - 3} other files"
    scope = f" in {location}" if location else ""
    rows = [f"Unresolved obligations{scope}. These checks did not establish a defect."]
    for codes, explanation in _REVIEW_GAPS:
        if reasons & codes:
            rows.append("- " + explanation)
            reasons -= codes
    if reasons:
        rows.append("- See the structured review for remaining evidence gaps before deciding whether to merge.")
    if investigations:
        # The result contract has already checked observation hashes and comparison revisions.
        catalog = {obs.id: obs for obs in result.source_observations}
        examples = {}
        for investigation in investigations:
            if example := _captured_examples(investigation, catalog):
                examples[example] = None
                if len(examples) == 3:
                    break
        rows.extend("Captured source for unresolved work — " + example for example in examples)
        recovery_messages = {
            'no_new_recoverable_source': 'The source search found no new evidence to reassess. Check the receiving operation or caller for the same trigger on both revisions.',
            'recovery_source_omitted': 'The recovered source did not fit in the reassessment. Inspect the missing operation and its surrounding guards together.',
            'reassessment_context_overflow': 'The required evidence exceeded the reassessment limit. Inspect the missing operation and its surrounding guards together.',
            'review_call_limit': 'The review reserved its remaining calls for verification. Compare the downstream behavior manually for the same trigger.',
            'proof_turn_limit': 'The investigation reached its proof-turn limit. Compare the downstream behavior manually for the same trigger.',
        }
        recovery_gaps = {}
        for investigation in investigations:
            iteration = investigation.get('iteration')
            recovery = iteration.get('recovery') if isinstance(iteration, dict) else None
            if not isinstance(recovery, dict):
                continue
            reason = recovery.get('reason')
            message = recovery_messages.get(reason) if isinstance(reason, str) else None
            if recovery.get('status') == 'reassessed' and recovery.get('source_delivered') is True:
                message = 'Recovered source reached reassessment, but the behavioral question remains open. Check the downstream return or error under the proposed trigger.'
            if message:
                recovery_gaps[message] = None
        rows.extend("- " + message for message in recovery_gaps)
        rows.append("Investigation status — UNRESOLVED_HYPOTHESIS")
    return rows


def render_review_report(result,*,finding_id=None):
    result._validate_contract_links()
    policy=result.policy_outcome
    lines=['# CodeTurtle review',f"**Decision:** {policy.review_disposition}; compatibility recommendation: {policy.decision or 'NO VERDICT'}",
        f"**Analysis:** {result.health.status}; **Inspection:** {result.inspection.inspected}/{result.inspection.eligible}",
        f"**Reasons:** {', '.join(policy.reasons)}",f"**Revisions:** BASE `{result.target.comparison_base_sha or result.target.base_sha}`; HEAD `{result.target.head_sha}`",
        'The assessment covers inspected code only and is not proof that the PR is correct.']
    provenance = getattr(result, 'provenance', {})
    budget = provenance.get('budget') or {}
    ready = provenance.get('repository_readiness') or {}
    if (ready.get('required') and ready.get('status') == 'GRAPH_TREATMENT_UNAVAILABLE'
            and result.health.status == 'failed' and not result.findings):
        from core.repository_knowledge.graph_diagnostics import SAFE_CODES
        lines[2] = "**Analysis:** Not performed. Analytical measurements unavailable."
        for side in ('base', 'head'):
            code = ready.get('failures', {}).get(side)
            if isinstance(code, str):
                safe = code if code in SAFE_CODES else 'GRAPH_UNKNOWN_FAILURE'
                lines.append(f"Required {side.upper()} Graphify preparation failed ({safe}).")
        lines.append("Semantic generation requests: 0. Preparation stopped before model admission.")
        lines.append("Model expenditure for this review: USD 0. No model request was submitted.")
        lines.extend(f"Secondary stage: {stage.stage} ({stage.code})" for stage in result.health.stages[1:])
        return '\n\n'.join(lines)
    if provenance.get('operational_status') in {'GRAPH_TREATMENT_UNAVAILABLE','FINANCIAL_ADMISSION_DENIED'}:
        lines.append("The host broker denied a request before dispatch (" + provenance['operational_status'] + ").")
        if (budget.get('provider_attempts') == 1 and budget.get('provider_successes') == 0
                and budget.get('gateway_failures') == 1 and not result.findings):
            lines[2] = "**Analysis:** Not performed. Analytical measurements unavailable."
            lines.append("Provider generation requests: 0. Host confirmed no dispatch and no reservation. Model expenditure: USD 0.")
    calls = provenance.get('model_calls') or []
    metrics = []
    elapsed = budget.get('elapsed_seconds') if isinstance(budget, dict) else None
    if type(elapsed) in (int, float) and 0 <= elapsed < 10**12:
        metrics.append(f"Review duration {elapsed:.2f} s")
    if (isinstance(budget, dict) and isinstance(calls, list) and calls
            and len(calls) == budget.get('provider_attempts') == budget.get('provider_successes')
            and all(isinstance(call, dict) and call.get('success') is True and call.get('retries') == 0
                    and type(call.get('actual_cost_nano')) is int and 0 <= call['actual_cost_nano'] < 10**24
                    for call in calls)):
        total = sum(call['actual_cost_nano'] for call in calls)
        metrics.append(f"Recorded model cost ${total / 1_000_000_000:.6f}")
    if metrics:
        lines.append(' · '.join(metrics))
    retrieval = getattr(result,'provenance',{}).get("optional_graph_context", {})
    if retrieval.get("status") == "degraded":
        lines.append("Repository context degraded. Snapshot graph unavailable on one or more revisions. "
                     "Lexical lookup remains available. Missing relationships are inconclusive.")
    if result.decision!=policy.decision or result.approval_eligible!=policy.approval_eligible:
        lines.append('Recorded recommendation differs from current policy replay; revalidation required before publication.')
    if result.schema_version!='2.6':lines.append('Historical artifact: unqualified provenance; revalidation required.')
    detailed = finding_id is not None
    failed = [stage for stage in result.health.stages if stage.status != 'succeeded']
    if failed:
        lines.append('## Operational failures and degraded stages')
        lines.extend(dict.fromkeys(
            f"- {stage.stage}: {stage.status} ({stage.code})" if detailed
            else f"- {stage.stage.split(':', 1)[0]}: {stage.status} ({stage.code})"
            for stage in failed
        ))
    unresolved = []
    pending = []
    for item in result.unresolved if detailed else ():
        path = item.get('file')
        location = f" in `{path}`" if path else ""
        unresolved.append(f"- Unresolved obligation [{item.get('stage', 'analysis')}]{location}: {item.get('reason', 'unknown')}")
    refuted = []
    for run in result.agent_runs:
        for proof in run.get('proof_runs', ()):
            investigation = proof.get('investigation', {})
            if not investigation:
                continue
            disposition = investigation.get('final_disposition', investigation.get('disposition'))
            tier = {'unresolved': 'UNRESOLVED_HYPOTHESIS', 'deferred': 'UNRESOLVED_HYPOTHESIS',
                    'refuted': 'REFUTED_HYPOTHESIS'}.get(disposition, disposition)
            if detailed:
                unresolved.append(f"- Investigation {investigation.get('hypothesis_id')}: {tier} — {investigation.get('reason', 'unknown')}")
            elif tier == 'REFUTED_HYPOTHESIS':
                refuted.append("- A proposed regression was refuted for its investigated trigger.")
            elif tier == 'UNRESOLVED_HYPOTHESIS':
                pending.append(investigation)
    if not detailed and (result.unresolved or pending):
        unresolved = _review_gaps(result, pending)
    if unresolved:
        unique = list(dict.fromkeys(unresolved))
        lines.append('## Unresolved investigations')
        lines.extend(unique)
    if refuted:
        lines.append('## Refuted hypotheses')
        lines.extend(list(dict.fromkeys(refuted))[:3])
    published={f.verification_id for f in result.findings}
    catalog={o.id:o for o in result.source_observations}
    for record in result.finding_verifications:
        if record.id in published and record.verdict=='supported':continue
        prefix = f"Final verification {record.id}" if detailed else f"Verification of `{record.claim.file}`" if record.claim else "Verification"
        lines.append(f"- {prefix}: {record.verdict}/{record.status} — {record.reason}; method {record.verification_method}")
        if record.execution_check:lines.append(f"  Scoped execution comparison: {record.execution_check['classification']}; no publication from a difference alone.")
        if record.decision:
            for citation in record.decision.counter_citations:
                obs=catalog.get(citation.observation_id)
                if obs:
                    revision = f" @ `{obs.revision_sha}`" if detailed else ""
                    lines.append(f"  Opposing evidence: {obs.revision_side.upper()} `{obs.path}:{citation.start_line}-{citation.end_line}`{revision}")
    selected=[f for f in result.findings if finding_id is None or f.id==finding_id]
    advisory_rows = [item for item in getattr(result, 'advisories', ()) if finding_id is None or item.id == finding_id]
    if finding_id and not selected and not advisory_rows:raise ValueError('unknown finding or advisory id')
    if selected:
        lines.append('## Findings')
    lines.extend(render_finding_report(result, f, detailed=detailed) for f in selected)
    if advisory_rows:
        lines.append('## Nonblocking advisory concerns')
    for item in advisory_rows:
        lines.extend([f'### {item.id} — {item.category}', item.mechanism,
            f'Invocation assumption — {item.trigger}',
            f'Conditional BASE {item.previous_kind} `{item.previous}`, HEAD {item.current_kind} `{item.current}`.',
            item.confidence_limitation, 'Independent verification remains unresolved.'])
        for side in ('base', 'head'):
            citation = getattr(item, side)
            obs = catalog[citation.observation_id]
            revision = f' @ `{obs.revision_sha}`' if detailed else ''
            lines.append(f'{side.upper()} `{obs.path}:{citation.start_line}-{citation.end_line}`{revision}')
        lines.extend('Unresolved assumption — ' + value for value in item.assumptions)
        for citation in item.counterevidence:
            obs = catalog[citation.observation_id]
            lines.append(f'Counterevidence — {obs.revision_side.upper()} `{obs.path}:{citation.start_line}-{citation.end_line}` @ `{obs.revision_sha}`')
    if not result.findings:lines.append('No substantiated findings in the reported scope; unresolved work and completeness still apply.')
    if not any(r.execution_check for r in result.finding_verifications):lines.append('Sandbox: no isolated behavioral execution established in this review. Availability is unknown unless separately qualified.')
    return '\n\n'.join(lines)


def _existing(pr: Any, plan: PublicationPlan, publisher_login: str) -> Any:
    for review in pr.get_reviews():
        if (review.user.login == publisher_login and review.commit_id == plan.head_sha
                and plan.marker in (review.body or "") and review.state != "PENDING"):
            return review
    return None


def _serialize_delivery(function):
    from functools import wraps
    @wraps(function)
    def guarded(pr,plan,*,dry_run=True,publisher_login=''):
        if dry_run or not publisher_login:return function(pr,plan,dry_run=dry_run,publisher_login=publisher_login)
        # Existing workers do not publish. This lock fences concurrent explicit
        # publishers on this machine; the remote marker still owns deduplication.
        import os,stat,time
        from core.user_config import home_dir
        try:import fcntl
        except ImportError:return PublicationResult('failed',error_code='delivery_lock_unavailable')
        descriptor=None
        try:
            root=home_dir()/'publication-locks';root.mkdir(parents=True,exist_ok=True,mode=0o700)
            info=root.lstat()
            if not stat.S_ISDIR(info.st_mode) or info.st_uid!=os.geteuid() or info.st_mode&0o022:raise ValueError('unsafe lock directory')
            key=hashlib.sha256(json.dumps([plan.repo.lower(),plan.number,plan.head_sha,publisher_login],sort_keys=True).encode()).hexdigest()
            descriptor=os.open(root/(key+'.lock'),os.O_RDWR|os.O_CREAT|getattr(os,'O_NOFOLLOW',0),0o600)
            info=os.fstat(descriptor)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1 or info.st_uid!=os.geteuid():raise ValueError('unsafe lock')
            deadline=time.monotonic()+10
            while True:
                try:fcntl.flock(descriptor,fcntl.LOCK_EX|fcntl.LOCK_NB);break
                except BlockingIOError:
                    if time.monotonic()>=deadline:return PublicationResult('failed',error_code='delivery_busy')
                    time.sleep(.01)
            return function(pr,plan,dry_run=False,publisher_login=publisher_login)
        except (OSError,ValueError):return PublicationResult('failed',error_code='delivery_lock_unavailable')
        finally:
            if descriptor is not None:os.close(descriptor)
    return guarded


@_serialize_delivery
def deliver_review(pr: Any, plan: PublicationPlan, *, dry_run: bool = True,
                   publisher_login: str = "") -> PublicationResult:
    if dry_run:
        return PublicationResult(status="dry_run")
    if not publisher_login:
        return PublicationResult(status="failed", error_code="publisher_identity_missing")
    try:
        pr.update()
        if pr.number != plan.number or pr.base.repo.full_name.lower() != plan.repo.lower():
            return PublicationResult(status="failed", error_code="target_mismatch")
        if pr.head.sha != plan.head_sha or (plan.base_sha and pr.base.sha != plan.base_sha):
            return PublicationResult(status="stale", error_code="reviewed_revision_changed")
        existing = _existing(pr, plan, publisher_login)
        if existing:
            return PublicationResult("already_published", existing.id, existing.html_url)
        commit = pr.base.repo.get_commit(plan.head_sha)
        review = pr.create_review(commit=commit, body=plan.body, event=plan.event, comments=plan.comments)
        return PublicationResult("published", review.id, review.html_url)
    except Exception as exc:
        # Never blindly retry a mutation after an ambiguous response.
        try:
            existing = _existing(pr, plan, publisher_login)
            if existing:
                return PublicationResult("already_published", existing.id, existing.html_url)
        except Exception:
            pass
        return PublicationResult("failed", error_code="github_delivery_failed", error=type(exc).__name__)
