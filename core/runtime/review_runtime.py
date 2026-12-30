"""V4 review orchestrator. LangGraph is not on this path."""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional
import json
import hashlib
import subprocess
from core.review.contract import ReviewTarget, ReviewHealth, StageOutcome, evaluate_policy
from core.review.admission import touches_persistence, touches_synchronization
from core.review.inspection import collect_inspection, unresolved_hypotheses
from core.review.budget import BudgetExceeded, ReviewBudget
from core.review.diagnostics import emit, identify, record_result

from core.agent.contract import classify_kind, proof_complete
from core.bundling.builder import BundleBuilder
from core.change_units import attach_change_units, build_change_units
from core.graphctx.symbols import is_valid_symbol, symbols_from_units
from core.positioner import position_candidate
from core.pr_facts import build_pr_facts, normalize_path
from core.reflector import reflect_candidate
from core.review.finding import ReviewFinding
from core.review.trace import (
    PipelineTrace,
    STAGE_CLASSIFY,
    STAGE_PROOF,
    STAGE_REFLECTOR,
    STAGE_POSITIONER,
    STAGE_VERIFIER,
    STAGE_FINAL,
)
from core.review.timing import TimingRecord, timed
from core.runtime.models import Bundle, Candidate, Comment, ReviewResult, comment_from_candidate
from core.verification.diff_index import DiffIndex, build_diff_index
from core.verification.execute import is_pytest_file
from core.verification.policy import coverage_score, decide


def _coverage_from_units(all_units: List[Any], bundles: List[Bundle]) -> Dict[str, Any]:
    packed_ids = set()
    packed_n = 0
    for b in bundles:
        for u in b.units or []:
            uid = getattr(u, "id", None) or (u.get("id") if isinstance(u, dict) else None)
            if uid is not None:
                if uid in packed_ids:
                    continue
                packed_ids.add(uid)
            packed_n += 1
    source_n = 0
    for u in all_units:
        kind = u.get("kind") if isinstance(u, dict) else getattr(u, "kind", "")
        if kind == "source":
            source_n += 1
    total = len(all_units)
    packed = len(packed_ids) if packed_ids else packed_n
    return {
        "units_total": total,
        "units_packed": packed,
        "units_omitted": max(0, total - packed),
        "source_units": source_n,
    }


def _finding_from_comment(c: Comment) -> Dict[str, Any]:
    return {
        "title": c.title,
        "claim": c.claim,
        "file": c.file,
        "symbol": c.symbol,
        "start_line": c.line or c.start_line,
        "severity": c.severity,
        "verification_status": c.verification or "supported",
        "evidence": list(c.evidence_paths or []),
        "source": c.source,
        "bundle_id": c.bundle_id,
        "kind": str(getattr(c, "kind", "") or "defect"),
        "tests_run": bool(getattr(c, "tests_run", False)),
        "existing_code": str(getattr(c, "existing_code", "") or ""),
        "invariant": str(getattr(c, "invariant", "") or ""),
        "violating_condition": str(getattr(c, "violating_condition", "") or ""),
        "expected": str(getattr(c, "expected", "") or ""),
        "actual": str(getattr(c, "actual", "") or ""),
        "execution_path": list(getattr(c, "execution_path", None) or []),
        "evidence": list(getattr(c, "evidence", None) or []),
        "counter_evidence": list(getattr(c, "counter_evidence", None) or []),
        "verify_status": str(getattr(c, "verify_status", "") or "candidate"),
        "confidence": float(getattr(c, "confidence", 0.5) or 0.5),
    }


def _bundle_test_paths(bundles: List[Bundle]) -> List[str]:
    out: List[str] = []
    for b in bundles:
        for p in b.paths or []:
            n = normalize_path(p)
            if is_pytest_file(n) and n not in out:
                out.append(n)
    return out


def _log_sandbox(execution: Dict[str, Any]) -> None:
    rec = execution or {}
    if rec.get("skipped"):
        print(f"[Sandbox] skip reason={rec.get('skip_reason') or 'flag_off'}")
        return
    print(
        f"[Sandbox] cmd={rec.get('cmd')} exit={rec.get('exit_code')} "
        f"passed={rec.get('passed')} failed={rec.get('failed')}"
    )


def result_to_review_state(result: ReviewResult, context: Any = None) -> Dict[str, Any]:
    """Map ReviewResult onto the existing display / github_review state shape."""
    ctx = context
    facts = dict(getattr(ctx, "pr_facts", None) or {})
    files = list(getattr(ctx, "files_changed", None) or facts.get("files_changed") or [])
    # Findings are canonical; the legacy dictionaries remain only for callers
    # that have not yet migrated off ``validated_findings``.
    findings = [f.to_dict() for f in (getattr(result, "findings", None) or [])]
    pr = getattr(ctx, "pr", None)
    title = ""
    body = ""
    author = ""
    if pr is not None:
        title = str(getattr(pr, "title", "") or "")
        body = str(getattr(pr, "body", "") or "")
        user = getattr(pr, "user", None)
        author = str(getattr(user, "login", "") or "") if user is not None else ""
    if not title:
        title = str(facts.get("title") or "")
    units_payload = dict(getattr(ctx, "change_units_payload", None) or {})
    repo_cfg = getattr(ctx, "repo_cfg", None)
    summary_bits = [f"**{result.decision}** ({result.policy_reason})"]
    if findings:
        summary_bits.append(f"{len(findings)} kept comment(s).")
    else:
        summary_bits.append("No validated findings.")
    summary = " ".join(summary_bits)
    cov = dict(result.coverage or {})
    packed = int(cov.get("units_packed") or 0)
    total = int(cov.get("units_total") or 0)
    classif = str(facts.get("classification") or "")
    ratio, low = coverage_score(
        cov, classification=classif, files_changed=files
    )
    state: Dict[str, Any] = {
        "repo": getattr(ctx, "repo", "") or facts.get("repo") or "",
        "number": getattr(ctx, "number", 0) or facts.get("pr_number") or 0,
        "title": title,
        "body": body,
        "author": author,
        "full_diff": getattr(ctx, "full_diff", "") or "",
        "files_changed": files,
        "pr_facts": facts,
        "pr_head_sha": getattr(ctx, "pr_head_sha", "") or "",
        "recommendation": result.decision,
        "policy_reason": result.policy_reason,
        "validated_findings": findings,
        "findings": findings,
        "review_coverage": cov,
        "coverage_ratio": ratio,
        "coverage_low": low,
        "final_comment": summary,
        "merge_decision": {
            "recommendation": result.decision,
            "policy_reason": result.policy_reason,
            "summary": summary,
            "blocking_issues": [
                f.get("title")
                for f in findings
                if str(f.get("severity") or "").lower()
                in ("medium", "concern", "high", "critical", "blocking")
            ],
        },
        "v4_bundles": [b.to_dict() for b in result.bundles],
        "v4_dropped": list(result.dropped),
        "inline_max": int(getattr(repo_cfg, "inline_max", 8) or 8) if repo_cfg is not None else 8,
        "inline_lockfile": bool(getattr(repo_cfg, "inline_lockfile", False)) if repo_cfg else False,
        "coverage_merge_min": float(getattr(repo_cfg, "coverage_merge_min", 0.5) or 0.5)
        if repo_cfg is not None
        else 0.5,
        "ignore_paths": list(getattr(repo_cfg, "ignore_paths", None) or []) if repo_cfg else [],
        "runtime": "v4",
        "_review_result": result,
        "execution_report": dict(result.execution or {}),
        "pipeline_trace": (
            result.pipeline_trace.to_list()
            if getattr(result, "pipeline_trace", None) is not None
            and hasattr(result.pipeline_trace, "to_list") else []
        ),
        "timing": (
            result.timing.to_dict()
            if getattr(result, "timing", None) is not None
            and hasattr(result.timing, "to_dict") else {}
        ),
        "agent_runs": list(getattr(result, "agent_runs", None) or []),
        "pipeline_health": dict(getattr(result, "pipeline_health", None) or {}),
        "execute_tests": bool(getattr(ctx, "execute_tests", False)),
        "execute_install": bool(getattr(ctx, "execute_install", False)),
    }
    state.update(units_payload)
    state["review_coverage"] = cov
    state["coverage_ratio"] = ratio
    state["coverage_low"] = low
    state["recommendation"] = result.decision
    state["policy_reason"] = result.policy_reason
    state["validated_findings"] = findings
    state["findings"] = findings
    return state


