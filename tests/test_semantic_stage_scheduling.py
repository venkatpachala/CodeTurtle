"""Deterministic scheduling checks on the canonical semantic agent."""

import json
from types import SimpleNamespace

import pytest

from config import Settings
from core.agent.bundle_agent import BundleAgent
from core.input.preparation import prepare_pr_snapshot
from core.repository_knowledge.retrieval_profile import development_budget
from core.review.budget import AdmissionAdvice, ReviewBudget
from core.review.evidence_transport import EvidenceView
from core.runtime.review_runtime import ReviewRuntime
from tests.test_context_questions import setup_case
from tests.test_gateway_http import ollama_server
from tests.test_input_snapshot import repository
from tests.test_repository_exploration import request
from tests.test_semantic_review import assessment
from tests.test_source_finding_verifier import verification_case


@pytest.mark.parametrize("proof_affordable", [True, False])
def test_ready_proof_precedes_remaining_discovery(tmp_path, proof_affordable, monkeypatch):
    _, snapshot, bundle, tools, _ = setup_case(
        tmp_path, 'def accept(x):\n    return 3\n', 'def accept(x):\n    return 4\n', {},
    )
    tools.evidence_view = EvidenceView(tools.provider, snapshot)
    tools.impact.budget = development_budget(Settings())
    original = bundle.units[0]
    bundle.units = [original, *(replace_unit(original, f'extra-{i}') for i in range(1, 5))]
    seen = []

    def respond(prompt):
        packet = json.loads(prompt.split('\nPACKAGE\n', 1)[1])
        if 'units' not in packet:
            seen.append('proof')
            return json.dumps(dict(conclusion='unresolved', reason='expectation unavailable',
                                   base=None, head=None, missing_evidence=['authority']))
        rows = []
        for item in packet['units']:
            row = assessment(item['unit_id'], regression=item['unit_id'] == original.id)
            if row['hypothesis']:
                row['hypothesis'] = dict(symbol='accept', trigger='accept(0)',
                                         expected=dict(kind='literal', property='return', value='3'),
                                         suspected=dict(kind='literal', property='return', value='4'))
            rows.append(row)
        seen.append('discovery')
        return json.dumps({'assessments': rows})

    agent = BundleAgent(llm=respond, discovery_protocol='semantic', max_steps=4)
    agent.budget = ReviewBudget()
    if not proof_affordable:
        monkeypatch.setattr(agent.budget, "assess",
                            lambda *_args, **_kwargs: AdmissionAdvice(False, "spend_lane_limit"))
    result = agent.run_result(bundle, tools)
    if not proof_affordable:
        assert len(seen) >= 2 and set(seen) == {"discovery"}
        assert result.proof_runs[0]["status"] == "budget_exhausted"
        assert result.proof_runs[0]["admission_advice"][0]["reason"] == "spend_lane_limit"
        assert not result.candidates
        assert "investigation" not in agent.budget.calls_by_lane
        return
    assert seen[:2] == ['discovery', 'proof']
    assert 'discovery' in seen[2:]
    assert len(result.hypotheses) == len(result.proof_runs) == 1
    assert not result.candidates


def replace_unit(unit, uid):
    return unit.model_copy(update={'id': uid})


@pytest.mark.parametrize("available", [True, False])
def test_discovery_source_request_to_independent_verification(repository, verification_case, ollama_server, available):
    root, _ = repository
    if available:
        (root / "client.py").write_text("from app import size\n\ndef submit():\n    return size(None)\n")
    provider, snapshot = verification_case()
    target = dict(repo="owner/repo", number=1, base_sha=snapshot.base_sha, head_sha=snapshot.head_sha)
    provider, snapshot, preparation = prepare_pr_snapshot(
        provider.root, snapshot.base_sha, snapshot.head_sha, "",
        remote_inventory={"entries": [{"path": "app.py", "previous_path": "app.py", "status": "modified"}],
                          "expected_count": 1, "status": "complete", "reasons": []},
        remote_target=target,
    )
    sent, server = ollama_server

    def respond(prompt):
        packet = json.loads(prompt.split("\nPACKAGE\n", 1)[1])
        if "units" in packet:
            rows = []
            for unit in packet["units"]:
                row = assessment(unit["unit_id"], regression=True)
                row["hypothesis"] = dict(
                    symbol="size", trigger="items is None",
                    expected=dict(kind="return_value", property="return", value="0"),
                    suspected=dict(kind="raises", property="return", value="TypeError"),
                )
                row.update(source_request=request(path="client.py"), missing_evidence=["Read the existing caller."])
                rows.append(row)
            return json.dumps({"assessments": rows})
        if not available:
            return json.dumps(dict(conclusion="unresolved", reason="caller source unavailable",
                                   missing_evidence=["caller"], base=None, head=None))
        values = {}
        for side, line, kind, value in (("base", 3, "return_value", "0"), ("head", 2, "raises", "TypeError")):
            span = next(s for s in packet["source_spans"]
                        if s["side"] == side and s["start_line"] == s["end_line"] == line)
            values[side] = dict(kind=kind, property="return", value=value, span_id=span["span_id"])
        return json.dumps(dict(conclusion="violation_supported", reason="None guard removed",
                               missing_evidence=[], **values))

    server["respond"] = respond
    result = ReviewRuntime(rule_engine=lambda *args, **kwargs: []).run(SimpleNamespace(
        **target, repo_dir=str(provider.root), pr_base_sha=snapshot.base_sha, pr_head_sha=snapshot.head_sha,
        pr_review_snapshot=snapshot, pr_input_provider=provider, files_changed=["app.py"],
        full_diff=provider.diff(snapshot), source_preparation=preparation, requirement_strategy="off",
    ))
    assert len(sent) == 2
    proof_packet = json.loads(sent[1]["body"]["messages"][-1]["content"].split("\nPACKAGE\n", 1)[1])
    assert len(proof_packet["source_results"]) == 1
    transmitted = proof_packet["source_results"][0]
    assert transmitted["result"]["revision_sha"] == snapshot.head_sha
    proof_run = result.agent_runs[0]["proof_runs"][0]
    assert proof_run["admission_advice"][0]["admissible"] is None
    assert proof_run["admission_advice"][0]["reason"] == "provider_price_unavailable"
    if available:
        assert "return size(None)" in transmitted["result"]["observation"]["text"]
        assert proof_run["investigation"]["publication"] == "promoted"
        assert len(result.product_findings) == 1
        assert result.product_findings[0].severity == "medium"
    else:
        assert "observation" not in transmitted["result"]
        assert not result.product_findings
        assert proof_run["investigation"]["disposition"] == "unresolved"
