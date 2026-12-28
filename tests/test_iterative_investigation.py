"""Canonical dependent tool actions over inert pinned Git source."""
import json
import ast
import textwrap
from types import SimpleNamespace

import pytest

from config import settings
from core.agent.bundle_agent import BundleAgent
from core.runtime.review_runtime import ReviewRuntime
from tests.test_context_questions import setup_case
from tests.test_repository_exploration import request
from tests.test_semantic_review import assessment


@pytest.mark.parametrize('profile', ['lexical', 'graph_assisted'])
def test_canonical_search_read_followup_read_preserves_source_and_hypothesis(tmp_path, monkeypatch, profile):
    monkeypatch.setattr(settings, 'retrieval_profile', profile)
    monkeypatch.setattr(settings, 'analysis_workers', 1)
    provider, snapshot, _, _, _ = setup_case(tmp_path,
        'def accept(value):\n    return 1\n', 'def accept(value):\n    return 2\n', {
            'pipeline.py': 'from validation import check_limit\ndef dispatch_value(value):\n    return check_limit(value)\n',
            'validation.py': 'def check_limit(value):\n    return value > 0\n',
        })
    packets = []

    def complete(prompt):
        packet = json.loads(prompt.split('\nPACKAGE\n', 1)[1])
        if 'units' in packet:
            rows = []
            for unit in packet['units']:
                row = assessment(unit['unit_id'], regression=True)
                row['hypothesis']['symbol'] = 'accept'
                rows.append(row)
            return json.dumps({'assessments': rows})
        packets.append(packet)
        feedback = packet.get('source_results', [])
        action = None
        if len(packets) == 1:
            action = request('search_code', '', 'dispatch_value')
        elif len(packets) == 2:
            search, = [entry for entry in feedback if entry['request']['tool'] == 'search_code']
            location = search['result']['locations'][0]
            action = request('resolve_symbol', location['path'], search['request']['query'])
        elif len(packets) == 3:
            read, = [entry for entry in feedback if entry['request']['tool'] == 'resolve_symbol']
            source = read['result']['observation']
            assert source['revision_sha'] == snapshot.head_sha
            operation = ast.parse(textwrap.dedent(source['text']))
            call, = [node for node in ast.walk(operation) if isinstance(node, ast.Call)]
            action = request('resolve_import', source['path'], call.func.id)
        return json.dumps(dict(conclusion='unresolved', reason='Mechanical evidence acquisition',
            missing_evidence=['Independent contract remains missing'], base=None, head=None,
            source_request=action))

    runtime = ReviewRuntime(agent=BundleAgent(llm=complete, discovery_protocol='semantic'),
                            rule_engine=lambda *args, **kwargs: [])
    result = runtime.run(SimpleNamespace(review_snapshot=snapshot, input_provider=provider,
        pr_base_sha=snapshot.base_sha, pr_head_sha=snapshot.head_sha,
        full_diff=provider.diff(snapshot), files_changed=['app.py']))
    assert len(packets) == 4, result.agent_runs
    final = packets[-1]['source_results']
    assert any('def dispatch_value' in row['result'].get('observation', {}).get('text', '') for row in final)
    assert any('def check_limit' in row['result'].get('observation', {}).get('text', '') for row in final)
    for row in final:
        observation = row['result'].get('observation')
        if observation:
            assert observation['revision_sha'] == snapshot.head_sha
    run = result.agent_runs[0]
    assert run['hypothesis_count'] == 1 and not result.product_findings
    state = run['proof_runs'][0]['investigation']['iteration']
    assert state['termination'] == 'model_concluded'
    assert len(state['actions']) == 3
    assert all(action['delivered'] for action in state['actions'])
    assert runtime.budget.calls <= 12


@pytest.mark.parametrize('failure', ['duplicate_request', 'parse_failure', 'budget_exhausted'])
def test_canonical_iteration_stops_at_first_terminal_boundary(tmp_path, monkeypatch, failure):
    monkeypatch.setattr(settings, 'retrieval_profile', 'lexical')
    provider, snapshot, _, _, _ = setup_case(tmp_path, 'def accept(x):\n    return 1\n',
        'def accept(x):\n    return 2\n', {'client.py': 'def consume():\n    return 1\n'})
    proof_calls = 0

    def complete(prompt):
        nonlocal proof_calls
        packet = json.loads(prompt.split('\nPACKAGE\n', 1)[1])
        if 'units' in packet:
            rows = [assessment(unit['unit_id'], regression=True) for unit in packet['units']]
            for row in rows:
                row['hypothesis']['symbol'] = 'accept'
            return json.dumps({'assessments': rows})
        proof_calls += 1
        if failure == 'parse_failure' and proof_calls == 2:
            return 'not a response object'
        return json.dumps(dict(conclusion='unresolved', reason='Need the consumer',
            missing_evidence=['Read the exact consumer'], base=None, head=None,
            source_request=request('resolve_symbol', 'client.py', 'consume')))

    runtime = ReviewRuntime(agent=BundleAgent(llm=complete, discovery_protocol='semantic'),
        rule_engine=lambda *args, **kwargs: [], review_limits=(4, 300) if failure == 'budget_exhausted' else None)
    result = runtime.run(SimpleNamespace(review_snapshot=snapshot, input_provider=provider,
        pr_base_sha=snapshot.base_sha, pr_head_sha=snapshot.head_sha,
        full_diff=provider.diff(snapshot), files_changed=['app.py']))
    run, = result.agent_runs[0]['proof_runs']
    iteration = run['investigation']['iteration']
    expected = 'invalid_response' if failure == 'parse_failure' else failure
    assert iteration['termination'] == expected
    assert iteration['actions'][0]['delivered'] == (failure != 'budget_exhausted')
    assert proof_calls == (1 if failure == 'budget_exhausted' else 2)
    assert not result.product_findings


def test_class_configuration_default_reaches_discovery_without_establishing_use(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, 'retrieval_profile', 'lexical')
    before = 'class ExportOptions:\n    chunk_limit = 40\n'
    after = before.replace('40', '80')
    provider, snapshot, _, _, _ = setup_case(tmp_path, before, after, {})
    observations = []

    def complete(prompt):
        packet = json.loads(prompt.split('\nPACKAGE\n', 1)[1])
        observations.extend(packet['changed_source'])
        return json.dumps({'assessments': [dict(assessment(unit['unit_id'], regression=False),
            outcome='unassessed', missing_evidence=['Configuration consumers are unknown'])
            for unit in packet['units']]})

    result = ReviewRuntime(agent=BundleAgent(llm=complete, discovery_protocol='semantic'),
        rule_engine=lambda *args, **kwargs: []).run(SimpleNamespace(review_snapshot=snapshot,
        input_provider=provider, pr_base_sha=snapshot.base_sha, pr_head_sha=snapshot.head_sha,
        full_diff=provider.diff(snapshot), files_changed=['app.py']))
    assert any('chunk_limit = 40' in o['text'] and o['revision_sha'] == snapshot.base_sha
               for o in observations)
    assert any('chunk_limit = 80' in o['text'] and o['revision_sha'] == snapshot.head_sha
               for o in observations)
    assert result.agent_runs[0]['status'] == 'PARTIAL'
    assert not result.product_findings and not result.approval_eligible