class ReviewRuntime:
    """intake facts/units → bundles → BundleAgent → Positioner → Reflector → Policy."""

    def __init__(
        self,
        *,
        llm: Optional[Callable[[str], str]] = None,
        verification_llm: Optional[Callable[[str], str]] = None,
        requirement_llm: Optional[Callable[[str, str], str]] = None,
        finding_verification_llm: Optional[Callable[[str], str]] = None,
        finding_verifier_mode: str = "structured",
        finding_source_rules: bool = True,
        graphify_client: Any = None,
        rule_engine: Optional[Callable[..., List[Candidate]]] = None,
        agent: Any = None,
        executable_verifier: Any = None,
        review_limits: tuple[int,float] | None = None,
    ):
        self.llm = llm
        # Kept separate because verification uses a tiny classification call,
        # while BundleAgent requires a much larger completion budget.
        self.verification_llm = verification_llm
        self.requirement_llm = requirement_llm
        if finding_verifier_mode not in {"structured", "legacy"}:
            raise ValueError("unknown finding verifier mode")
        self.finding_verification_llm = finding_verification_llm
        self.finding_verifier_mode = finding_verifier_mode
        self.finding_source_rules = finding_source_rules
        self.graphify_client = graphify_client
        self.rule_engine = rule_engine
        self.agent = agent
        self.executable_verifier = executable_verifier
        if review_limits is not None and (type(review_limits[0]) is not int or not 1<=review_limits[0]<=12 or not 0<review_limits[1]<=300):raise ValueError("preview limits exceed existing bounds")
        self.review_limits=review_limits
        self.stage_errors: List[StageOutcome] = []
        self.budget = ReviewBudget()
        self.verification_usage: List[Dict[str, Any]] = []

    def _verify_completion(self, prompt: str) -> str:
        from core.gateway.gateway import AIGateway
        try:
            self.budget.reserve(prompt, lane="verification")
            response = AIGateway().generate(prompt=prompt, capability="correctness_review",
                agent_name="FindingVerifier", temperature=0.0, max_tokens=96, retries=1, budget=self.budget, budget_lane="verification")
            self.verification_usage.append(response.telemetry.model_dump(mode="json"))
            return str(response.content or "")
        except Exception:
            self.stage_errors.append(StageOutcome(stage="verification", status="failed", code="model_call_failed"))
            raise

    def _client(self, repo: str) -> Any:
        if self.graphify_client is not None:
            return self.graphify_client
        if not repo:
            return None
        try:
            from config import settings
            if not settings.graphify_enabled:
                return None
            from core.workspace import graph_is_stale, _run_default
            from core.repository_knowledge.paths import resolve_repo_dir, resolve_graph_path
            if graph_is_stale(resolve_repo_dir(repo), resolve_graph_path(repo), _run_default):
                return None
            from core.repository_knowledge.structural import get_provider_if_available

            return get_provider_if_available(repo)
        except Exception:
            return None

    def _rules(
        self,
        bundles: List[Bundle],
        files_changed: List[str],
        *,
        full_diff: str = "",
        repo_dir: str = "",
    ) -> List[Candidate]:
        fn = self.rule_engine
        if fn is None:
            try:
                from core.rules.engine import run_rule_engine

                fn = run_rule_engine
            except Exception:
                self.stage_errors.append(StageOutcome(stage="rules", status="failed", code="rule_import_failed"))
                return []
        try:
            return list(
                fn(
                    bundles,
                    files_changed=files_changed,
                    full_diff=full_diff,
                    repo_dir=repo_dir or None,
                )
                or []
            )
        except TypeError:
            try:
                return list(fn(bundles, files_changed=files_changed) or [])
            except TypeError:
                try:
                    return list(fn(bundles) or [])
                except Exception:
                    self.stage_errors.append(StageOutcome(stage="rules", status="failed", code="rule_execution_failed"))
                    return []
        except Exception:
            self.stage_errors.append(StageOutcome(stage="rules", status="failed", code="rule_execution_failed"))
            return []

    def _agent_candidates(self, bundle: Bundle, tools: Any) -> tuple[List[Candidate], Dict[str, Any]]:
        agent = self.agent
        if agent is None:
            from core.agent.bundle_agent import BundleAgent

            agent = BundleAgent(llm=self.llm)
        try:
            if hasattr(agent, "run_result"):
                result = tools.prepared_result if hasattr(tools,'prepared_result') else agent.run_result(bundle, tools)
                record = result.to_dict() if hasattr(result, "to_dict") else dict(result)
                if getattr(tools,'specialists',None):
                    record['specialists'] = tools.specialists
                    record['parallel'] = hasattr(tools,'prepared_result')
                if getattr(tools,'impact_records',None):
                    record['operation_impacts']=list(tools.impact_records.values())
                if getattr(tools,'submitted_context',None):
                    record['submitted_context']=tools.submitted_context
                record["bundle_id"] = bundle.id
                return list(getattr(result, "candidates", []) or []), record
            candidates = list(agent.run(bundle, tools) or [])
            return candidates, {"bundle_id": bundle.id, "status": "LEGACY", "candidate_count": len(candidates)}
        except Exception as exc:
            return [], {"bundle_id": bundle.id, "status": "EXCEPTION", "candidate_count": 0,
                        "exception": f"{type(exc).__name__}: {exc}"}

    def run(
        self,
        context: Any = None,
        *,
        files_changed: Optional[List[str]] = None,
        full_diff: str = "",
        pr_facts: Optional[dict] = None,
        change_units: Optional[List[Any]] = None,
        repo: str = "",
        classification: str = "",
        require_graph: bool = False,
    ) -> ReviewResult:
        from core.review.checkpoints import capture_reviewer_identity, reviewer_provenance
        reviewer_start = capture_reviewer_identity()
        self.stage_errors = []
        self.budget = ReviewBudget(max_model_calls=self.review_limits[0],max_wall_seconds=self.review_limits[1]) if self.review_limits is not None else ReviewBudget()
        self.verification_usage = []
        if self.agent is not None and hasattr(self.agent, "usage_records"):
            self.agent.usage_records = []
        ctx = context
        static_only = getattr(ctx, "analysis_mode", "model") == "static_only"
        snapshot = getattr(ctx, "review_snapshot", None)
        input_provider = getattr(ctx, "input_provider", None)
        files = list(
            files_changed
            or getattr(ctx, "files_changed", None)
            or []
        )
        files = [normalize_path(p) for p in files if p]
        diff = full_diff or getattr(ctx, "full_diff", "") or ""
        pr_snapshot = getattr(ctx, "pr_review_snapshot", None)
        pr_inputs = getattr(ctx, "pr_input_provider", None)
        prepared_pr = getattr(ctx, "source_preparation", None) is not None
        remote_target = bool(getattr(ctx, 'repo', '') or getattr(ctx, 'number', 0))
        if (remote_target and (not prepared_pr or pr_snapshot is None)) or (prepared_pr and pr_snapshot is None):
            return ReviewResult(decision=None, health=ReviewHealth(status="failed", stages=[
                StageOutcome(stage="input", status="failed", code="authoritative_input_unavailable")]),
                target=ReviewTarget(repo=str(getattr(ctx, 'repo', '') or ''), number=int(getattr(ctx, 'number', 0) or 0),
                    base_sha=str(getattr(ctx, 'pr_base_sha', '') or ''), head_sha=str(getattr(ctx, 'pr_head_sha', '') or '')),
                provenance={**_provenance(self.agent, reviewer_provenance(reviewer_start, capture_reviewer_identity())),
                    "source_preparation": getattr(ctx, 'source_preparation', None), "budget": self.budget.to_dict()})
        if pr_snapshot is not None:
            from core.input.snapshot import InputError
            if repo and repo != getattr(ctx, 'repo', ''):
                raise InputError('runtime repository override differs from captured target')
            preparation = getattr(ctx, "source_preparation", None) or {}
            if (remote_target or preparation.get('remote_target') is not None) and preparation.get('remote_target') != {
                    'repo': getattr(ctx, 'repo', ''), 'number': getattr(ctx, 'number', 0),
                    'base_sha': getattr(ctx, 'pr_base_sha', ''), 'head_sha': getattr(ctx, 'pr_head_sha', '')}:
                raise InputError('prepared PR repository/number differs from runtime review identity')
            if (pr_inputs is None or pr_snapshot.base_sha != getattr(ctx, "pr_base_sha", "")
                    or pr_snapshot.head_sha != getattr(ctx, "pr_head_sha", "")
                    or preparation.get("review_diff_sha256") != hashlib.sha256(diff.encode()).hexdigest()):
                raise InputError("prepared PR source differs from runtime review identity")
            from core.input.preparation import validate_prepared_input
            validate_prepared_input(pr_inputs, pr_snapshot, preparation, diff, files,
                list(getattr(getattr(ctx, 'repo_cfg', None), 'ignore_paths', None) or []))
            if not files:
                excluded = preparation['scope']['excluded']
                ignored = bool(excluded) and all(e['reason'] in {'ignore_paths', 'non_source_binary'} for e in excluded)
                return ReviewResult(decision=None, health=ReviewHealth(status="skipped" if ignored else "failed",
                    stages=[StageOutcome(stage="input", status="skipped" if ignored else "failed", code="all_files_ignored" if ignored else "no_supported_input")]),
                    target=ReviewTarget(repo=str(getattr(ctx, 'repo', '') or ''), number=int(getattr(ctx, 'number', 0) or 0),
                        base_sha=pr_snapshot.base_sha, head_sha=pr_snapshot.head_sha,
                        comparison_base_sha=pr_snapshot.comparison_base_sha or '', diff_sha256=pr_snapshot.diff_sha256),
                    provenance={**_provenance(self.agent, reviewer_provenance(reviewer_start, capture_reviewer_identity())),
                        'source_preparation': preparation, 'input_snapshot': pr_snapshot.model_dump(), 'budget': self.budget.to_dict()})
        investigation_snapshot = snapshot or pr_snapshot
        investigation_inputs = input_provider or pr_inputs
        identify(investigation_snapshot)
        emit("review.started", static_only=static_only, prepared_pr=prepared_pr)
        if prepared_pr and pr_snapshot is None:
            self.stage_errors.append(StageOutcome(stage="investigation_context", status="degraded", code="snapshot_unavailable"))
        if snapshot is not None:
            from core.input.snapshot import InputError
            if input_provider is None or input_provider.diff(snapshot) != diff:
                raise InputError("runtime input does not match the sealed snapshot")
            if (getattr(ctx, "pr_head_sha", "") != snapshot.head_sha
                    or getattr(ctx, "pr_base_sha", "") != snapshot.base_sha):
                raise InputError("runtime revision identity does not match the sealed snapshot")
            if getattr(ctx, "execute_tests", False):
                raise InputError("snapshot review does not execute repository code")
        facts = {} if prepared_pr else dict(pr_facts or getattr(ctx, "pr_facts", None) or {})
        if not facts:
            facts = build_pr_facts(
                title=str(getattr(getattr(ctx, 'pr', None), 'title', '') or '') if prepared_pr else str(facts.get("title") or ""),
                body=str(getattr(getattr(ctx, 'pr', None), 'body', '') or '') if prepared_pr else str(facts.get("body") or ""),
                files_changed=files,
                full_diff=diff,
                repo=repo or getattr(ctx, "repo", "") or "",
                pr_number=getattr(ctx, "number", None),
            )
            if prepared_pr:
                ctx.pr_facts = facts
        if not files:
            files = [normalize_path(p) for p in (facts.get("files_changed") or []) if p]
        classif = classification or str(facts.get("classification") or "")
        index: DiffIndex = build_diff_index(diff)

        payload = getattr(ctx, "change_units_payload", None) if ctx is not None and not prepared_pr else None
        units = [] if prepared_pr else list(change_units or [])
        if not units and isinstance(payload, dict) and payload.get("change_units") is not None:
            units = list(payload.get("change_units") or [])
        if not units:
            units = build_change_units(diff, files, index=index)
            if ctx is not None:
                try:
                    ctx.change_units_payload = attach_change_units(
                        {
                            "full_diff": diff,
                            "files_changed": files,
                            "pr_facts": facts,
                        }
                    )
                except Exception:
                    pass

        cfg = getattr(ctx, "repo_cfg", None) if ctx is not None else None
        optional_snapshot_graph = False
        try:
            from config import settings as _settings

            from core.repository_knowledge.retrieval_profile import retrieval_mode
            retrieval = retrieval_mode(_settings)
            optional_snapshot_graph = bool(investigation_snapshot is not None and retrieval != "lexical")
            bundle_max = int(
                getattr(cfg, "bundle_max", None)
                or getattr(_settings, "bundle_max", 4)
                or 4
            )
            agent_steps = int(
                getattr(cfg, "agent_max_steps", None)
                or getattr(_settings, "agent_max_steps", 4)
                or 4
            )
        except Exception:
            bundle_max, agent_steps = 4, 4
        bundles = BundleBuilder().build(
            files_changed=files,
            units=units,
            classification=classif,
            max_bundles=bundle_max,
        )
        intent = getattr(ctx, "review_intent", None)
        requirement_strategy = getattr(ctx, "requirement_strategy", "investigate" if snapshot is not None else "link")
        if requirement_strategy not in {"investigate", "link", "off"}:
            raise ValueError("unknown requirement strategy")
        if intent is not None and requirement_strategy != "off":
            for bundle in bundles:
                bundle.requirements = intent.for_paths(bundle.paths)
        semantic_context = None
        if investigation_snapshot is not None:
            from core.intelligence.changes import build_change_context
            semantic_context = build_change_context(investigation_inputs, investigation_snapshot, files)
            for bundle in bundles:
                from core.intelligence.behavior import build_behavior_context
                bundle.change_context = {
                    "snapshot_id": investigation_snapshot.id,
                    "changes": [change.model_dump() for change in semantic_context.changes if change.path in bundle.paths],
                    "limitations": list(semantic_context.limitations),
                    "unresolved_context": list(semantic_context.unresolved_context),
                    "behavioral_examples": build_behavior_context(investigation_inputs, investigation_snapshot, bundle.paths),
                }
        repo_name = repo or getattr(ctx, "repo", "") or str(facts.get("repo") or "")
        # Snapshot reviews must not even initialize a legacy mutable-checkout graph.
        client = None if investigation_snapshot is not None or prepared_pr else self._client(repo_name)
        repo_dir = str(getattr(ctx, "repo_dir", "") or "")
        if not repo_dir and repo_name:
            try:
                from core.repository_knowledge.paths import resolve_repo_dir

                repo_dir = str(resolve_repo_dir(repo_name))
            except Exception:
                repo_dir = ""

        from core.analysis.risk_signals import (
            analyze_risk_signals, attach_signals_to_bundles, attach_signals_to_candidates,
        )
        risk_signals = []
        emit("risk.route", status="bypassed" if snapshot is not None or (prepared_pr and investigation_snapshot is None) else "attempted",
             reason="local_snapshot_route" if snapshot is not None else "prepared_source_unavailable" if prepared_pr and investigation_snapshot is None else "existing_route")
        if investigation_snapshot is not None and snapshot is None:
            from core.input.snapshot import InputError, SourceNotFound
            def read_pinned_source(path: str) -> str:
                try:
                    return investigation_inputs.read(investigation_snapshot, path).content.decode("utf-8", errors="strict")
                except SourceNotFound:
                    return ""  # Deleted files have no HEAD definitions.
            try:
                risk_signals = analyze_risk_signals(repo_dir=None, files_changed=files, index=index,
                    read_source=read_pinned_source, repository_paths=investigation_inputs.paths(investigation_snapshot))
            except (InputError, UnicodeError):
                self.stage_errors.append(StageOutcome(stage="risk_context", status="degraded", code="snapshot_read_unavailable"))
        elif snapshot is None and not prepared_pr:
            risk_signals = analyze_risk_signals(repo_dir=repo_dir, files_changed=files, index=index)
        attach_signals_to_bundles(bundles, risk_signals)
        emit("risk.completed", signal_count=len(risk_signals),
             status="not_evaluated" if snapshot is not None or (prepared_pr and investigation_snapshot is None)
                    else "failed" if any(error.stage == "risk_context" for error in self.stage_errors) else "returned")
        if risk_signals:
            print(f"[RiskSignals] n={len(risk_signals)} kinds={[signal.kind for signal in risk_signals]}")

        from core.agent.tools import BundleTools
        from core.agent.bundle_agent import BundleAgent

        if self.agent is None:
            self.agent = BundleAgent(llm=self.llm, max_steps=agent_steps)
        if isinstance(self.agent, BundleAgent):
            self.agent.budget = self.budget
        checkpoints = None
        checkpoint_dir = getattr(ctx, "checkpoint_dir", None)
        if checkpoint_dir and not optional_snapshot_graph and isinstance(self.agent, BundleAgent) and self.agent.llm is None and investigation_snapshot is not None:
            from pathlib import Path
            from core.review.checkpoints import BundleCheckpoints, reviewer_identity
            from core.review.worker import review_config
            checkpoints = BundleCheckpoints(Path(checkpoint_dir), {
                "snapshot": investigation_snapshot.model_dump(mode="json"), "reviewer": reviewer_identity(),
                "protocol": self.agent.discovery_protocol, "steps": self.agent.max_steps,
                "static_only": static_only,
                "model_config": review_config(),
            })

        trace = PipelineTrace()
        timing = TimingRecord()

        candidates: List[Candidate] = []
        agent_runs: List[Dict[str, Any]] = []
        from config import settings
        if settings.rules_enabled:
            if (investigation_snapshot is not None or prepared_pr) and self.rule_engine is None:
                from core.rules.engine import run_rule_engine
                candidates.extend(run_rule_engine(bundles, files_changed=files, full_diff=diff,
                                                 allow_checkout_tools=False))
            else:
                candidates.extend(self._rules(bundles, files, full_diff=diff, repo_dir=repo_dir))
        else:
            self.stage_errors.append(StageOutcome(stage="rules", status="skipped", code="ablation_disabled"))
        impact_index = None
        graph = None
        graph_error = None
        from core.repository_knowledge.retrieval_profile import graph_deadline, readiness
        import time as review_clock
        preparation_started = review_clock.monotonic()
        if investigation_snapshot is not None:
            from core.input.impact import SnapshotImpactIndex
            from core.repository_knowledge.retrieval_profile import development_budget
            local_budget = development_budget(_settings)
            local_budget.bind_review(self.budget)
            impact_index = SnapshotImpactIndex(investigation_inputs, investigation_snapshot, files)
            # Only sealed source reaches the graph. Configured stores are read-only.
            if optional_snapshot_graph:
                from core.repository_knowledge.graph_artifacts import EphemeralGraphStore, SnapshotGraphStore
                from core.repository_knowledge.snapshot_graph import SnapshotGraphProvider, SnapshotLeadRetrieval
                artifact_dir = str(_settings.graphify_snapshot_artifact_dir or "").strip()
                try:
                    if retrieval == 'graph_assisted':
                        store = SnapshotGraphStore(artifact_dir) if artifact_dir else EphemeralGraphStore()
                        graph = SnapshotGraphProvider(store, investigation_inputs, investigation_snapshot)
                    else:
                        from core.repository_knowledge.codebase_memory import experimental_provider
                        graph = experimental_provider(retrieval, _settings, investigation_inputs, investigation_snapshot)
                    if not static_only and isinstance(self.agent, BundleAgent) and self.agent.discovery_protocol == 'semantic':
                        deadline = graph_deadline(local_budget)
                        if retrieval in {'graphify_codebase_memory', 'selective_graph'}:
                            graph.prepare(deadline, refresh_graphify=bool(artifact_dir and _settings.graphify_refresh_cache),
                                          budget=local_budget)
                        else:
                            graph.prepare(deadline, refresh=bool(retrieval == 'graph_assisted' and artifact_dir
                                                                 and _settings.graphify_refresh_cache),
                                          workers=_settings.analysis_workers, budget=local_budget)
                except (ImportError, OSError, ValueError, RuntimeError) as exc:
                    from core.repository_knowledge.graph_diagnostics import failure_code
                    graph_error = failure_code(exc)
                    graph = None
                    self.stage_errors.append(StageOutcome(stage="retrieval", status="degraded",
                                                         code="graph_artifact_unavailable"))
                impact_index = SnapshotLeadRetrieval(investigation_inputs, investigation_snapshot,
                                                    graph=graph, changed_paths=files, budget=local_budget)
        ready = (readiness(graph, investigation_snapshot, require_graph, graph_error)
                 if require_graph or optional_snapshot_graph and not static_only else None)
        if ready:
            ready['fallback_eligible'] = not require_graph
            ready['elapsed_seconds'] = review_clock.monotonic() - preparation_started
            emit('repository.readiness', **ready)
        if require_graph and ready['failures']:
            # Operational stop precedes bundle scheduling, requirements and verification.
            code = ready['status']
            result = ReviewResult(decision=None, health=ReviewHealth(status='failed', stages=[
                StageOutcome(stage='repository_readiness', status='failed', code=code), *self.stage_errors]),
                target=ReviewTarget(repo=str(getattr(ctx, 'repo', '') or ''),
                    number=int(getattr(ctx, 'number', 0) or 0),
                    base_sha=investigation_snapshot.base_sha if investigation_snapshot else '',
                    head_sha=investigation_snapshot.head_sha if investigation_snapshot else '',
                    comparison_base_sha=(investigation_snapshot.comparison_base_sha or '') if investigation_snapshot else '',
                    diff_sha256=hashlib.sha256(diff.encode()).hexdigest()),
                inspection=collect_inspection(units, bundles, []),
                provenance={**_provenance(self.agent, reviewer_provenance(reviewer_start, capture_reviewer_identity())),
                    'budget': self.budget.to_dict(), 'repository_readiness': ready,
                    'analytical_status': 'unassessed', 'operational_status': code,
                    'input_snapshot': investigation_snapshot.model_dump() if investigation_snapshot else None,
                    'source_preparation': getattr(ctx, 'source_preparation', None),
                    'optional_graph_context': dict(profile=retrieval if optional_snapshot_graph else 'graph_assisted', status='degraded',
                        artifacts=getattr(graph, 'availability', {}), queries=[])})
            emit('review.completed', status='failed', code=code)
            return result
        planned_native = (isinstance(self.agent,BundleAgent) and self.agent.discovery_protocol=='semantic'
                          and any('head_end_line' in c for b in bundles for c in b.change_context.get('changes',())))
        if investigation_snapshot is not None and planned_native and not hasattr(impact_index,'budget'):
            from core.repository_knowledge.snapshot_graph import SnapshotLeadRetrieval
            impact_index=SnapshotLeadRetrieval(investigation_inputs,investigation_snapshot,changed_paths=files,budget=local_budget)
        from core.review.evidence_transport import EvidenceView, resolve_evidence_context, merge_contexts
        evidence_view = (EvidenceView(investigation_inputs, investigation_snapshot, intent=intent)
                         if investigation_snapshot is not None else None)
        jobs = []
        from core.review.supervisor import roles_for, prepare_parallel, aggregate
        for bundle in bundles:
            bundle.symbols = [
                s
                for s in (symbols_from_units(bundle.units, bundle.paths) or list(bundle.symbols))
                if is_valid_symbol(s)
            ]
            tools = BundleTools(bundle, index=index, client=client,
                                repo_dir=None if prepared_pr else repo_dir or None)
            if investigation_snapshot is not None:
                from core.input.tools import SnapshotBundleTools
                tools = SnapshotBundleTools(bundle, index=index, provider=investigation_inputs, snapshot=investigation_snapshot,
                                            impact=impact_index)
                tools.evidence_view = evidence_view
                if planned_native:
                    tools.specialists = roles_for(bundle)
            jobs.append((bundle,tools))
        if (planned_native and not static_only and evidence_view is not None and checkpoints is None
                and len(jobs)>1 and _settings.analysis_workers>1):
            with timed(timing, "bundle_agent"):
                prepare_parallel(self.agent, jobs, evidence_view, _settings.analysis_workers)
        for bundle,tools in jobs:
            if (self.budget.cancellation_reason in {'graph_treatment_unavailable', 'financial_admission_denied'}
                    and not hasattr(tools, 'prepared_result')):
                agent_runs.append(dict(bundle_id=bundle.id, status=self.budget.cancellation_reason.upper(),
                                       assessments=[], model_calls=0))
                continue
            with timed(timing, "bundle_agent"):
                if static_only:
                    bundle_candidates, agent_record = [], {"bundle_id": bundle.id, "status": "VALID_EMPTY",
                        "assessments": [], "model_calls": 0, "stage_status": {"discovery": "SKIPPED_STATIC_ONLY"}}
                else:
                    cached = checkpoints.load(bundle) if checkpoints else None
                    if cached is not None and evidence_view is not None:
                        try:
                            if cached[1].get('context_questions') or (cached[1].get('stage_status',{}).get('discovery')=='SEMANTIC_CONTRACT' and any('head_end_line' in change for change in bundle.change_context.get('changes',()))):
                                raise ValueError('03A required context questions require recapture')
                            allowed = tuple(dict.fromkeys((*bundle.paths, *[p for r in bundle.requirements for p in r.get('context_paths', ())])))
                            if not isinstance(cached[1].get('hypotheses', []), list) or any(not isinstance(h, dict) for h in cached[1].get('hypotheses', ())):
                                raise ValueError('malformed checkpoint hypotheses')
                            if impact_index is not None:
                                related = [hit['path'] for h in cached[1].get('hypotheses', ())
                                    for hit in impact_index.search(h.get('symbol', '')).get('matches', ())
                                    if not hit.get('changed')][:2]
                                allowed = tuple(dict.fromkeys((*allowed,*related)))
                            from core.review.context_health import valid_recorded_obligations
                            if not valid_recorded_obligations(cached[1].get('context_obligations'), investigation_snapshot, bundle.id):
                                raise ValueError('checkpoint context accounting unavailable')
                            from core.review.context_health import replay_context_work
                            replay_context_work(tools, cached[1])
                            evidence_view.restore_record(cached[1], bundle_id=bundle.id, paths=allowed)
                            if any(c.evidence_context is None or not resolve_evidence_context(c.evidence_context, evidence_view, paths=allowed, candidate_path=c.file).complete for c in cached[0]):
                                cached = None
                        except (ValueError, KeyError, TypeError):
                            cached = None
                    if cached is not None:
                        bundle_candidates, agent_record = cached
                    else:
                        bundle_candidates, agent_record = self._agent_candidates(bundle, tools)
                        for c in bundle_candidates:
                            if c.file in bundle.paths:
                                c.bundle_id = bundle.id
                        if evidence_view is not None:
                            for c in bundle_candidates:
                                if c.evidence_context is None:
                                    from core.intent.observations import collect_observations
                                    relevant_paths = tuple(dict.fromkeys((c.file, *[p for r in bundle.requirements if c.file in r.get('paths', ()) for p in r.get('context_paths', ())])))
                                    captured, _ = collect_observations(evidence_view.provider, evidence_view.snapshot, relevant_paths)
                                    evidence_view.register(captured)
                                    tools.source_observations.update({o.id:o for o in captured})
                                    c.evidence_context = evidence_view.context(relevant_paths, requirement_paths=(c.file,), bundle_id=bundle.id,
                                        origin_id=c.hypothesis_id or c.source, kind='contrast' if agent_record.get('stage_status', {}).get('discovery') == 'PURE_CONTRACT_INTERPRETATION' else 'hypothesis',
                                        observations=tuple(tools.source_observations.values()), facts=bundle.change_context.get('behavioral_examples', ()))
                            agent_record['source_observations'] = [o.model_dump(mode='json') for o in tools.source_observations.values()]
                        agent_record['candidate_origins'] = [o.model_dump(mode='json') for c in bundle_candidates if c.evidence_context for o in c.evidence_context.origins]
                        for h in agent_record.get('hypotheses', ()):
                            owner_context = next((c.evidence_context for c in bundle_candidates if c.hypothesis_id == h['id']), None)
                            if owner_context is not None:
                                h['evidence_context'] = owner_context.model_dump(mode='json')
                        if hasattr(tools, 'context_obligations'):
                            agent_record['context_obligations'] = list(tools.context_obligations.values())
                        if checkpoints:
                            checkpoints.save(bundle, bundle_candidates, agent_record)
                candidates.extend(bundle_candidates)
                agent_runs.append(agent_record)
                emit("bundle.completed", bundle_id=bundle.id, status=agent_record.get("status"),
                     execution="not_reached_static" if static_only else "checkpoint_reused" if cached is not None else "executed")

        requirement_runs = []
        if intent is not None and snapshot is not None and requirement_strategy != "link" and not self.budget.is_cancelled():
            from core.intent.investigator import RequirementInvestigator
            def complete_requirement_stage(stage: str, prompt: str) -> str:
                if self.requirement_llm is not None:
                    return str(self.requirement_llm(stage, prompt))
                injected = (self.verification_llm or self.llm) if stage == "verify" else self.llm
                if injected is not None:
                    return str(injected(prompt))
                from core.gateway.gateway import AIGateway
                response = AIGateway().generate(prompt=prompt, capability="correctness_review",
                    agent_name=f"Requirement:{stage}", temperature=0.0, max_tokens=1400, retries=0, budget=self.budget, budget_lane="investigation")
                self.verification_usage.append(response.telemetry.model_dump(mode="json"))
                return str(response.content or "")
            requirement_runs = RequirementInvestigator(complete_requirement_stage, self.budget,
                max_requirements=int(getattr(ctx, "max_requirements", 8))).run(
                    intent, input_provider, snapshot, files,
                    enabled=requirement_strategy == "investigate" and getattr(ctx, "analysis_mode", "model") != "static_only")
            for run in requirement_runs:
                if evidence_view is not None:
                    evidence_view.register(run.observations)
                if run.candidate is not None:
                    owner = next((bundle for bundle in bundles if run.candidate.file in bundle.paths), None)
                    if owner is not None:
                        run.candidate.bundle_id = owner.id
                        if evidence_view is not None:
                            run.candidate.evidence_context = evidence_view.context((*run.requirement.paths, *run.requirement.context_paths),
                                bundle_id=owner.id, origin_id=run.id, kind='requirement', observations=run.observations, requirement_paths=(run.candidate.file,),
                                facts=owner.change_context.get('behavioral_examples', ()))
                        candidates.append(run.candidate)
                    else:
                        run.status, run.reason = "unresolved", "scoped candidate omitted from scheduled bundles"
        if evidence_view is not None:
            for c in candidates:
                if c.evidence_context is None:
                    c.evidence_context = evidence_view.context((c.file,), bundle_id=c.bundle_id,
                        origin_id=c.hypothesis_id or c.source, kind='rule' if c.source == 'rule' else 'hypothesis')
        if planned_native:
            candidates = aggregate(candidates, agent_runs)

        def finding_context_paths(candidate: Candidate, bundle: Bundle | None) -> tuple[str, ...]:
            context_paths = []
            if intent is not None:
                for item in intent.items:
                    if candidate.file in item.paths:
                        context_paths.extend(item.paths)
                        context_paths.extend(item.context_paths)
            # Newly captured role windows remain contextual leads. Do not turn
            # them into uncharged complete-file captures in final verification.
            if impact_index is not None and not getattr(impact_index,'role_paths',{}):
                matches = impact_index.search(candidate.symbol).get("matches", [])
                related = [hit["path"] for hit in matches if not hit["changed"] and hit["path"] != candidate.file]
                context_paths.extend(related[:2])
            return tuple(dict.fromkeys(context_paths))

        attach_signals_to_candidates(candidates, risk_signals, index)

        comments: List[Comment] = []
        dropped: List[Dict[str, Any]] = []
        survivors: List[tuple] = []
        for cand in candidates:
            cid = trace.next_candidate_id()
            cand.candidate_id = cid
            emit("candidate.assigned", candidate_id=cid, hypothesis_id=cand.hypothesis_id,
                 bundle_id=cand.bundle_id, source=cand.source, file=cand.file)
            # Store candidate_id on the candidate for later correlation
            try:
                object.__setattr__(cand, "_candidate_id", cid)
            except Exception:
                pass

            kind = classify_kind(cand.title, cand.claim, getattr(cand, "kind", None))
            cand.kind = kind
            if kind != "defect":
                dropped.append({**cand.to_dict(), "drop_reason": "note"})
                trace.drop(cid, STAGE_CLASSIFY, "note", cand)
                print(
                    f"[Reflector] DROP reason=note file={cand.file} title={cand.title!r}"
                )
                continue
            with timed(timing, "reflect"):
                if not proof_complete(cand.to_dict()):
                    dropped.append({**cand.to_dict(), "drop_reason": "incomplete_proof"})
                    trace.drop(cid, STAGE_PROOF, "incomplete_proof", cand)
                    print(
                        f"[Reflector] DROP reason=incomplete_proof file={cand.file} title={cand.title!r}"
                    )
                    continue
                line = position_candidate(cand, index)
                own_paths = next(
                    (list(b.paths or []) for b in bundles if b.id == cand.bundle_id),
                    None,
                )
                authenticated_witnesses = ()
                witness_failure = None
                changed_paths = {normalize_path(p) for p in files}
                external_witnesses = tuple(dict.fromkeys(normalize_path(p) for p in cand.evidence_paths or ()
                    if normalize_path(p) not in changed_paths and normalize_path(p) not in index.files))
                if external_witnesses:
                    owner = next((b for b in bundles if b.id == cand.bundle_id), None)
                    selected = tuple(dict.fromkeys((cand.file, *finding_context_paths(cand, owner))))
                    if any(p not in selected for p in external_witnesses):
                        witness_failure = "evidence_not_in_pr"
                    elif evidence_view is None:
                        witness_failure = "evidence_context_unavailable"
                    else:
                        try:
                            resolution = resolve_evidence_context(cand.evidence_context, evidence_view,
                                paths=selected, candidate_path=cand.file)
                            authenticated_witnesses = tuple(dict.fromkeys(o.path for o in resolution.observations
                                if o.status in {"success", "truncated"}))
                            missing = tuple(p for p in external_witnesses if p not in authenticated_witnesses)
                            if resolution.complete and missing:
                                # Recollect only already-selected paths. Existing invalid refs never enter this branch.
                                from core.intent.observations import collect_observations
                                from core.domain.finding_verification import EvidenceContext, SourceReference
                                captured, capture_gaps = collect_observations(evidence_view.provider, evidence_view.snapshot,
                                    missing, max_chars=10_000)
                                evidence_view.register(captured)
                                cand.evidence_context = merge_contexts(cand.evidence_context, EvidenceContext(
                                    snapshot_id=evidence_view.snapshot.id, required_paths=missing,
                                    sources=tuple(SourceReference.from_observation(o) for o in captured)))
                                resolution = resolve_evidence_context(cand.evidence_context, evidence_view,
                                    paths=selected, candidate_path=cand.file)
                                authenticated_witnesses = tuple(dict.fromkeys(o.path for o in resolution.observations
                                    if o.status in {"success", "truncated"}))
                                if capture_gaps:
                                    witness_failure = "evidence_context_unavailable"
                            if not resolution.complete or any(p not in authenticated_witnesses for p in external_witnesses):
                                witness_failure = "evidence_context_unavailable"
                        except (ValueError, TypeError, RuntimeError, OSError):
                            witness_failure = "evidence_context_unavailable"
                if witness_failure is not None:
                    cand.verify_status = "uncertain"
                    from core.domain.finding_verification import DispositionAssessment
                    dropped.append({**cand.to_dict(), "drop_reason": witness_failure,
                        "assessment": DispositionAssessment(work_status="failed", disposition="unresolved",
                            reason_category="context", reason_code=witness_failure).model_dump(mode="json")})
                    self.stage_errors.append(StageOutcome(stage="reflection_context", status="degraded", code=witness_failure))
                    trace.drop(cid, STAGE_REFLECTOR, witness_failure, cand)
                    continue
                keep, reason = reflect_candidate(
                    cand,
                    files_changed=files,
                    index=index,
                    line=line,
                    bundle_paths=own_paths,
                    allow_summary_only=True,
                    authenticated_evidence_paths=authenticated_witnesses,
                )
                if not keep:
                    drop_r = reason
                    dropped.append({**cand.to_dict(), "drop_reason": drop_r})
                    stage = STAGE_POSITIONER if (not line) else STAGE_REFLECTOR
                    trace.drop(cid, stage, drop_r, cand)
                    continue
            trace.keep(cid, STAGE_REFLECTOR, cand, line)
            survivors.append((cand, line))

        from core.runtime.verify_loop import verify_candidates
        from core.verification.source_verifier import SourceFindingVerifier, FINDING_PROMPT_VERSION

        verification_inputs = input_provider or getattr(ctx, "pr_input_provider", None)
        verification_snapshot = snapshot or getattr(ctx, "pr_review_snapshot", None)
        if snapshot is None and verification_snapshot is not None:
            from core.input.snapshot import InputError
            preparation = getattr(ctx, "source_preparation", None) or {}
            if (verification_snapshot.base_sha != getattr(ctx, "pr_base_sha", "")
                    or verification_snapshot.head_sha != getattr(ctx, "pr_head_sha", "")
                    or preparation.get("review_diff_sha256") != hashlib.sha256(diff.encode()).hexdigest()):
                raise InputError("prepared PR source differs from runtime review identity")
        if verification_snapshot is None and self.finding_verifier_mode == "structured" and repo_dir:
            try:
                from core.input.snapshot import GitSnapshotProvider
                base_sha, head_sha = str(getattr(ctx, "pr_base_sha", "") or ""), str(getattr(ctx, "pr_head_sha", "") or "")
                if not base_sha or not head_sha:
                    raise ValueError("missing pinned source revisions")
                verification_inputs = GitSnapshotProvider(repo_dir)
                verification_snapshot = verification_inputs.resolve(base_sha, head_sha, comparison="merge_base",
                    config={"prompt_version": FINDING_PROMPT_VERSION, "review_diff_sha256": hashlib.sha256(diff.encode()).hexdigest()})
            except Exception:
                verification_inputs, verification_snapshot = None, None
                self.stage_errors.append(StageOutcome(stage="verification_context", status="degraded", code="snapshot_unavailable"))

        finding_generation_metadata: dict = {}

        def native_verification(prompt: str, schema, *, kind: str, max_tokens: int) -> str:
            from core.gateway.gateway import AIGateway

            gateway = AIGateway()
            # The source verifier already reserves local verification work.
            advice = gateway.assess_budget(prompt, response_schema=schema, max_tokens=max_tokens)
            emit("verification.admission_advice", kind=kind, admissible=advice.admissible,
                 reason=advice.reason, estimated_nano=advice.estimated_nano,
                 headroom_nano=advice.headroom_nano, request_id=advice.request_id)
            if advice.admissible is False:
                raise BudgetExceeded(advice.reason)
            response = gateway.generate(prompt=prompt, capability="correctness_review",
                agent_name=f"FindingVerifier:{kind}", temperature=0.0, max_tokens=max_tokens, retries=0,
                response_schema=schema, budget=self.budget, budget_lane="verification")
            telemetry = response.telemetry.model_dump(mode="json")
            finding_generation_metadata.update(telemetry)
            self.verification_usage.append(telemetry)
            return str(response.content or "")

        def structured_completion(prompt: str) -> str:
            finding_generation_metadata.clear()
            if static_only:
                raise RuntimeError("model verification disabled in static-only mode")
            injected = self.finding_verification_llm or self.verification_llm or self.llm
            if injected is not None:
                return str(injected(prompt))
            from core.verification.citation_catalog import selection_schema
            return native_verification(prompt, selection_schema(prompt), kind="structured", max_tokens=1400)

        def contract_completion(prompt: str) -> str:
            finding_generation_metadata.clear()
            from core.intelligence.contract_question import ContractAnswer
            return native_verification(prompt, ContractAnswer, kind="contract", max_tokens=400)

        native_contract_check=(contract_completion if not static_only and self.finding_verification_llm is None
                               and self.verification_llm is None and self.llm is None else None)
        if evidence_view is None and verification_inputs is not None and verification_snapshot is not None:
            evidence_view = EvidenceView(verification_inputs, verification_snapshot, intent=intent)
            for c in candidates:
                if c.evidence_context is None:
                    owner = next((b for b in bundles if b.id == c.bundle_id), None)
                    c.evidence_context = evidence_view.context((c.file, *finding_context_paths(c, owner)),
                        requirement_paths=(c.file,), bundle_id=c.bundle_id,
                        origin_id=c.hypothesis_id or c.source, kind='rule' if c.source == 'rule' else 'hypothesis')
        source_verifier = SourceFindingVerifier(verification_inputs, verification_snapshot,
            structured_completion, self.budget, finding_context_paths, lambda: finding_generation_metadata,
            source_rules=self.finding_source_rules and not static_only, contract_complete=native_contract_check,
            executable_verifier=None if static_only else self.executable_verifier,
            requirement_origins={r.id:r.requirement for r in requirement_runs}, evidence_view=evidence_view)

        def verify_completion(prompt: str) -> str:
            if static_only:
                return "UNCERTAIN"
            injected = self.verification_llm or self.llm
            if injected is not None:
                self.budget.reserve(prompt, lane="verification")
                return str(injected(prompt))
            return self._verify_completion(prompt)

        with timed(timing, "verify"):
            if settings.verification_enabled:
                verified_cands, vdrop = verify_candidates(
                    [c for c, _ in survivors], index=index, bundles=bundles, client=client,
                    source_check_recorder=source_verifier.record_source_check,
                    verification_records=source_verifier.records, budget=self.budget,
                    refutation_validator=source_verifier.validated_refutation,
                    llm=verify_completion,
                    source_verifier=(lambda candidate, bundle, hints: "UNCERTAIN" if static_only
                                     else source_verifier.verify(candidate, bundle, hints))
                                    if self.finding_verifier_mode == "structured" else None)
            else:
                verified_cands, vdrop = [], [{**c.to_dict(), "drop_reason": "verification_disabled"} for c, _ in survivors]
                self.stage_errors.append(StageOutcome(stage="verification", status="skipped", code="ablation_disabled"))
        # Record verifier drops with trace
        for vd in vdrop:
            dr = vd.get("drop_reason", "verifier_drop") if isinstance(vd, dict) else "verifier_drop"
            file_ = vd.get("file", "") if isinstance(vd, dict) else ""
            title_ = vd.get("title", "") if isinstance(vd, dict) else ""
            # Best-effort: match by file+title to candidate_id
            matching_cid = vd.get("candidate_id") or next(
                (
                    getattr(c, "_candidate_id", "?")
                    for c, _ in survivors
                    if getattr(c, "file", "") == file_ and getattr(c, "title", "") == title_
                ),
                "?",
            )
            trace.record(matching_cid, STAGE_VERIFIER, "dropped", file=file_, title=title_, drop_reason=dr)
        dropped.extend(vdrop)

        line_by_id = {id(c): ln for c, ln in survivors}
        comments = []
        review_findings: List[ReviewFinding] = []
        finding_counter = 0
        publication_fingerprints=set()
        for cand in verified_cands:
            from core.verification.source_verifier import candidate_fingerprint
            records = [r for r in source_verifier.records if r.candidate_id == cand.candidate_id
                       and r.candidate_fingerprint == candidate_fingerprint(cand) and r.verdict == "supported"
                       and r.status == "completed" and r.assessment and r.assessment.disposition == "source_supported"]
            if len(records) != 1:
                from core.domain.finding_verification import disposition_for
                cand.verify_status = "uncertain"
                dropped.append({**cand.to_dict(),"drop_reason":"verification_provenance_missing",
                    "assessment":disposition_for("context_unavailable",category="snapshot",code="verification_provenance_missing").model_dump(mode="json")})
                self.stage_errors.append(StageOutcome(stage="verification_provenance",status="degraded",code="record_missing"))
                continue
            record = records[0]
            record.validate_current(source_verifier.observations)
            ln = position_candidate(cand, index)
            if ln is None:
                ln = line_by_id.get(id(cand))
            # Build canonical Comment (backward compat)
            comments.append(comment_from_candidate(cand, int(ln or 0)))
            # Build canonical ReviewFinding (new path)
            finding_counter += 1
            fid = f"F-{finding_counter:03d}"
            cid = getattr(cand, "_candidate_id", "?")
            rf = ReviewFinding.from_candidate_and_comment(cand, int(ln or 0), finding_id=fid, candidate_id=cid,verification_record=record)
            from core.review.contract import finding_assessment
            rf.blocking=finding_assessment(rf,record,source_verifier.observations.values())['blocking']
            if rf.fingerprint in publication_fingerprints:
                comments.pop()
                trace.drop(cid,STAGE_FINAL,'duplicate_finding_fingerprint',cand)
                dropped.append({**cand.to_dict(),'drop_reason':'duplicate_finding_fingerprint','stage':'publication_admission'})
                continue
            trace.keep(cid,STAGE_FINAL,cand,ln)
            publication_fingerprints.add(rf.fingerprint)
            review_findings.append(rf)

        coverage = _coverage_from_units(units, bundles)
        findings = [_finding_from_comment(c) for c in comments]
        bundle_tests = _bundle_test_paths(bundles)

        # Attach related tests to both legacy dict and ReviewFinding
        for f in findings:
            related = [
                p
                for b in bundles
                if normalize_path(str(f.get("file") or "")) in [
                    normalize_path(x) for x in b.paths
                ]
                for p in b.paths
                if is_pytest_file(p)
            ]
            f["related_tests"] = related
        for rf in review_findings:
            rf.related_tests = [
                p
                for b in bundles
                if normalize_path(rf.file) in [normalize_path(x) for x in b.paths]
                for p in b.paths
                if is_pytest_file(p)
            ]

        exec_state = {
            "isolated_execution_required": True,
            "execute_tests": bool(getattr(ctx, "execute_tests", False)) if ctx is not None else False,
            "execute_install": bool(getattr(ctx, "execute_install", False)) if ctx is not None else False,
            "pr_facts": facts,
            "files_changed": files,
            "validated_findings": findings,
            "findings": findings,
            "sandbox_test_paths": bundle_tests,
            "repo": repo_name,
            "pr_head_sha": str(getattr(ctx, "pr_head_sha", "") or "") if ctx is not None else "",
            "number": getattr(ctx, "number", 0) if ctx is not None else 0,
        }
        from core.verification.execute import execute_tests_node

        with timed(timing, "sandbox"):
            try:
                ex_out = execute_tests_node(exec_state)
            except Exception:
                ex_out = {
                    "execution_report": {
                        "skipped": True,
                        "skip_reason": "checkout_failed",
                    }
                }
        execution = dict(ex_out.get("execution_report") or {})
        if ex_out.get("validated_findings"):
            findings = list(ex_out.get("validated_findings") or findings)
        # Execution is evidence, never a finding filter.  In particular, a
        # green suite does not disprove a missing-test or behavioural finding.
        from core.review.finding import ExecutionEvidence
        evidence = _execution_evidence(execution)
        for rf in review_findings:
            rf.execution = evidence
            trace.keep(rf.candidate_id or "?", "sandbox", None, rf.line)
        for comment in comments:
            comment.tests_run = evidence.status not in ("NOT_RUN", "SKIPPED")
        _log_sandbox(execution)

        healthy_statuses = {"VALID_CANDIDATES", "VALID_EMPTY", "LEGACY"}
        unhealthy = [r for r in agent_runs if r.get("status") not in healthy_statuses]
        ratio, low = coverage_score(
            coverage, classification=classif, files_changed=files
        )
        pipeline_health = {
            "healthy": not unhealthy,
            "agent_runs": len(agent_runs),
            "unhealthy_runs": len(unhealthy),
            "unhealthy_statuses": [str(r.get("status")) for r in unhealthy],
            "coverage_ratio": ratio,
            "coverage_adequate": not low,
        }
        inspection = collect_inspection(units, bundles, agent_runs)
        unresolved = unresolved_hypotheses(agent_runs, candidates, dropped)
        unresolved.extend(getattr(ctx, "carried_findings", []))
        all_failed = bool(agent_runs) and all(r.get("status") not in healthy_statuses | {"PARTIAL"} for r in agent_runs)
        health = ReviewHealth(status="failed" if all_failed else "partial" if unhealthy else "completed",
            stages=[StageOutcome(stage=f"bundle:{r['bundle_id']}", status="degraded" if r.get("status") == "PARTIAL" else "failed" if r in unhealthy else "succeeded",
                                 code=str(r.get("status"))) for r in agent_runs])
        health.stages.extend(self.stage_errors)
        if self.stage_errors and health.status == "completed":
            health.status = "partial"
        if getattr(impact_index, 'trace', None):
            emit('graph.context', queries=impact_index.trace)
        intake_omissions = list(getattr(ctx, "intake_omissions", []) or [])
        if prepared_pr:
            from core.input.preparation import preparation_gaps
            for gap in preparation_gaps(getattr(ctx, 'source_preparation', {})):
                if gap not in intake_omissions:
                    intake_omissions.append(gap)
        if intake_omissions and health.status == "completed":
            health.status = "partial"
        unresolved.extend(intake_omissions)
        if semantic_context is not None:
            unresolved.extend({"reason": reason, "stage": "semantic_context"}
                              for reason in semantic_context.unresolved_context)
        for run in agent_runs:
            for assessment in run.get("contract_assessments") or []:
                for gap in assessment.get("missing_evidence") or []:
                    unresolved.append({"stage": "contract_assessment", "bundle_id": run.get("bundle_id"),
                                       "unit_id": assessment.get("unit_id"), "reason": gap})
            for rejection in run.get("semantic_rejections") or []:
                unresolved.append({"stage": "semantic_proof", "bundle_id": run.get("bundle_id"), **rejection})
            for call in run.get("tool_calls") or []:
                observation = call.get("result") or {}
                if observation.get("truncated") or observation.get("error"):
                    unresolved.append({"stage": "tool_context", "bundle_id": run.get("bundle_id"),
                                       "reason": "incomplete_tool_observation", "evidence_id": call.get("id"),
                                       "tool": call.get("request", {}).get("tool"),
                                       "path": observation.get("path") or call.get("request", {}).get("path"),
                                       "side": observation.get("side"), "scope": observation.get("scope"),
                                       "error": observation.get("error"),
                                       "unresolved_dependencies": observation.get("unresolved_dependencies", []),
                                       "limitation": "Bounded observation; assess relevance to each claimed contract."})
        requirement_assessments, requirement_investigations, requirement_evidence = [], [], []
        source_observations = []
        if requirement_runs:
            from core.intent.adjudication import adjudicate_requirements
            requirement_outcome = adjudicate_requirements(requirement_runs, review_findings)
            requirement_assessments = requirement_outcome.assessments
            requirement_investigations = requirement_outcome.investigations
            requirement_evidence = requirement_outcome.evidence
            source_observations = requirement_outcome.observations
            for run in requirement_runs:
                if run.status == "error":
                    health.stages.append(StageOutcome(stage=f"requirement:{run.requirement.id}", status="failed", code="invalid_or_failed_assessment"))
                    if health.status == "completed":
                        health.status = "partial"
        elif intent is not None and requirement_strategy == "link" and not static_only:
            from core.intent.service import assess_verified_findings
            def complete_requirement(prompt: str) -> str:
                self.budget.reserve(prompt, lane="verification")
                if self.verification_llm is not None or self.llm is not None:
                    return str((self.verification_llm or self.llm)(prompt))
                from core.gateway.gateway import AIGateway
                response = AIGateway().generate(prompt=prompt, capability="correctness_review",
                    agent_name="RequirementAssessor", temperature=0.0, max_tokens=64, retries=1, budget=self.budget, budget_lane="verification")
                self.verification_usage.append(response.telemetry.model_dump(mode="json"))
                return str(response.content or "")
            requirement_assessments, requirement_investigations, requirement_evidence = assess_verified_findings(
                intent, review_findings,
                ReviewTarget(head_sha=str(getattr(ctx, "pr_head_sha", "") or "")), complete_requirement,
            )
        elif intent is not None:
            from core.domain.review_contracts import RequirementAssessment
            requirement_assessments = [RequirementAssessment(requirement_id=item.id, status="not_assessed",
                reason="Requirement model assessment disabled") for item in intent.items]
        observation_index = {observation.id: observation for observation in source_observations}
        if evidence_view is not None:
            observation_index.update(evidence_view.observations)
        observation_index.update(source_verifier.observations)
        source_observations = list(observation_index.values())
        from core.domain.review_contracts import EvidenceRecord
        for record in source_verifier.records:
            health.stages.append(StageOutcome(stage=f"finding_verifier:{record.candidate_id}",
                status="succeeded" if record.status == "completed" else "degraded", code=record.status))
            if record.status != "completed" and health.status == "completed":
                health.status = "partial"
            if record.verdict != "supported":
                continue
            for finding in review_findings:
                if finding.candidate_id != record.candidate_id:
                    continue
                support_refs = [c.observation_id for c in record.decision.supporting_citations] if record.decision else [ref for ref in record.observation_refs if observation_index[ref].revision_side == "head"]
                for ref in support_refs:
                    observation = observation_index[ref]
                    eid = "EF-" + hashlib.sha256(f"{record.id}:{observation.id}".encode()).hexdigest()[:24]
                    if eid in finding.evidence_ids:
                        continue
                    requirement_evidence.append(EvidenceRecord(id=eid, kind="contract",
                        source_ref=f"{observation.path}:{observation.start_line}-{observation.end_line}",
                        content_hash=observation.excerpt_sha256, revision_sha=observation.revision_sha,
                        revision_side=observation.revision_side, observation_refs=(observation.id,),
                        supports_claim_refs=(finding.id,),
                        limitations=((f"Verification basis: {record.evidence_level}; actual execution scoped to admitted inputs, not general proof." if record.verification_method=="isolated_execution" else f"Verification basis: {record.evidence_level}; no execution or general proof."),)))
                    finding.evidence_ids.append(eid)
        unresolved.extend({"requirement_id": item.requirement_id, "reason": item.reason}
                          for item in requirement_assessments if item.status in {"unverified", "not_assessed"})
        from core.review.context_health import context_obligations, apply_context_health
        required_context = context_obligations(investigation_snapshot, inspection, agent_runs,
            queries=getattr(impact_index, 'context_queries', {}).values(),
            semantic_gaps=semantic_context.unresolved_context if semantic_context else (),
            requirement_runs=requirement_runs)
        apply_context_health(health, unresolved, required_context)
        with timed(timing, "policy"):
            reviewer_binding = reviewer_provenance(reviewer_start, capture_reviewer_identity())
            if reviewer_binding['status'] != 'stable':
                health.stages.append(StageOutcome(stage='reviewer_identity', status='degraded', code=reviewer_binding['status']))
                if health.status == 'completed':
                    health.status = 'partial'
                unresolved.append({'stage': 'reviewer_identity', 'reason': reviewer_binding['status']})
            outcome = evaluate_policy(health=health, coverage=inspection, findings=review_findings,
                unresolved=unresolved, execution=execution, classification=classif,
                persistence_changed=any(touches_persistence(unit) for unit in units),
                synchronization_changed=any(touches_synchronization(unit) for unit in units),
                verification_records=source_verifier.records,source_observations=source_verifier.observations.values())
        decision, policy_reason = outcome.decision, outcome.reasons[0]
        pipeline_health.update(healthy=health.status == "completed", status=health.status, inspection_ratio=inspection.inspection_ratio)
        timing.total_s = sum(
            timing.to_dict()[k] for k in timing.to_dict() if k != "total_s"
        )
        packed = int(coverage.get("units_packed") or 0)
        total = int(coverage.get("units_total") or 0)
        print(
            f"[Coverage] packed={packed} total={total} ratio={ratio:.2f} "
            f"low={str(low).lower()} (observational)"
        )
        print(f"[Review] Decision={decision} reason={policy_reason}")

        # Print pipeline trace summary
        ts = trace.summary()
        print(
            f"[Trace] candidates={ts.get('total_candidates', 0)} "
            f"final={ts.get('final_findings', 0)} "
            f"drop_reasons={ts.get('drop_reasons', {})}"
        )

        # Checkpoints retain their own capture bodies; canonical results store them once.
        for run in agent_runs:
            if 'source_observations' in run:
                run['source_observation_refs'] = [o['id'] for o in run.pop('source_observations')]
            derived = [o.model_dump(mode='json') for r in source_verifier.records if r.evidence_context
                       for c in candidates if c.candidate_id == r.candidate_id and c.bundle_id == run.get('bundle_id')
                       for o in r.evidence_context.origins if o.kind in {'hypothesis','contrast'}]
            run['candidate_origins'] = list({json.dumps(o,sort_keys=True):o for o in (*run.get('candidate_origins', ()), *derived)}.values())
        from core.review.investigation import finalize
        finalize(agent_runs,candidates,dropped,source_verifier.records,review_findings)
        from core.review.advisories import build_advisories
        advisories = build_advisories(agent_runs, source_observations, evidence_view, source_verifier.records)
        result = ReviewResult(
            **({'run_id':self.executable_verifier.review_id} if self.executable_verifier is not None else {}),
            decision=decision,
            policy_reason=policy_reason,
            comments=comments,
            dropped=dropped,
            bundles=bundles,
            coverage=coverage,
            execution=execution,
            findings=review_findings,
            pipeline_trace=trace,
            timing=timing,
            agent_runs=agent_runs,
            pipeline_health=pipeline_health,
            target=ReviewTarget(repo=repo_name, number=int(getattr(ctx, "number", 0) or 0),
                head_sha=str(getattr(ctx, "pr_head_sha", "") or ""),
                base_sha=str(getattr(ctx, "pr_base_sha", "") or ""),
                comparison_base_sha=str(verification_snapshot.comparison_base_sha or "") if verification_snapshot else "",
                diff_sha256=hashlib.sha256(diff.encode()).hexdigest()),
            health=health, inspection=inspection, unresolved=unresolved,
            approval_eligible=outcome.approval_eligible, policy_reasons=outcome.reasons,
            provenance={**_provenance(self.agent, reviewer_binding),
                        **({'repository_readiness': ready} if ready else {}),
                        **({'operational_status': self.budget.cancellation_reason.upper()}
                           if self.budget.cancellation_reason in ('graph_treatment_unavailable','financial_admission_denied') else {}),
                        'policy_inputs':{'classification':classif,'persistence_changed':any(touches_persistence(u) for u in units),
                            'synchronization_changed':any(touches_synchronization(u) for u in units)}, "budget": self.budget.to_dict(),
                        "investigation_source": "git_snapshot" if investigation_snapshot is not None else "unavailable" if prepared_pr else "legacy_checkout",
                        "model_calls": [*getattr(self.agent, "usage_records", []), *self.verification_usage],
                        "work_timing": {
                            "provider_wait_seconds_by_lane": self.budget.provider_wait_by_lane(),
                            "verification_wall_seconds": timing.verify_s,
                            "retrieval_active_seconds": local_budget.active_seconds if investigation_snapshot is not None else None,
                            "retrieval_seconds_by_stage": dict(local_budget.work_seconds) if investigation_snapshot is not None else {},
                            "investigation_wall_seconds": sum(
                                p.get("wall_seconds", 0) for run in agent_runs for p in run.get("proof_runs", ())
                            ),
                        },
                        **({'optional_graph_context': {
                            'treatment': 'contextual_leads_only', 'queries': impact_index.trace,
                            'profile': retrieval if optional_snapshot_graph else 'lexical',
                            'artifacts': getattr(impact_index.graph, 'availability', {}),
                            'status': ('disabled' if not optional_snapshot_graph else
                                       'degraded' if impact_index.graph is None or any(
                                           a['status'] == 'degraded' for a in impact_index.graph.availability.values())
                                       else 'loaded' if impact_index.graph.availability else 'not_requested'),
                            'adaptive': {'cache_hits':impact_index.cache_hits, 'expansions':impact_index.budget.expansions,
                                         'limits':[impact_index.budget.max_queries, impact_index.budget.max_spans, impact_index.budget.max_chars],
                                         'depth':impact_index.budget.graph_depth},
                            'retrieval': {key: getattr(impact_index.budget, key) for key in ('queries','spans','chars')}}}
                           if hasattr(impact_index, 'trace') else {}),
                        "context_obligations": required_context,
                        "requirement_strategy": requirement_strategy,
                        "requirement_runs": [run.to_dict() for run in requirement_runs],
                        "finding_verifier_mode": self.finding_verifier_mode,
                        "finding_source_rules": self.finding_source_rules,
                        "source_preparation": getattr(ctx, "source_preparation", None),
                        **({"verification_snapshot_id": verification_snapshot.id,
                            "verification_snapshot": verification_snapshot.model_dump(mode="json")}
                           if verification_snapshot else {}),
                        **({"input_snapshot": investigation_snapshot.model_dump(), "snapshot_id": investigation_snapshot.id,
                            "source_input_id": investigation_snapshot.source_id}
                           if investigation_snapshot is not None else {})},
            intent_sources=[intent.source] if intent is not None else [],
            requirements=intent.requirements if intent is not None else [],
            requirement_assessments=requirement_assessments,
            investigations=requirement_investigations, evidence=requirement_evidence,
            source_observations=source_observations,
            finding_verifications=list(source_verifier.records),
            advisories=advisories,
        )
        record_result(result)
        return result


