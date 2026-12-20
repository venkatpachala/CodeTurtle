"""Replay frozen provider bytes, never model inference or target execution.

The qualification sandbox supplies the immutable 00C files at their original
paths. This development-only test is skipped when those artifacts are absent.
"""
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import importlib
from pathlib import Path
from threading import Thread
from types import SimpleNamespace
import time
import uuid

import pytest

from config import settings
from core.input.snapshot import GitSnapshotProvider
from core.intent.service import load_intent
from core.review.diagnostics import ReviewDiagnostics, capture
from core.runtime.review_runtime import ReviewRuntime
from core.verification.diff_index import build_diff_index

FROZEN = Path("/phase00c/cases")
pytestmark = pytest.mark.skipif(not FROZEN.is_dir(), reason="requires preserved 00C replay sandbox mounts")


def assert_and_project_context_health(current, original, snapshot, case):
    """Only independently checked 02D accounting may differ from frozen results."""
    ledger = current['provenance'].pop('context_obligations')
    assert ledger and all(row['snapshot_id'] == snapshot.id for row in ledger)
    for row in ledger:
        assert row['status'] in {'satisfied','unavailable','ambiguous','clipped','deferred','unresolved'}
        if row['side'] == 'comparison':
            assert row['base_sha'] == snapshot.base_sha and row['head_sha'] == snapshot.head_sha
        else:
            assert row['revision_sha'] == snapshot.revision(row['side'])
    gaps = [row for row in ledger if row['status'] != 'satisfied']
    if gaps:
        assert current['health']['status'] in {'partial', 'failed', 'skipped'}
    stages = [row for row in current['health']['stages'] if row['stage'] == 'required_context']
    assert len(stages) == 1
    assert stages[0]['status'] == ('degraded' if gaps else 'succeeded')
    assert stages[0]['code'] == ('required_context_unresolved' if gaps else 'bounded_obligations_satisfied')
    added = [row for row in current['unresolved'] if row.get('stage') == 'required_context']
    assert added == [dict(row, stage='required_context') for row in gaps]
    current['unresolved'] = [row for row in current['unresolved'] if row.get('stage') != 'required_context']
    for run in current['agent_runs']:
        rows = run.pop('context_obligations', [])
        assert all(row['snapshot_id'] == snapshot.id and row['bundle_id'] == run['bundle_id'] for row in rows)
    current['health']['stages'] = [row for row in current['health']['stages'] if row['stage'] != 'required_context']
    original['health']['stages'] = [row for row in original['health']['stages']
        if not (row['stage'] == 'graph' and row['code'] == 'graph_unavailable')]
    # C04's pre-existing unresolved requirement was the one completed-health hole.
    # Its decision/approval and all verification/disposition data stay exact.
    assert current['decision'] == original['decision']
    assert current['approval_eligible'] == original['approval_eligible']
    if case == 'C04':
        assert gaps and current['health']['status'] == 'partial' and original['health']['status'] == 'completed'
        assert current['pipeline_health']['status'] == 'partial' and not current['pipeline_health']['healthy']
        assert current['policy_reasons'] == ['partial_analysis', *original['policy_reasons']]
        assert current['policy_reason'] == 'partial_analysis'
        current['health']['status'] = original['health']['status']
        current['pipeline_health'].update(status=original['pipeline_health']['status'], healthy=original['pipeline_health']['healthy'])
        current['policy_reasons'] = current['policy_reasons'][1:]
        current['policy_reason'] = original['policy_reason']
    else:
        assert current['health']['status'] == original['health']['status']


