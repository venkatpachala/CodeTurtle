"""Directional packets retain original source and cannot authorize verification."""
import json

import pytest

from core.agent.bundle_agent import BundleAgent
from core.agent.semantic import evidence_spans, span_proof_schema
from core.review.budget import ReviewBudget
from core.review.context_budget import MandatoryContextOverflow
from core.review.evidence_transport import EvidenceView, admit_investigation, resolve_evidence_context
from core.review.proof_packets import INSTRUCTION, assess_directionally, directional_packets
from tests.test_context_questions import setup_case
from tests.test_semantic_review import assessment


def packet_case(tmp_path, *, dependency=False):
    before = 'def compute(value):\n    result = "old"\n    return result\n'
    if dependency:
        before = before.replace('return result', 'return external(result)')
    _, snapshot, bundle, tools, _ = setup_case(tmp_path, before, before.replace('"old"', '"new"'), {})
    view = tools.evidence_view = EvidenceView(tools.provider, snapshot)
    spans = []
    for side in ('base', 'head'):
        source = tools.read_source('app.py', symbol='compute', side=side, anchor=2)
        spans.extend(evidence_spans({'id': 'EV-' + side, 'result': source}, 2, 'compute'))
    context = view.context(('app.py',), bundle_id=bundle.id, origin_id='H-1',
                           observations=tuple(view.observations.values()))
    resolved = resolve_evidence_context(context, view, paths=('app.py',), candidate_path='app.py')
    admission = admit_investigation(context, resolved, view, paths=('app.py',), path='app.py', symbol='compute')
    packet = dict(hypothesis_id='H-1', path='app.py', symbol='compute', trigger='compute(1)',
                  expected=dict(kind='return_value', property='result', value='old'),
                  suspected=dict(kind='return_value', property='result', value='new'),
                  source_spans=spans, context_observations=[o.model_dump(mode='json') for o in resolved.observations],
                  evidence_context=resolved.packet(),
                  investigation=dict(obligations=[], evidence_admission=admission.packet()))
    return tools, packet, span_proof_schema(spans)


@pytest.mark.parametrize('mode', ['supported', 'assumption', 'missing', 'wrong_outcome'])
def test_independent_assessments_only_combine_compatible_closed_outcomes(tmp_path, mode):
    tools, package, schema = packet_case(tmp_path)
    original = json.dumps(package)
    seen = []
    def complete(prompt, result_schema, stage):
        row = json.loads(prompt.split('\nPACKAGE\n')[1]); side = row['assessment_side']
        seen.append(row)
        assert stage == 'semantic_proof_directional'
        assert {s['side'] for s in row['source_spans']} == {side}
        assert {o['revision_side'] for o in row['context_observations']} == {side}
        assert all(s['observation_id'] in {o['id'] for o in row['context_observations']}
                   for s in row['source_spans'])
        return dict(reason='Source-only mechanical assessment',
                    missing_evidence=['Unknown trigger'] if mode == 'missing' else [],
                    assumptions=['Unestablished receiver'] if mode == 'assumption' else [],
                    outcome=dict(kind='return_value', property='result',
                                 value='other' if mode == 'wrong_outcome' else 'old' if side == 'base' else 'new',
                                 span_id=row['source_spans'][0]['span_id']))
    record = {}
    answer = assess_directionally(package, tools, limit=22_000, complete=complete, final_schema=schema, record=record)
    assert len(seen) == 2
    assert answer.conclusion == ('violation_supported' if mode == 'supported' else 'unresolved')
    assert json.dumps(package) == original
    assert record['decomposition']['status'] == 'completed'
    assert not hasattr(answer, 'verification_record')


def test_dependency_cannot_be_silently_dropped_to_decompose(tmp_path):
    tools, package, _ = packet_case(tmp_path, dependency=True)
    with pytest.raises(ValueError, match='independent_operations'):
        directional_packets(package, tools)


def test_directional_split_never_discards_known_opposing_evidence(tmp_path):
    tools, package, _ = packet_case(tmp_path)
    package['investigation']['evidence'] = [dict(direction='opposing', side='head',
        observation_refs=[package['context_observations'][0]['id']])]
    with pytest.raises(ValueError, match='joint_counterevidence'):
        directional_packets(package, tools)


def test_both_packets_must_fit_before_any_generation(tmp_path):
    tools, package, schema = packet_case(tmp_path)
    with pytest.raises(MandatoryContextOverflow):
        assess_directionally(package, tools, limit=100, complete=lambda *a: pytest.fail('must not transmit'),
                             final_schema=schema, record={})


def test_second_call_aggregate_denial_preserves_first_without_combining(tmp_path):
    tools, package, schema = packet_case(tmp_path)
    sizes = [len(INSTRUCTION + '\nPACKAGE\n' + json.dumps(row))
             for _, row, _ in directional_packets(package, tools)]
    budget = ReviewBudget(max_model_calls=12, max_prompt_chars=max(sizes))
    def complete(prompt, result_schema, stage):
        budget.reserve(prompt, lane='investigation')
        return dict(reason='Unknown', missing_evidence=['No contract'], assumptions=[], outcome=None)
    from core.review.budget import BudgetExceeded
    with pytest.raises(BudgetExceeded):
        assess_directionally(package, tools, limit=22_000, complete=complete, final_schema=schema, record={})
    assert budget.calls == 1


def test_canonical_overflow_fallback_uses_original_authenticated_packet(tmp_path, monkeypatch):
    from config import settings
    from core.review import context_selection
    monkeypatch.setattr(settings, 'proof_decomposition_enabled', True)
    before = 'def compute(value):\n' + ''.join(
        f'    padding_{i:03} = "unchanged-literal-padding"\n' for i in range(155)) + '    return "old"\n'
    _, snapshot, bundle, tools, _ = setup_case(tmp_path, before, before.replace('"old"', '"new"'), {})
    tools.evidence_view = EvidenceView(tools.provider, snapshot)
    tools.impact.budget.ceilings = (64, 256, 500000, 4)
    original = context_selection.pack_request_context
    def bounded(package, **kwargs):
        if kwargs.get('stage') == 'semantic_proof':
            # Force the fallback AFTER real compaction and authentication.
            raise MandatoryContextOverflow(25000, 22000)
        return original(package, **kwargs)
    monkeypatch.setattr(context_selection, 'pack_request_context', bounded)
    seen = []
    def respond(prompt):
        row = json.loads(prompt.split('\nPACKAGE\n')[1])
        if 'units' in row:
            rows = []
            for unit in row['units']:
                a = assessment(unit['unit_id'], regression=True)
                a['hypothesis'] = dict(symbol='compute', trigger='compute(1)',
                    expected=dict(kind='return_value', property='result', value='old'),
                    suspected=dict(kind='return_value', property='result', value='new'))
                rows.append(a)
            return json.dumps({'assessments': rows})
        seen.append(row['assessment_side'])
        return json.dumps(dict(reason='Mechanical abstention', outcome=None,
                               missing_evidence=['No contract'], assumptions=[]))
    result = BundleAgent(llm=respond, discovery_protocol='semantic').run_result(bundle, tools)
    assert seen == ['base', 'head'], [p.get('reason') for p in result.proof_runs]
    assert result.proof_runs[0]['decomposition']['status'] == 'completed'
    assert not result.candidates