def _provenance(agent: Any, identity=None) -> dict:
    from core.agent.bundle_agent import PROMPT_VERSION, LEGACY_PROMPT_VERSION
    from config import settings
    from core.review.checkpoints import capture_reviewer_identity, reviewer_provenance
    if identity is None:
        captured = capture_reviewer_identity()
        identity = reviewer_provenance(captured, captured)
    commit = identity['git_commit'] if identity['status'] == 'stable' else ''
    dirty = identity['git_dirty'] if identity['status'] == 'stable' else None
    if identity['status'] == 'stable' and identity.get('source_git_status') == 'differs':
        dirty = True
    elif dirty is False and identity.get('source_git_status') != 'matches':
        dirty = None
    import os
    records = list(getattr(agent, "usage_records", []) or [])
    model = records[-1]["model"] if records else ((os.environ.get("OPENAI_MODEL") or settings.openai_model)
        if settings.llm_backend == "openai" else settings.ollama_model)
    protocol = getattr(agent, "discovery_protocol", "custom")
    return {"reviewer_commit": commit, "dirty": dirty, "reviewer_identity": identity,
            "prompt_version": LEGACY_PROMPT_VERSION if protocol == "legacy" else PROMPT_VERSION,
            "discovery_protocol": protocol,
            "provider": getattr(settings, "llm_backend", "ollama"),
            "model": model, "model_calls": records}


def _execution_evidence(execution: Dict[str, Any]):
    """Translate legacy execution reports into per-finding evidence."""
    from core.review.finding import ExecutionEvidence

    skipped = bool(execution.get("skipped", True))
    reason = str(execution.get("skip_reason") or "")
    if skipped:
        status = "TIMEOUT" if reason == "timeout" else (
            "INSTALL_FAILED" if "install" in reason else "SKIPPED"
        )
    elif execution.get("exit_code") == 0 and not execution.get("failed"):
        status = "PASSED"
    else:
        status = "FAILED"
    return ExecutionEvidence(
        status=status,
        sandbox=False,
        environment=str(execution.get("python_env") or execution.get("env") or ""),
        command=str(execution.get("cmd") or ""),
        exit_code=execution.get("exit_code"),
        passed=execution.get("passed"),
        failed=execution.get("failed"),
        duration_seconds=execution.get("elapsed_s"),
        failed_tests=list(execution.get("failed_names") or []),
    )
