import json

from core.agent.bundle_agent import BundleAgent
from core.review.budget import ReviewBudget
from core.review.evidence_transport import EvidenceView
from tests.test_context_questions import setup_case
from tests.test_semantic_review import assessment


def test_guarded_assignment_and_consumer_reach_same_proof(tmp_path):
    def body(condition):
        padding = ''.join(f'        self.unrelated_{i} = {i}\n' for i in range(150))
        return ('class Printer:\n    def __init__(self, mode=None, enabled=True):\n' + padding +
                f'        if {condition}:\n            mode = "draft"\n        self.mode = mode\n'
                '    def send(self):\n        return dispatch(self.mode)\n')

    provider, snapshot, bundle, tools, _ = setup_case(tmp_path, body('mode is None'),
                                                      body('enabled and mode is None'), {})
    tools.evidence_view = EvidenceView(provider, snapshot)
    tools.impact.budget.ceilings = (64, 256, 500000, 4)
    proofs = []

    def respond(prompt):
        packet = json.loads(prompt.split('\nPACKAGE\n')[1])
        if 'units' in packet:
            rows = []
            for unit in packet['units']:
                row = assessment(unit['unit_id'], regression=True)
                row['hypothesis']['symbol'] = 'Printer.send'
                rows.append(row)
            return json.dumps({'assessments': rows})
        proofs.append(packet)
        return json.dumps(dict(conclusion='unresolved', reason='No contract',
                               missing_evidence=['authority'], base=None, head=None))

    result = BundleAgent(llm=respond, discovery_protocol='semantic').run_result(bundle, tools)
    assert proofs, result.proof_runs
    pair = proofs[0]['producer_windows']
    assert {row['side'] for row in pair} == {'base', 'head'}
    assert all('self.mode = mode' in row['text'] and 'if ' in row['text'] for row in pair)
    assert all(row['partial'] and row['omitted'] for row in pair)
    assert sum('dispatch(self.mode)' in o['text'] for o in proofs[0]['context_observations']) == 2
    assert not result.candidates


def test_aggregate_tail_controls_packing_before_reservation():
    budget = ReviewBudget(prompt_chars=109323)
    plan = budget.packet_plan(22000, lane='investigation')
    assert plan.limit == 10677 and plan.target <= plan.limit
    assert budget.prompt_chars == 109323
    budget.reserve('x' * plan.limit, lane='investigation')
    assert budget.packet_plan(22000, lane='investigation').limit == 0