def normalize_historical(value):
    """Only historical clocks, random run IDs and reviewer identity may differ."""
    value = json.loads(json.dumps(value))
    value['provenance'].pop('reviewer_identity', None)  # 01D binding independently validated below.
    # 01C adds backend accounting only; asserted independently before comparison.
    for key in ("verification_work", "max_verification_attempts", "max_verification_survivors",
                "provider_attempts", "provider_successes", "provider_failures", "gateway_failures"):
        value['provenance']['budget'].pop(key, None)
    if value['schema_version'] == '2.6':
        value['schema_version'] = '2.5'
        for req in value['requirements']:
            req.pop('paths', None); req.pop('context_paths', None)
        for run in value['agent_runs']:
            run.pop('source_observations', None)
            run.pop('candidate_origins', None)
            run.pop('source_observation_refs', None)
            for proof in run.get('proof_runs', ()):
                proof.pop('evidence_gaps', None)
            for hyp in run.get('hypotheses', ()):
                hyp.pop('evidence_context', None)
        for row in value['dropped']:
            row.pop('evidence_context', None)
        for record in value['finding_verifications']:
            record.pop('evidence_context', None)
            record.pop('evidence_gaps', None)
    # Prompt digests intentionally differ for the two approved evidence additions.
    for record in value['finding_verifications']:
        for attempt in record['attempts']:
            attempt.pop('prompt_sha256', None)
    if value["schema_version"] == "2.5":
        value["schema_version"] = "2.4"  # Approved output version change only.
        for record in value["finding_verifications"]:
            assert record["assessment"] and record["behavior"]
            for key in ("behavior","assessment","raw_claim_sha256","heuristic_check","heuristic_id","raw_claim_encoding"):
                record.pop(key,None)
            for attempt in record["attempts"]:
                assert attempt["assessment"] and attempt["response_sha256"]
                for key in ("stage","assessment","response_sha256","response_characters","retained_sha256","response_clipped"):
                    attempt.pop(key)
        for run in value["agent_runs"]:
            for row in run["contract_assessments"]:
                row.pop("assessment",None)
            for row in run["proof_runs"]:
                row.pop("assessment",None)
                row.pop("attempts",None)
        for run in value["provenance"]["requirement_runs"]:
            run.pop("assessment")
            for response in run["responses"]:
                response.pop("assessment",None)
                response.pop("capture",None)
        for row in value["dropped"]:
            row.pop("assessment",None)
    value.pop("run_id")
    value.pop("timing")
    value["provenance"].pop("reviewer_commit")
    value["provenance"].pop("dirty")
    value["provenance"]["budget"].pop("elapsed_seconds")
    value["provenance"]["budget"].pop("prompt_chars")
    for row in value["provenance"]["model_calls"]:
        row.pop("timestamp")
        row.pop("latency")
        row.pop("prompt_characters", None)
        # Additive03C request identity is checked before projecting historical
        # result shape; the normal SDK still sends exact archived prompt/schema.
        prepared=row.pop("prepared_request_sha256",None)
        if "token_count" in row:
            counted=row.pop("token_count")
            assert isinstance(prepared,str) and len(prepared)==64
            assert set(prepared)<=set("0123456789abcdef")
            assert counted == {"status":"unavailable","tokens":None,
                "method":"model_tokenizer_and_server_template_unqualified",
                "request_id":prepared,"identity":None}
    for row in value["agent_runs"]:
        row.pop("latency_ms")
    for row in value["intent_sources"]:
        row.pop("captured_at")
    return value


