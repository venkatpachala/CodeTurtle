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
