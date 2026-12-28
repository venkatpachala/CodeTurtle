"""A changed origin requires original downstream source and independent replay."""
import json
from types import SimpleNamespace

import pytest

from config import settings
from core.agent.bundle_agent import BundleAgent
from core.runtime.review_runtime import ReviewRuntime
from tests.test_context_questions import setup_case
from tests.test_constructor_consumer_contract import source, TRIGGER, CONTRACT
from tests.test_repository_exploration import request
from tests.test_semantic_review import assessment


@pytest.mark.parametrize('control', ['positive', 'missing_consumer', 'missing_authority',
    'ambiguous_receiver', 'intentional', 'contradictory', 'unchanged', 'side_effect', 'consumer_omitted'])
def test_canonical_changed_origin_and_unchanged_consumer(tmp_path, monkeypatch, control):
    monkeypatch.setattr(settings, 'retrieval_profile', 'lexical')
    monkeypatch.setattr(settings, 'analysis_workers', 1)
    contract = 'Returns a rendering.' if control == 'missing_authority' else CONTRACT
    consumer = ('    def render(self):\n        return "plain"\n' if control == 'contradictory'
                else '    def other(self):\n        return self.mode\n' if control == 'missing_consumer' else None)
    before = source(contract=contract, consumer=consumer)
    after = source('plain' if control == 'unchanged' else 'encoded', contract=contract, consumer=consumer)
    if control == 'intentional':
        after = after.replace('    def __init__(self):\n',
                              '    def __init__(self):\n        """Intentional incompatible change."""\n')
    if control == 'unchanged':
        after += '\n# Equivalent source formatting only\n'
    provider, snapshot, _, _, _ = setup_case(tmp_path, before, after, {})
    packets = []
    trigger = 'Assume receiver {}; call envelope.render()' if control == 'ambiguous_receiver' else TRIGGER
    kind = 'side_effect' if control == 'side_effect' else 'return_value'
    prop = 'cache_writes' if control == 'side_effect' else 'return'
    if control == 'consumer_omitted':
        from core.review import context_selection
        original = context_selection.pack_request_context

        def omit_optional_consumer(package, **kwargs):
            if kwargs['stage'].startswith('semantic_proof'):
                package = {**package, 'source_results': [],
                           'context_observations': [o for o in package['context_observations']
                                                    if o['scope'] != 'file']}
            return original(package, **kwargs)

        monkeypatch.setattr(context_selection, 'pack_request_context', omit_optional_consumer)

    def complete(prompt):
        packet = json.loads(prompt.split('\nPACKAGE\n', 1)[1])
        if 'units' in packet:
            rows = []
            for unit in packet['units']:
                row = assessment(unit['unit_id'], regression=True)
                row['hypothesis'] = dict(symbol='Envelope.__init__', trigger=trigger,
                    expected=dict(kind=kind, property=prop, value="'plain'"),
                    suspected=dict(kind=kind, property=prop, value="'encoded'"))
                rows.append(row)
            return json.dumps(dict(assessments=rows))
        packets.append(packet)
        # Explicitly inspect a named unchanged operation, then assert a transition.
        if control != 'consumer_omitted' and not any(
                row['request']['tool'] == 'resolve_symbol' for row in packet.get('source_results', [])):
            return json.dumps(dict(conclusion='unresolved', reason='Consumer required',
                missing_evidence=['How does the renderer consume the initial mode?'], base=None, head=None,
                source_request=request('resolve_symbol', 'app.py', 'Envelope.render')))
        values = {}
        for side, value in [('base', "'plain'"), ('head', "'encoded'")]:
            span = next(s for s in packet['source_spans'] if s['side'] == side and s['start_line'] == s['end_line']
                        and 'self.mode =' in s.get('text', ''))
            values[side] = dict(kind=kind, property=prop, value=value, span_id=span['span_id'])
        return json.dumps(dict(conclusion='violation_supported', reason='Mechanical constructor-consumer claim',
                               missing_evidence=[], **values))

    result = ReviewRuntime(agent=BundleAgent(llm=complete, discovery_protocol='semantic'),
        rule_engine=lambda *args, **kwargs: []).run(SimpleNamespace(review_snapshot=snapshot,
        input_provider=provider, pr_base_sha=snapshot.base_sha, pr_head_sha=snapshot.head_sha,
        full_diff=provider.diff(snapshot), files_changed=['app.py']))
    assert packets
    assert bool(result.product_findings) is (control == 'positive'), result.agent_runs
    if control == 'consumer_omitted':
        run, = result.agent_runs[0]['proof_runs']
        assert run['status'] == 'completed'
        obligation, = [o for o in run['investigation']['obligations'] if o['role'] == 'consumer_source']
        assert obligation['status'] == 'unresolved'
        assert not result.finding_verifications
    if control == 'positive':
        from core.output.publication import render_review_report
        from tests.artifact_root import artifact_root

        verification = result.finding_verifications[-1]
        assert verification.source_rule_id == 'python-constructor-consumer-contract-v1'
        assert len(verification.decision.supporting_citations) == 4
        assert any('def render' in citation.quote for citation in verification.decision.supporting_citations)
        assert not result.finding_assessments[0]['blocking']
        assert result.agent_runs[0]['proof_runs'][0]['investigation']['consumer_delivery']
        root = artifact_root()
        report = render_review_report(result)
        assert 'Compatibility contract' in report and 'app.py' in report
        (root / 'r13d-scripted-review.md').write_text(
            '# Scripted constructor-consumer fixture\n\n' + report + '\n', encoding='utf-8')
        (root / 'r13d-scripted-review.json').write_text(
            json.dumps(result.to_dict(), indent=2) + '\n', encoding='utf-8')