@pytest.mark.parametrize("case", [f"C{i:02}" for i in range(1, 7)])
def test_frozen_native_requests_and_results_are_identical_with_diagnostics(case, monkeypatch):
    # Historical protocol control only: retain the accepted pre03A selection
    # projection so frozen provider replies are never replayed against new inputs.
    # Actual03A request retention is evaluated separately on frozen synthetic pairs.
    changes_module = importlib.import_module('core.intelligence.changes')
    original_build = changes_module.build_change_context
    def historical_projection(*args, **kwargs):
        context = original_build(*args, **kwargs)
        rows = []
        for change in context.changes:
            data = change.model_dump(exclude={'base_end_line','head_end_line','changed_calls'})
            rows.append(SimpleNamespace(path=change.path,model_dump=lambda data=data:dict(data)))
        return SimpleNamespace(changes=rows,limitations=context.limitations,unresolved_context=context.unresolved_context)
    monkeypatch.setattr(changes_module,'build_change_context',historical_projection)
    # 03B changes packing/spans. Replay the pinned accepted03A implementations
    # for this historical protocol control; current03B requests are independently
    # tested through the normal SDK with scripted responses, not archived answers.
    from importlib import util as import_util
    import sys
    def accepted_module(name, relative):
        path=Path('/accepted03a')/relative
        assert path.is_file(), 'historical replay requires accepted03A readonly projection'
        spec=import_util.spec_from_file_location(name,path)
        module=import_util.module_from_spec(spec);sys.modules[name]=module
        spec.loader.exec_module(module)
        return module
    # Post03C changes the final wire protocol and expectation gating. Archived
    # answers remain a historical control ONLY against the pinned old verifier
    # and its original schema; never present them as answers to changed requests.
    old_pure=accepted_module('core.verification._03a_replay_pure','core/verification/pure_contract.py')
    monkeypatch.setattr(importlib.import_module('core.verification.pure_contract'),'supported_transition',old_pure.supported_transition)
    old_requirements=accepted_module('core.intent._03a_replay_requirements','core/intent/investigator.py')
    monkeypatch.setattr(importlib.import_module('core.intent.investigator'),'RequirementInvestigator',old_requirements.RequirementInvestigator)
    old_verifier=accepted_module('core.verification._03a_replay_verifier','core/verification/source_verifier.py')
    monkeypatch.setattr(importlib.import_module('core.verification.source_verifier'),
                        'SourceFindingVerifier',old_verifier.SourceFindingVerifier)
    from core.domain.finding_verification import FindingDecision
    monkeypatch.setattr(importlib.import_module('core.verification.citation_catalog'),
                        'selection_schema',lambda prompt: FindingDecision)
    old_semantic=accepted_module('core.agent._03a_replay_semantic','core/agent/semantic.py')
    old_impact=accepted_module('core.input._03a_replay_impact','core/input/impact.py')
    monkeypatch.setattr(importlib.import_module('core.agent.semantic'),'run_semantic',old_semantic.run_semantic)
    monkeypatch.setattr(importlib.import_module('core.input.impact').SnapshotImpactIndex,'_search',old_impact.SnapshotImpactIndex._search)
    gateway = importlib.import_module("core.gateway.gateway")
    class Clock:
        @staticmethod
        def now(tz=None):
            return datetime(2026, 12, 17, tzinfo=tz)
    monkeypatch.setattr(gateway, "datetime", Clock)
    monkeypatch.setattr(importlib.import_module("core.intent.service"), "datetime", Clock)
    monkeypatch.setattr(time, "monotonic", lambda: 1000.0)
    monkeypatch.setattr(time, "time", lambda: 1000.0)
    monkeypatch.setattr(time, "perf_counter", lambda: 1000.0)
    # Dataclass default_factory retains its original callable after monkeypatch.
    from core.review.budget import ReviewBudget
    monkeypatch.setattr(importlib.import_module("core.runtime.review_runtime"), "ReviewBudget",
                        lambda: ReviewBudget(started=1000.0))
    monkeypatch.setattr(uuid, "uuid4", lambda: uuid.UUID(int=1))
    for key, val in {"ollama_model":"qwen2.5-coder:7b", "llm_backend":"ollama", "ollama_context_tokens":8192,
                     "rules_enabled":True, "verification_enabled":True, "graphify_enabled":False,
                     "neo4j_enabled":False, "execute_tests":False, "execute_install":False,
                     "execute_network":False}.items():
        monkeypatch.setattr(settings, key, val)
    original = json.loads((FROZEN / case / "result.json").read_text())
    exchanges = []
    for path in sorted((FROZEN / case / "wire").glob("*/request.json")):
        exchanges.append((json.loads(path.read_text()), (path.parent / "response.bin").read_bytes()))
    state = {"index": 0, "errors": [], "requests": []}

    def compatible_request(request, expected):
        request = json.loads(json.dumps(request))
        if request == expected:
            content = expected['messages'][0]['content']
            original_package = json.loads(content.split('\nPACKAGE\n',1)[1])
            return not ('source_spans' in original_package or 'required_checked_trigger' in original_package)
        content = request['messages'][0]['content']
        old_content = expected['messages'][0]['content']
        if '\nPACKAGE\n' not in content or '\nPACKAGE\n' not in old_content:
            return False
        system, raw = content.split('\nPACKAGE\n', 1)
        old_system, old_raw = old_content.split('\nPACKAGE\n', 1)
        package, original_package = json.loads(raw), json.loads(old_raw)
        # Only semantic proof and generic final verification may receive additions.
        if not ('source_spans' in original_package or 'required_checked_trigger' in original_package):
            return False
        packet = package.pop('evidence_context', None)
        assert packet and packet['original_requirements'] and not any(g['required'] for g in packet['gaps'])
        candidate_path = original_package.get('path') or original_package['candidate']['file']
        applicable = [item for item in intent.items if candidate_path in item.paths]
        assert packet['original_requirements'] == [dict(requirement=item.model_dump(mode='json'),
            source_id=intent.source.id, source_hash=intent.source.content_hash, authority='authoritative') for item in applicable]
        from core.review.evidence_transport import EvidenceView, digest
        from core.domain.observations import SourceObservation
        from core.intelligence.behavior import build_behavior_context
        authenticated = EvidenceView(provider,snapshot,intent=intent)
        allowed = tuple(dict.fromkeys([candidate_path, *[p for item in applicable for p in (*item.paths,*item.context_paths)]]))
        for item in packet['bounded_calculations']:
            ref = item['reference']
            groups = build_behavior_context(provider,snapshot,[ref['path']])
            assert any(g['path'] == ref['path'] and g['base_sha256'] == ref['base_sha256'] and
                g['head_sha256'] == ref['head_sha256'] and any(f['id'] == ref['fact_id'] and digest(f) == ref['fact_sha256'] for f in g['examples']) for g in groups)
        assert all(o['snapshot_id'] == snapshot.id and o['role'] == 'allegation_origin' for o in packet['origins'])
        if 'source_spans' in original_package:
            added = package.pop('context_observations')
            assert added and all(authenticated.authenticate(SourceObservation.model_validate(o), allowed) for o in added)
            required_paths = {candidate_path, *[p for item in applicable for p in item.context_paths]}
            expected_pairs = {(p,side) for p in required_paths for side in ('base','head')}
            assert expected_pairs <= {(o['path'],o['revision_side']) for o in added}
            assert expected_pairs <= {(o['path'],o['side']) for o in packet['source_observation_refs']}
            for obs in added:
                if obs['path'] in required_paths:
                    assert obs['text'] == '\n'.join(provider.read(snapshot,obs['path'],obs['revision_side']).content.decode('utf-8').splitlines())
        else:
            for side in ('head', 'base'):
                name = side + '_observations'
                assert package[name][:len(original_package[name])] == original_package[name]
                extra = package[name][len(original_package[name]):]
                assert all(authenticated.authenticate(SourceObservation.model_validate({k:v for k,v in o.items() if k != 'numbered_lines'}), allowed) for o in extra)
                package[name] = package[name][:len(original_package[name])]
        assert package == original_package and system == old_system
        request['messages'][0]['content'] = old_content
        return request == expected

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass
        def do_POST(self):
            request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            state["requests"].append(request)
            i = state["index"]
            state["index"] += 1
            if i >= len(exchanges) or not compatible_request(request, exchanges[i][0]) or self.path != "/api/chat":
                state["errors"].append(dict(index=i, request=request))
                self.send_error(500, "replay mismatch")
                return
            data = exchanges[i][1]
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    monkeypatch.setattr(settings, "ollama_base_url", f"http://127.0.0.1:{server.server_port}")
    outputs, diagnostics = [], None
    try:
        for mode in ("off", "record", "broken"):
            state.update(index=0, errors=[], requests=[])
            intent = load_intent(Path(f"/inputs/{case}/requirements.json"))
            config = {"analysis_mode":"model", "intent_hash":intent.source.content_hash,
                      "provider":"ollama", "model":"qwen2.5-coder:7b",
                      "prompt_version":"semantic-contract-v11-source-spans", "rules_enabled":True,
                      "ollama_context_tokens":8192, "verification_enabled":True,
                      "requirement_strategy":"investigate", "max_requirements":8, "bundle_max":4, "agent_max_steps":4}
            # The local CLI's config uses BundleAgent.PROMPT_VERSION, not the effective protocol label.
            from core.agent.bundle_agent import PROMPT_VERSION
            config["prompt_version"] = PROMPT_VERSION
            provider = GitSnapshotProvider(Path(f"/inputs/{case}/repo"))
            frozen = original["provenance"]["input_snapshot"]
            snapshot = provider.resolve(frozen["base_sha"], frozen["head_sha"], config=config)
            assert snapshot.model_dump() == frozen
            diff = provider.diff(snapshot)
            context = SimpleNamespace(repo="", number=0, repo_dir="", files_changed=sorted(build_diff_index(diff).files),
                full_diff=diff, pr_head_sha=snapshot.head_sha, pr_base_sha=snapshot.base_sha,
                review_snapshot=snapshot, input_provider=provider, review_intent=intent,
                requirement_strategy="investigate", max_requirements=8, analysis_mode="model",
                repo_cfg=SimpleNamespace(bundle_max=4, agent_max_steps=4), checkpoint_dir=None, carried_findings=[])
            trace = None if mode == "off" else ReviewDiagnostics("00d-replay", case, capture_responses=True)
            if mode == "broken":
                def fail(*args, **kwargs):
                    raise RuntimeError("failed diagnostic recorder")
                trace.record = fail
            with capture(trace):
                result = ReviewRuntime().run(context)
            result.provenance["analysis_mode"] = config["analysis_mode"]  # Existing CLI postprocessing.
            assert state["index"] == len(exchanges) and not state["errors"], state["errors"]
            outputs.append(result.to_dict())
            from tests.artifact_root import artifact_root
            artifact_root().joinpath(f"{case}-{mode}-result.json").write_text(json.dumps(outputs[-1], indent=2))
            if mode == "record":
                diagnostics = trace.to_dict()
                from tests.artifact_root import artifact_root
                artifact_root().joinpath(f"{case}-diagnostics.json").write_text(json.dumps(diagnostics, indent=2))
        def differences(a, b, path=""):
            if isinstance(a, dict) and isinstance(b, dict):
                return [s for key in a.keys() | b.keys() for s in differences(a.get(key), b.get(key), f"{path}.{key}")]
            if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
                return [s for i, (x, y) in enumerate(zip(a, b)) for s in differences(x, y, f"{path}[{i}]")]
            return [] if a == b else [path]
        assert outputs[0] == outputs[1] == outputs[2], differences(outputs[0], outputs[1])
        from core.review.checkpoints import reviewer_identity, validate_reviewer_provenance
        validate_reviewer_provenance(outputs[0]['provenance'], reviewer_identity())
        accounting = outputs[0]['provenance']['budget']
        assert accounting['provider_attempts'] == accounting['provider_successes'] == len(exchanges)
        assert accounting['provider_failures'] == accounting['gateway_failures'] == 0
        assert accounting['max_verification_attempts'] == accounting['max_verification_survivors'] == 3
        attempts = 1 if case in {'C01', 'C03', 'C05'} else 0
        assert accounting['verification_work'] == dict(admitted=attempts, attempted=attempts,
            survivors=0, refuted=0, unresolved=0, failed=attempts, deferred=0, exhausted=0,
            verified=0, deterministic=0)
        if case in {"C01","C03"}:
            final=outputs[0]["finding_verifications"][0]
            assert final["assessment"]["reported_conclusion"]=="refuted"
            assert final["assessment"]["protocol_status"]=="relational_invalid"
            assert final["assessment"]["disposition"]=="invalid"
            assert outputs[0]["provenance"]["requirement_runs"][0]["assessment"]["disposition"]=="unresolved"
        if case=="C02":
            proof=outputs[0]["agent_runs"][0]["proof_runs"][0]
            assert proof["assessment"]["work_status"]=="completed"
            assert proof["assessment"]["reported_conclusion"]=="violation_refuted"
            assert proof["assessment"]["semantic_check"]=="not_established"
            assert proof["assessment"]["disposition"]=="unresolved"
        if case=="C05":
            behavior=outputs[0]["finding_verifications"][0]["behavior"]
            assert behavior["trigger_kind"]=="unknown" and behavior["inputs_json"] is None
            assert behavior["raw_trigger"]=='len(text.encode("utf-8")) <= limit'
        actual_lengths = [len(r['messages'][0]['content']) for r in state['requests']]
        assert [c['prompt_characters'] for c in outputs[0]['provenance']['model_calls']] == actual_lengths
        delta = sum(actual_lengths) - sum(len(r['messages'][0]['content']) for r, _ in exchanges)
        assert outputs[0]['provenance']['budget']['prompt_chars'] - original['provenance']['budget']['prompt_chars'] == delta
        # New canonical captures are intentional; every archived capture remains exact.
        old_ids = {o['id'] for o in original['source_observations']}
        current = json.loads(json.dumps(outputs[0]))
        current_obs = {o['id']:o for o in current['source_observations']}
        assert all(current_obs[o['id']] == o for o in original['source_observations'])
        current['source_observations'] = [o for o in current['source_observations'] if o['id'] in old_ids]
        original = json.loads(json.dumps(original))
        assert_and_project_context_health(current, original, snapshot, case)
        assert normalize_historical(current) == normalize_historical(original), differences(normalize_historical(current), normalize_historical(original))
        assert diagnostics["status"] == "recorded", diagnostics
        events = diagnostics["events"]
        assert sum(e['event'] == 'provider.attempt' for e in events) == accounting['provider_attempts']
        assert sum(e['event'] == 'provider.succeeded' for e in events) == accounting['provider_successes']
        assert sum(e['event'] == 'verification.started' for e in events) == accounting['verification_work']['attempted']
        assert sum(e['event'] == 'verification.finished' for e in events) == accounting['verification_work']['attempted']
        assert sum(e['event'] == 'verification.deferred' for e in events) == accounting['verification_work']['deferred']
        requests = [e for e in events if e["event"] == "model.request"]
        responses = [e for e in events if e["event"] == "model.response"]
        assert len(requests) == len(responses) == len(exchanges)
        assert all(e["case_id"] == case and e["snapshot_id"] == snapshot.id for e in events)
        assert all(e["semantic_consistency"] == "unknown" for e in responses)
        assert [e["usage"]["prompt_tokens"] for e in events if e["event"] == "provider.succeeded"] == [
            json.loads(raw.splitlines()[-1])["prompt_eval_count"] for _, raw in exchanges]
        assert len([e for e in events if e["event"] == "provider.attempt"]) == len(exchanges)
        if case in {"C01", "C03"}:
            rejected = [e for e in events if e["event"] == "validation.rejected" and e["stage"] == "verification:final"]
            assert len(rejected) == 2 and all(e["category"] == "relational" for e in rejected)
            assert all(next(e["sequence"] for e in responses if e["request_id"] == r["request_id"]) < r["sequence"] for r in rejected)
        if case == "C02":
            proof = next(e for e in responses if e["stage"] == "semantic_proof")
            assert proof["field_lengths"]["reason"] == 240
            package = next(e for e in requests if e["stage"] == "semantic_proof")
            assert "explicit_requirements" not in package["package_keys"]
            assert any(s["path"] == "client.py" for s in package["source_inventory"])
            assert len([e for e in events if e["event"] == "validation.rejected" and e["category"] == "citation"]) == 2
        if case == "C05":
            assert any(e["event"] == "contract.interpreted" and e["expected_side"] == "head" for e in events)
            assert any(e.get("model_states", {}).get("verdict") == "supported" for e in responses)
        from tests.artifact_root import artifact_root
        artifact_dir = artifact_root()
        (artifact_dir / f"{case}-diagnostics.json").write_text(json.dumps(diagnostics, indent=2))
        (artifact_dir / f"{case}-replay.json").write_text(json.dumps(outputs[1], indent=2))
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
