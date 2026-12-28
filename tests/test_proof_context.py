"""Bounded proof packets over inert, independently constructed Git sources."""
import json

from core.agent.bundle_agent import BundleAgent
from core.review.evidence_transport import EvidenceView
from tests.test_context_questions import setup_case
from tests.test_semantic_review import assessment


def test_large_constructor_keeps_one_copy_per_direction_and_all_citations(tmp_path):
    def constructor(mode):
        fields = ''.join(f'        self.named_field_{i:03} = values[{i}]\n' for i in range(121))
        return ('class DocumentOptions:\n    def __init__(self, values):\n' + fields
                + f'        self.mode = "{mode}"\n        self.done = external_check(values)\n')

    before, after = constructor('archive'), constructor('stream')
    provider, snapshot, bundle, tools, _ = setup_case(tmp_path, before, after, {})
    tools.evidence_view = EvidenceView(provider, snapshot)
    tools.impact.budget.ceilings = (64, 256, 500000, 4)
    proofs = []

    def respond(prompt):
        package = json.loads(prompt.split('\nPACKAGE\n', 1)[1])
        if 'units' in package:
            rows = []
            for unit in package['units']:
                row = assessment(unit['unit_id'], regression=True)
                row['hypothesis']['symbol'] = 'DocumentOptions.__init__'
                rows.append(row)
            return json.dumps({'assessments': rows})
        proofs.append(prompt)
        return json.dumps(dict(conclusion='unresolved', reason='No contract',
                               missing_evidence=['authority'], base=None, head=None))

    result = BundleAgent(llm=respond, discovery_protocol='semantic').run_result(bundle, tools)
    assert len(proofs) == 1, [r.get('reason') for r in result.proof_runs]
    assert len(proofs[0]) <= 22_000
    packet = json.loads(proofs[0].split('\nPACKAGE\n', 1)[1])
    bodies = {o['id']: o for o in packet['context_observations']}
    assert {o['revision_side'] for o in bodies.values()} == {'base', 'head'}
    for obs in bodies.values():
        source = before if obs['revision_side'] == 'base' else after
        assert obs['text'] == '\n'.join(source.splitlines()[obs['start_line']-1:obs['end_line']])
        assert obs['start_line'] <= 2 and obs['end_line'] == len(source.splitlines())
        assert proofs[0].count(json.dumps(obs['text'])) == 1
    assert {s['side'] for s in packet['source_spans']} == {'base', 'head'}
    for span in packet['source_spans']:
        obs = bodies[span['observation_id']]
        assert span['side'] == obs['revision_side'] and 'text' not in span
        assert obs['start_line'] <= span['start_line'] <= span['end_line'] <= obs['end_line']
    assert not result.candidates


def _packet(tmp_path):
    from core.agent.semantic import evidence_spans
    from tests.test_investigation_evidence_admission import captured_case, admit

    _, tools, context = captured_case(tmp_path)
    resolved, admission = admit(tools, context)
    spans = []
    for side in ('base', 'head'):
        source = tools.read_source('app.py', symbol='request', side=side, anchor=2)
        spans.extend(evidence_spans({'id': 'EV-' + side, 'result': source}, 2, 'request'))
    return tools, {
        'path': 'app.py', 'source_spans': spans,
        'context_observations': [obs.model_dump(mode='json') for obs in resolved.observations],
        'investigation': {'obligations': [{'id': 'IO-1', 'role': 'comparison',
                                           'status': 'unresolved', 'required': False}],
                          'evidence_admission': admission.packet()},
    }


def test_compaction_keeps_original_catalog_and_independent_dependencies(tmp_path):
    from core.review.proof_context import compact_proof

    tools, packet = _packet(tmp_path)
    packet['investigation']['evidence_admission']['operations'][0]['dependencies'].append('extra')
    original = json.dumps(packet)
    compact = compact_proof(packet, tools)
    assert original == json.dumps(packet)
    assert compact['investigation']['obligations'][0]['required'] is False
    assert 'extra' in compact['investigation']['evidence_admission']['operations'][0]['dependencies']
    assert len(compact['source_spans']) == len(packet['source_spans']) > 0
    assert all('text' in span for span in packet['source_spans'])
    assert all('observation_id' in span for span in compact['source_spans'])


def test_reference_requires_executable_span_to_match_exact_admitted_range(tmp_path):
    from core.review.proof_context import compact_proof

    tools, packet = _packet(tmp_path)
    for change in ({'text': 'wrong text'}, {'span_id': 'S-wrong'}, {'path': 'other.py'},
                   {'side': 'head'}, {'end_line': 100}):
        span = {**packet['source_spans'][0], **change}
        compact = compact_proof({**packet, 'source_spans': [span]}, tools)
        assert compact['source_spans'] == [span]
        assert 'observation_id' not in compact['source_spans'][0]


def test_mismatched_operation_bytes_or_revision_never_become_span_reference(tmp_path):
    import pytest
    from core.review.proof_context import compact_proof

    tools, packet = _packet(tmp_path)
    for change in ({'revision_sha': 'f' * 40}, {'text': 'truncated'}, {'snapshot_id': '0' * 64}):
        obs, *others = packet['context_observations']
        tampered = {**packet, 'context_observations': [{**obs, **change}, *others]}
        with pytest.raises(ValueError, match='authenticated source'):
            compact_proof(tampered, tools)


def test_contextual_ledger_projection_preserves_opposing_and_distinct_facts(tmp_path):
    from core.review.proof_context import compact_proof

    tools, packet = _packet(tmp_path)
    refs = [obs['id'] for obs in packet['context_observations']]
    packet['evidence_context'] = {'source_observation_refs': [{'id': 'other-context'}]}
    repeated = dict(proposition='operation_source', direction='contextual', side='head',
                    observation_refs=['other-context'], authenticity='authenticated',
                    semantic_entailment='not_established')
    opposing = {**repeated, 'direction': 'opposes'}
    distinct = {**repeated, 'details': 'necessary dependency'}
    absent = {**repeated, 'observation_refs': ['not-in-packet']}
    established = {**repeated, 'semantic_entailment': 'established'}
    original = [repeated, opposing, distinct, absent, established]
    packet['investigation']['evidence'] = original
    compact = compact_proof(packet, tools)
    assert compact['investigation']['evidence'] == [opposing, distinct, absent, established]
    assert packet['investigation']['evidence'] == original
    assert [obs['id'] for obs in compact['context_observations']] == refs
