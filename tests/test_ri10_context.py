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
    receipt, = result.proof_runs[0]['producer_deliveries']
    assert [w['sha256'] for w in receipt['windows']] == [w['sha256'] for w in pair]
    assert all('text' not in w for w in receipt['windows'])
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


def test_exact_compact_boundary_and_one_character_overflow():
    import pytest
    from core.review.context_budget import MandatoryContextOverflow
    from core.review.context_selection import pack_request_context
    data = {'hypothesis_id': 'h', 'path': 'café.py', 'trigger': '🔥'}
    packet = pack_request_context(data, instruction='proof', compact_json=True)
    size = len('proof\nPACKAGE\n' + json.dumps(packet, separators=(',', ':')))
    assert pack_request_context(data, instruction='proof', compact_json=True, limit=size) == packet
    with pytest.raises(MandatoryContextOverflow) as failure:
        pack_request_context(data, instruction='proof', compact_json=True, limit=size-1)
    assert failure.value.excess == 1


def test_small_followup_borrows_reserve_only_for_latest_answer():
    from core.review.context_selection import pack_request_context
    latest = {'id': 'answer', 'result': {'text': 'y' * 1300}}
    first = {'id': 'old', 'result': {'text': 'x' * 2000}}
    for remaining in (10677, 14951):
        plan = ReviewBudget(prompt_chars=120000-remaining).packet_plan(22000, lane='investigation')
        packet = pack_request_context({'source_results': [first, latest], 'trigger': 't' * (remaining-2100)},
                                      instruction='compare', limit=plan.limit, optional_limit=remaining-2000,
                                      pending_id='answer', compact_json=True)
        assert packet['source_results'] == [latest]
        assert packet['context_omissions']['present']
        assert len('compare\nPACKAGE\n' + json.dumps(packet, separators=(',', ':'))) <= remaining


def test_atomic_tail_has_only_one_winner():
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from core.review.budget import BudgetExceeded
    budget = ReviewBudget(max_prompt_chars=1000)
    ready = Barrier(2)

    def worker():
        planned = budget.packet_plan(1000, lane='investigation')
        ready.wait(timeout=3)
        try:
            budget.reserve('a' * planned.limit, lane='investigation')
        except BudgetExceeded:
            return False
        return True

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(worker) for _ in range(2)]
        assert sum(f.result() for f in futures) == 1
    assert budget.prompt_chars == 1000 and budget.calls == 1


def test_held_verification_capacity_and_cancellation():
    from core.review.source_tools import _outcome
    budget = ReviewBudget(max_model_calls=3)
    budget.reserve('start', lane='discovery')
    assert budget.packet_plan(20000, lane='investigation').reason == 'review_call_limit'
    assert budget.packet_plan(20000, lane='verification').reason == 'admissible'
    budget.cancel()
    plan = budget.packet_plan(20000, lane='investigation')
    assert _outcome(dict(status='deferred', error=plan.reason)) == 'cancelled'
    assert _outcome(dict(status='deferred', error='deadline_exceeded')) == 'deadline_exceeded'


def test_opposing_bytes_are_not_displaced_by_history(tmp_path):
    from tests.test_proof_context import _packet
    from core.review.context_selection import pack_request_context
    tools, packet = _packet(tmp_path)
    from types import SimpleNamespace
    tools.impact = SimpleNamespace(budget=SimpleNamespace(ceilings=(64, 256, 500000, 4)))
    obs = next(iter(tools.evidence_view.observations.values()))
    packet['investigation']['evidence'] = [dict(direction='opposing', observation_refs=[obs.id])]
    packet['investigation']['evidence_admission']['operations'] = [
        op for op in packet['investigation']['evidence_admission']['operations'] if op['observation_id'] != obs.id]
    packet['context_observations'] = [o for o in packet['context_observations'] if o['id'] != obs.id]
    answer = {'id': 'prior', 'result': {'text': 'z' * 22000}}
    tools.navigation_packets = {'prior': json.dumps(answer, sort_keys=True)}
    packed = pack_request_context(dict(packet, source_results=[answer]), tools=tools,
                                  instruction='inspect', stage='semantic_proof')
    assert obs.model_dump(mode='json') in packed['context_observations']
    assert not packed.get('source_results')


def test_terminal_guards_and_indirect_local_definitions_survive():
    from types import SimpleNamespace
    from core.review.continuity import producer_window
    def source(text):
        return SimpleNamespace(text=text, start_line=10, end_line=9+len(text.splitlines()),
            id='id', revision_side='head', path='x.py', revision_sha='r', snapshot_id='s')
    consumer = source('def consume(self): return self.ready')
    producer = source('def __init__(self, old):\n    if old: return\n    x = 1\n    y = x\n    self.ready = y')
    window = producer_window(producer, consumer)
    assert window['start_line'] == 11 and 'x = 1' in window['text']
    assert window['omitted'] == [[10, 10]]
    nested = source('def __init__(self):\n    def unused(self): self.ready = True')
    rebound = source('def __init__(self):\n    self = other\n    self.ready = True')
    assert producer_window(nested, consumer) is None
    assert producer_window(rebound, consumer) is None


def test_false_zero_and_true_one_do_not_collapse_during_sampling():
    import ast
    from core.intelligence.behavior import _changed_predicate_values, _domains
    pair = [ast.parse('x == False'), ast.parse('x == 0')]
    assert [type(v) for v in _changed_predicate_values('x', pair)][:2] == [bool, int]
    values, = _domains(['x'], [ast.parse('x is False'), ast.parse('x is True')])
    assert any(v is True for v in values) and any(type(v) is int and v == 1 for v in values)
