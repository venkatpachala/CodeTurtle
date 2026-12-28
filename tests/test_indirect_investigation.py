"""Opaque callback and conflicting test source controls for the canonical reviewer."""
import json
from types import SimpleNamespace

import pytest

from config import settings
from core.agent.bundle_agent import BundleAgent
from core.runtime.review_runtime import ReviewRuntime
from tests.test_context_questions import setup_case
from tests.test_repository_exploration import request
from tests.test_semantic_review import assessment


@pytest.mark.parametrize(('path', 'body', 'symbol', 'witness'), [
    ('client.py', 'from app import apply\n'
     'def run(value, key):\n    handlers = {"active": apply}\n    return handlers[key](value)\n',
     'run', 'handlers[key](value)'),
    ('client.py', 'from app import apply\n'
     'def build(offset):\n    def callback(value):\n        return apply(value) + offset\n'
     '    return callback\n', 'build', 'apply(value) + offset'),
    ('test_client.py', 'from app import apply\n'
     'def test_retains_default():\n    assert apply(1) == 1\n',
     'test_retains_default', 'assert apply(1) == 1'),
])
def test_canonical_opaque_navigation_and_test_intent_remain_unresolved(
        tmp_path, monkeypatch, path, body, symbol, witness):
    monkeypatch.setattr(settings, 'retrieval_profile', 'lexical')
    monkeypatch.setattr(settings, 'analysis_workers', 1)
    provider, snapshot, _, _, _ = setup_case(tmp_path,
        'def apply(value):\n    return 1\n', 'def apply(value):\n    return 2\n', {path: body})
    proof_packets = []

    def complete(prompt):
        packet = json.loads(prompt.split('\nPACKAGE\n', 1)[1])
        if 'units' in packet:
            rows = []
            for unit in packet['units']:
                row = assessment(unit['unit_id'], regression=True)
                row['hypothesis']['symbol'] = 'apply'
                rows.append(row)
            return json.dumps({'assessments': rows})
        proof_packets.append(packet)
        tool = request('resolve_symbol', path, symbol) if len(proof_packets) == 1 else None
        return json.dumps(dict(conclusion='unresolved',
            reason='Inspection does not establish execution or test authority',
            missing_evidence=['Applicable authority and reachability'], base=None, head=None,
            source_request=tool))

    result = ReviewRuntime(agent=BundleAgent(llm=complete, discovery_protocol='semantic'),
        rule_engine=lambda *args, **kwargs: []).run(SimpleNamespace(review_snapshot=snapshot,
        input_provider=provider, pr_base_sha=snapshot.base_sha, pr_head_sha=snapshot.head_sha,
        full_diff=provider.diff(snapshot), files_changed=['app.py']))
    assert len(proof_packets) == 2, result.agent_runs
    entry, = [p for p in proof_packets[-1]['source_results'] if p['request']['query'] == symbol]
    observation = entry['result']['observation']
    assert observation['revision_sha'] == snapshot.head_sha and observation['path'] == path
    assert witness in observation['text']
    run, = result.agent_runs[0]['proof_runs']
    assert run['investigation']['iteration']['actions'][0]['delivered']
    assert run['investigation']['disposition'] == 'unresolved'
    assert not result.product_findings and not result.approval_eligible
