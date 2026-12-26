"""Offline paired delivery probes. The fixture programs are never imported."""
import json
import os
from types import SimpleNamespace

import pytest

from core.agent.bundle_agent import BundleAgent
from core.gateway.providers.openai_provider import build_body
from core.repository_knowledge.graph_artifacts import SnapshotGraphStore
from core.runtime.review_runtime import ReviewRuntime
from tests.artifact_root import artifact_root
from tests.test_context_questions import setup_case
from tests.test_semantic_review import assessment

OVERLOAD = """from typing import overload as variant
class Parser:
    @variant
    def parse(self, item: str, default=None): ...
    @variant
    def parse(self, item: bytes, default=None): ...
    def parse(self, item, default=None):
        return item if item else default
""" + "# unrelated\n" * 130

CASES = {
    "overload": (OVERLOAD, OVERLOAD.replace("default=None", "mode=None, default=None"),
                 "from app import Parser\ndef consume(x):\n    p = Parser()\n    return p.parse(x, 9)\n"),
    "public": ("def normalize(x):\n    return x\n", "def normalize(x, mode):\n    return x\n",
               "from app import normalize as convert\ndef consume(x):\n    return convert(x)\n"),
    "private": ("def _trim(x):\n    return x\n", "def _trim(x):\n    return x.strip()\n",
                "from app import _trim\ndef consume(x):\n    return _trim(x)\n"),
    "callback": ("def handle(x):\n    return x\n", "def handle(x, mode):\n    return x\n",
                 "from app import handle\nfrom functools import partial\ndef consume(x):\n    return partial(handle, x)\n"),
    "repair": ("def size(x):\n    return len(x)\n", "def size(x):\n    return len(x or [])\n",
               "from app import size\ndef consume(x):\n    return size(x)\n"),
    "refactor": ("def twice(x):\n    return x + x\n", "def twice(x):\n    y = x\n    return y + y\n",
                 "from app import twice\ndef consume(x):\n    return twice(x)\n"),
}


@pytest.mark.parametrize("case", CASES)
def test_paired_delivery(tmp_path, monkeypatch, case):
    from config import settings
    before, after, client = CASES[case]
    provider, snap, *_ = setup_case(tmp_path, before, after, {"client.py": client})
    destination = artifact_root() / ("delivery-" + case)
    destination.mkdir()
    graph = os.environ.get("CT_MEASURE_EXTRACTION") == "1"
    profiles = ["lexical"]
    if graph:
        store = SnapshotGraphStore(destination / "graphs")
        profiles.append("graph_assisted")
        for side in ("base", "head"):
            artifact = store.build(provider, snap, side)
            assert store.load(provider, snap, side).id == artifact.id
        monkeypatch.setattr(settings, "graphify_snapshot_artifact_dir", str(store.root))
    retained = {}
    for profile in profiles:
        monkeypatch.setattr(settings, "retrieval_profile", profile)
        wire = []
        def respond(prompt, schema, *, stage, max_tokens):
            body = build_body(prompt, model="gpt-6.2-sol", max_output_tokens=max_tokens,
                              response_schema=schema, effort="low")
            wire.append(body)
            units = json.loads(body["input"].split("\nPACKAGE\n", 1)[1])["units"]
            return json.dumps({"assessments": [assessment(u["unit_id"]) for u in units]})
        agent = BundleAgent(discovery_protocol="semantic")
        monkeypatch.setattr(agent, "_complete", respond)
        context = SimpleNamespace(review_snapshot=snap, input_provider=provider, files_changed=["app.py"],
            full_diff=provider.diff(snap), pr_head_sha=snap.head_sha, pr_base_sha=snap.base_sha)
        result = ReviewRuntime(agent=agent).run(context)
        (destination / (profile + ".json")).write_text(json.dumps(
            dict(requests=wire, result=result.to_dict()), indent=2))
        assert wire
        packets = [json.loads(w["input"].split("\nPACKAGE\n", 1)[1]) for w in wire]
        changed = [o for p in packets for o in p["changed_source"]]
        callers = [o for p in packets for r in p["impact_context"] for o in r.get("observations", [])]
        retained[profile] = ({o["revision_side"] for o in changed if "return " in o["text"]},
                             {o["revision_side"] for o in callers if o["text"] == client.rstrip()})
        assert not result.findings
    for operations, consumers in retained.values():
        assert operations == {"base", "head"}
        assert consumers == {"base", "head"}


def test_default_profile_builds_real_runtime_artifacts(tmp_path,monkeypatch):
    from config import settings,Settings
    assert Settings.model_fields['retrieval_profile'].default=='graph_assisted'
    if os.environ.get('CT_MEASURE_EXTRACTION')!='1':
        return  # Actual extraction is qualified by the dedicated offline supervisor.
    provider,snap,*_=setup_case(tmp_path,*CASES['public'][:2],{'client.py':CASES['public'][2]})
    monkeypatch.setattr(settings,'retrieval_profile','graph_assisted')
    monkeypatch.setattr(settings,'graphify_snapshot_artifact_dir','')
    agent=BundleAgent(discovery_protocol='semantic');wire=[]
    def respond(prompt,schema,*,stage,max_tokens):
        wire.append(build_body(prompt,model='gpt-6.2-sol',max_output_tokens=max_tokens,response_schema=schema,effort='low'))
        package=json.loads(prompt.split('\nPACKAGE\n',1)[1])
        return json.dumps({'assessments':[assessment(u['unit_id']) for u in package['units']]})
    monkeypatch.setattr(agent,'_complete',respond)
    result=ReviewRuntime(agent=agent).run(SimpleNamespace(review_snapshot=snap,input_provider=provider,
        files_changed=['app.py'],full_diff=provider.diff(snap),pr_base_sha=snap.base_sha,pr_head_sha=snap.head_sha))
    graph=result.provenance['optional_graph_context']
    assert graph['status']=='loaded' and set(graph['artifacts'])=={'base','head'}
    assert all(q['graph_observation_ids'] for q in graph['queries']) and wire
    (artifact_root()/'default-runtime-graph.json').write_text(json.dumps(dict(result=result.to_dict(),requests=wire),indent=2))


def test_missing_graph_is_explicit_degraded_context_with_lexical_evidence(tmp_path,monkeypatch):
    from config import settings
    from core.output.publication import render_review_report
    provider,snap,*_=setup_case(tmp_path,*CASES['public'][:2],{'client.py':CASES['public'][2]})
    monkeypatch.setattr(settings,'retrieval_profile','graph_assisted')
    monkeypatch.setattr(settings,'graphify_snapshot_artifact_dir',str(tmp_path/'missing-graphs'))
    agent=BundleAgent(discovery_protocol='semantic')
    def respond(prompt,schema,*,stage,max_tokens):
        package=json.loads(prompt.split('\nPACKAGE\n',1)[1])
        return json.dumps({'assessments':[assessment(u['unit_id']) for u in package['units']]})
    monkeypatch.setattr(agent,'_complete',respond)
    result=ReviewRuntime(agent=agent).run(SimpleNamespace(review_snapshot=snap,input_provider=provider,
        files_changed=['app.py'],full_diff=provider.diff(snap),pr_base_sha=snap.base_sha,pr_head_sha=snap.head_sha))
    assert result.provenance['optional_graph_context']['status']=='degraded'
    assert 'Repository context degraded' in render_review_report(result)
    assert any(q['lexical_status']=='success' for q in result.provenance['optional_graph_context']['queries'])
    assert not result.findings
