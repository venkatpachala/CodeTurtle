"""Mechanical compaction must preserve independent verification and controls."""
import json
from types import SimpleNamespace

import pytest

from config import settings
from core.agent.bundle_agent import BundleAgent
from core.runtime.review_runtime import ReviewRuntime
from tests.test_constructed_method_verification import CONTRACT, TRIGGER, source
from tests.test_input_snapshot import repository  # noqa: F401
from tests.test_source_finding_verifier import verification_case  # noqa: F401
from tests.test_semantic_review import assessment


@pytest.mark.parametrize(('authority', 'intentional'), [(True, False), (False, False), (True, True)])
def test_compacted_method_preserves_verification_and_advisory_controls(
        verification_case, monkeypatch, authority, intentional):
    import core.review.proof_context as projection

    monkeypatch.setattr(settings, 'retrieval_profile', 'lexical')
    monkeypatch.setattr(settings, 'llm_backend', 'openai')
    monkeypatch.setattr(settings, 'openai_proof_character_limit', 44_000)
    monkeypatch.setattr(settings, 'context_character_limit', 20_000)
    contract = CONTRACT if authority else 'Returns a setting.'
    note = '        """Intentional incompatible change."""\n' if intentional else ''
    # Inert source padding increases the admitted complete method body while
    # leaving the selected empty-mapping path and authority unchanged.
    width = 42
    padding = ''.join('        # audit-only source padding '+str(i)+' '+'x'*width+'\n' for i in range(43))
    before = source(contract=contract).replace('        values = self.values\n', padding+'        values = self.values\n')
    after = source(True, contract=contract, method_note=note).replace('        values = self.values\n', padding+'        values = self.values\n')
    provider, snapshot = verification_case(before=before, after=after)
    compacted, packets = [], []
    original = projection.compact_proof

    def track(package, tools):
        compact = original(package, tools)
        compacted.append((package, compact))
        return compact

    monkeypatch.setattr(projection, 'compact_proof', track)

    def respond(prompt):
        packet = json.loads(prompt.split('\nPACKAGE\n', 1)[1])
        packets.append(packet)
        if 'units' in packet:
            rows = []
            for unit in packet['units']:
                row = assessment(unit['unit_id'], regression=True)
                row['hypothesis'] = dict(symbol='Settings.lookup', trigger=TRIGGER,
                    expected=dict(kind='return_value', property='return', value="['system']"),
                    suspected=dict(kind='return_value', property='return', value='None'))
                rows.append(row)
            return json.dumps({'assessments': rows})
        bodies = {o['id']: o for o in packet['context_observations']}
        values = {}
        for side, value in [('base', "['system']"), ('head', 'None')]:
            def text(span):
                if 'text' in span:
                    return span['text']
                observation = bodies[span['observation_id']]
                return '\n'.join(observation['text'].splitlines()[
                    span['start_line']-observation['start_line']:span['end_line']-observation['start_line']+1])
            span = next(s for s in packet['source_spans'] if s['side'] == side
                        and text(s).strip() == 'return fallback')
            values[side] = dict(kind='return_value', property='return', value=value,
                                span_id=span['span_id'])
        return json.dumps(dict(conclusion='violation_supported', reason='Mechanical positional binding fixture',
                               missing_evidence=[], **values))

    result = ReviewRuntime(agent=BundleAgent(llm=respond, discovery_protocol='semantic'),
                           rule_engine=lambda *a, **k: []).run(SimpleNamespace(
        review_snapshot=snapshot, input_provider=provider, pr_base_sha=snapshot.base_sha,
        pr_head_sha=snapshot.head_sha, full_diff=provider.diff(snapshot), files_changed=['app.py']))
    assert compacted, [(r.get('status'), r.get('protocol_errors'), r.get('submitted_context')) for r in result.agent_runs]
    assert len(packets) == 2
    original_packet, compact = compacted[0]
    assert len(json.dumps(compact)) < len(json.dumps(original_packet))
    assert all('observation_id' in span and 'text' not in span for span in compact['source_spans'])
    assert result.agent_runs[0]['candidate_count'] == (0 if intentional else 1)
    assert bool(result.product_findings) is (authority and not intentional)
    assert bool(result.advisories) is (not authority and not intentional)
    assert bool(result.finding_verifications) is (not intentional)
    if authority and not intentional:
        assert result.finding_verifications[-1].source_rule_id == 'python-constructed-method-contract-v1'
        assert not result.finding_assessments[0]['blocking']
    elif not intentional:
        assert result.finding_verifications[-1].verdict == 'unresolved'
    if not authority:
        assert result.advisories[0].category == 'COMPATIBILITY_WARNING'
        assert not result.advisories[0].verified and not result.advisories[0].blocking
    if intentional:
        assert 'Intentional incompatible change.' in json.dumps(compact)
