"""Scripted paired acquisition, independent source replay and developer output."""
import json
from types import SimpleNamespace

import pytest

from config import settings
from core.agent.bundle_agent import BundleAgent
from core.output.publication import render_review_report
from core.runtime.review_runtime import ReviewRuntime
from tests.artifact_root import artifact_root
from tests.test_context_questions import setup_case
from tests.test_repository_exploration import request
from tests.test_semantic_review import assessment


@pytest.mark.parametrize('intentional', [False, True])
def test_dependent_consumer_comparison_requires_both_turns(tmp_path, monkeypatch, intentional):
    monkeypatch.setattr(settings, 'retrieval_profile', 'lexical')
    monkeypatch.setattr(settings, 'analysis_workers', 1)
    trigger = 'Construct Channel(); call channel.route()'
    contract = f"Compatibility contract: {trigger} returns 'private'."
    before = (f'class Channel:\n    """{contract}"""\n    def __init__(self):\n'
              '        self.local = True\n    def route(self):\n'
              '        if self.local:\n            return "private"\n        return "public"\n')
    after = before.replace('local = True', 'local = False')
    if intentional:
        after = after.replace(contract, 'Intentional compatibility change: route returns public.')
    provider, snapshot, _, _, _ = setup_case(tmp_path, before, after, {})
    proofs = []

    def complete(prompt):
        packet = json.loads(prompt.split('\nPACKAGE\n', 1)[1])
        if 'units' in packet:
            rows = []
            for unit in packet['units']:
                row = assessment(unit['unit_id'], regression=True)
                row['hypothesis'] = dict(symbol='Channel.__init__', trigger=trigger,
                    expected=dict(kind='return_value', property='return', value="'private'"),
                    suspected=dict(kind='return_value', property='return', value="'public'"))
                rows.append(row)
            return json.dumps(dict(assessments=rows))
        proofs.append(packet)
        consumers = {row['request']['side']: row['result']['observation']
                     for row in packet.get('source_results', ())
                     if row['request']['tool'] == 'resolve_symbol'}
        for side in ('base', 'head'):
            if side not in consumers:
                return json.dumps(dict(conclusion='unresolved', reason='Receiver use not compared',
                    missing_evidence=[f'Which branch runs on {side}?'], base=None, head=None,
                    source_request=request('resolve_symbol', 'app.py', 'Channel.route', side)))
            assert consumers[side]['revision_sha'] == snapshot.revision(side)
            assert 'if self.local:' in consumers[side]['text']
        outcomes = {}
        for side, value in [('base', "'private'"), ('head', "'public'")]:
            span = next(s for s in packet['source_spans'] if s['side'] == side
                        and s['start_line'] == s['end_line'] == 4)
            outcomes[side] = dict(kind='return_value', property='return', value=value, span_id=span['span_id'])
        return json.dumps(dict(conclusion='violation_supported', reason='Routing changed for a fresh channel',
                               missing_evidence=[], **outcomes))

    result = ReviewRuntime(agent=BundleAgent(llm=complete, discovery_protocol='semantic'),
        rule_engine=lambda *args, **kwargs: []).run(SimpleNamespace(review_snapshot=snapshot,
        input_provider=provider, pr_base_sha=snapshot.base_sha, pr_head_sha=snapshot.head_sha,
        full_diff=provider.diff(snapshot), files_changed=['app.py']))
    assert len(proofs) == 3, [p.get('reason') for r in result.agent_runs for p in r['proof_runs']]
    report = render_review_report(result)
    (artifact_root() / f'ri10-channel-{intentional}.md').write_text(report)
    if intentional:
        assert not result.product_findings and not result.advisories
    else:
        assert result.product_findings, [r.get('reason') for r in result.agent_runs[0]['proof_runs']]
        verification, = result.finding_verifications
        assert verification.source_rule_id == 'python-constructor-consumer-contract-v1'
        assert verification.verdict == 'supported'
        assert trigger in report and 'Suggested correction' in report and 'Channel.route' in report
