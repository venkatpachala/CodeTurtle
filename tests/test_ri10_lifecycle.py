"""Adversarial delivery, memory and budget controls over pinned source."""
from concurrent.futures import ThreadPoolExecutor
import json

import pytest

from core.review.budget import BudgetExceeded, ReviewBudget
from core.review.context_selection import pack_request_context
from core.review.continuity import DiscoveryMemory
from core.review.evidence_transport import EvidenceView
from core.review.source_tools import (SourceRequest, explore, finalize_navigation,
                                      mark_navigation_delivery)
from tests.test_context_questions import setup_case
from tests.test_repository_exploration import request


def prepared(tmp_path, value=1):
    prefix = 'class Cache:\n    def __init__(self):\n        self.ttl = '
    suffix = '\n    def expiry(self):\n        return self.ttl\n' + '# padding\n' * 450
    p, s, _, t, _ = setup_case(tmp_path, prefix+'0'+suffix, prefix+str(value)+suffix, {})
    t.evidence_view = EvidenceView(p, s)
    t.impact.budget.ceilings = (64, 256, 500000, 4)
    ops, rows = [], []
    for side in ('base', 'head'):
        for symbol in ('Cache.__init__', 'Cache.expiry'):
            t.read_source('app.py', symbol=symbol, side=side)
            obs, = [o for o in t.evidence_view.observations.values()
                    if o.scope_symbol == symbol and o.revision_side == side]
            if symbol.endswith('expiry'):
                ops.append(dict(side=side, observation_id=obs.id))
            else:
                rows.append(obs.model_dump(mode='json'))
    package = dict(path='app.py', symbol='Cache.expiry',
                   investigation={'evidence_admission': {'operations': ops}})
    return t, rows, package


def test_captured_but_unsent_does_not_enter_discovery_index(tmp_path):
    tools, _, packet = prepared(tmp_path)
    assert not DiscoveryMemory(tools.evidence_view).producers(packet)


def test_one_sided_producer_does_not_become_a_pair(tmp_path):
    tools, rows, packet = prepared(tmp_path)
    memory = DiscoveryMemory(tools.evidence_view)
    memory.remember(dict(changed_source=rows[:1]))
    assert not memory.producers(packet)


def test_altered_discovery_bytes_never_match_a_registered_id(tmp_path):
    tools, rows, packet = prepared(tmp_path)
    memory = DiscoveryMemory(tools.evidence_view)
    rows[0]['text'] += ' # forged'
    memory.remember(dict(changed_source=rows))
    assert not memory.producers(packet)


def test_swapped_consumer_sides_do_not_alias(tmp_path):
    tools, rows, packet = prepared(tmp_path)
    memory = DiscoveryMemory(tools.evidence_view)
    memory.remember(dict(changed_source=rows))
    assert len(memory.producers(packet)) == 2
    packet['investigation']['evidence_admission']['operations'][0]['side'] = 'head'
    assert not memory.producers(packet)


def test_repository_with_same_paths_cannot_supply_producers(tmp_path):
    a, b = tmp_path/'a', tmp_path/'b'
    a.mkdir()
    b.mkdir()
    _, foreign, _ = prepared(a)
    tools, _, packet = prepared(b, 3)
    memory = DiscoveryMemory(tools.evidence_view)
    memory.remember(dict(changed_source=foreign))
    assert not memory.producers(packet)


def test_memory_is_revalidated_after_registry_change(tmp_path):
    tools, rows, packet = prepared(tmp_path)
    memory = DiscoveryMemory(tools.evidence_view)
    memory.remember(dict(changed_source=rows))
    tools.evidence_view.observations.pop(rows[0]['id'])
    assert not memory.producers(packet)


def test_repeated_delivery_does_not_grow_memory(tmp_path):
    tools, rows, packet = prepared(tmp_path)
    memory = DiscoveryMemory(tools.evidence_view)
    for _ in range(5):
        memory.remember(dict(changed_source=rows))
    assert len(memory.delivered) == len(memory.producers(packet)) == 2


def test_parallel_claims_do_not_share_interpretations(tmp_path):
    tools, rows, packet = prepared(tmp_path)
    memory = DiscoveryMemory(tools.evidence_view)
    memory.remember(dict(changed_source=rows))
    sibling = dict(packet, symbol='Other.expiry')
    with ThreadPoolExecutor(max_workers=2) as pool:
        pair, absent = pool.map(memory.producers, (packet, sibling))
    assert len(pair) == 2 and absent == []


def call(t, calls, side='head', origin='hyp', line=3):
    req = request('read_source', 'app.py', side=side, line=line)
    return explore(t, SourceRequest.model_validate(req), calls=calls, review_budget=ReviewBudget(),
                   origin=origin, question='Which assignment?', capacity=True)


def encode(entry):
    return 'inspect\nPACKAGE\n' + json.dumps({'source_results': [
        {k: entry[k] for k in ('id', 'question', 'request', 'result')}]}, separators=(',', ':'))


def test_unavailable_line_has_no_evidence_identity(tmp_path):
    tools, _, _ = prepared(tmp_path)
    entry = call(tools, [], line=1000)
    assert entry['result']['error'] == 'line_out_of_range'
    assert not entry['lifecycle']['evidence_refs']


def test_duplicate_without_progress_stops_before_second_lookup(tmp_path):
    tools, _, _ = prepared(tmp_path)
    calls = []
    call(tools, calls)
    retry = call(tools, calls)
    assert retry['result']['error'] == 'duplicate_request' and not retry['attempted']


def test_distinct_side_is_a_new_lookup(tmp_path):
    tools, _, _ = prepared(tmp_path)
    calls = []
    newest = call(tools, calls)
    old = call(tools, calls, 'base')
    assert old['attempted'] and old['result']['revision_sha'] != newest['result']['revision_sha']


def test_compatible_lookup_reuses_bytes_without_transferring_delivery(tmp_path):
    tools, _, _ = prepared(tmp_path)
    calls = []
    first = call(tools, calls)
    mark_navigation_delivery(tools, calls, encode(first), 'semantic_proof')
    other = call(tools, calls, origin='sibling')
    assert other['reused'] and not other['delivered'] and first['delivered']


def test_cancel_after_capture_keeps_delivery_pending_in_artifact(tmp_path):
    tools, _, _ = prepared(tmp_path)
    calls = []
    entry = call(tools, calls)
    tools.impact.budget.review_budget = ReviewBudget()
    tools.impact.budget.review_budget.cancel()
    finalize_navigation(tools, calls)
    assert entry['lifecycle']['delivery'] == 'captured_not_delivered'
    assert entry['lifecycle']['evidence_refs']


def test_packed_transport_denial_is_not_delivery(tmp_path):
    tools, _, _ = prepared(tmp_path)
    calls = []
    entry = call(tools, calls)
    mark_navigation_delivery(tools, calls, encode(entry), 'semantic_proof', delivered=False, reason='denied')
    finalize_navigation(tools, calls)
    assert not entry['delivered'] and entry['lifecycle']['delivery_reason'] == 'denied'
    assert 'packed' in entry['lifecycle']['states']


def test_matching_id_with_different_request_is_not_feedback(tmp_path):
    tools, _, _ = prepared(tmp_path)
    calls = []
    entry = call(tools, calls)
    mark_navigation_delivery(tools, calls, encode(dict(entry, question='other')), 'semantic_discovery')
    assert not entry['delivered']


def test_duplicate_confirmation_does_not_repeat_stage_history(tmp_path):
    tools, _, _ = prepared(tmp_path)
    calls = []
    entry = call(tools, calls)
    for _ in range(2):
        mark_navigation_delivery(tools, calls, encode(entry), 'semantic_proof')
    assert entry['delivered_to'] == ['semantic_proof']


def test_soft_capacity_reclaimed_at_last_investigation_call():
    budget = ReviewBudget(max_model_calls=3, max_prompt_chars=50000)
    assert budget.packet_plan(22000, lane='investigation').target == 22000


def test_final_reservation_rechecks_advisory_snapshot():
    budget = ReviewBudget(max_prompt_chars=100)
    plan = budget.packet_plan(100, lane='investigation')
    budget.reserve('a', lane='discovery')
    assert budget.assess('b' * plan.limit, lane='investigation').reason == 'review_prompt_limit'
    with pytest.raises(BudgetExceeded, match='review model budget exhausted'):
        budget.reserve('b' * plan.limit, lane='investigation')
    assert budget.prompt_chars == 1


def test_expired_deadline_cannot_buy_tiny_followup():
    budget = ReviewBudget(max_wall_seconds=0)
    assert budget.packet_plan(10, lane='investigation').reason == 'deadline_exceeded'
    with pytest.raises(BudgetExceeded):
        budget.reserve('a', lane='investigation')
    assert budget.calls == 0


def test_mandatory_criteria_outlive_background():
    packet = pack_request_context(dict(explicit_requirements=['preserve behavior'],
        review_focus=['a' * 1000]), instruction='inspect', limit=500)
    assert packet['explicit_requirements'] == ['preserve behavior']
    assert packet['context_omissions']['present'] and not packet['review_focus']


def test_foreign_pending_id_cannot_reclaim_reserve():
    packet = pack_request_context(dict(source_results=[dict(id='old', result={'text': 'z' * 1000})]),
        instruction='inspect', limit=2000, optional_limit=500, pending_id='new')
    assert not packet.get('source_results')


def test_claim_group_is_not_split_on_overflow():
    from core.review.context_budget import MandatoryContextOverflow
    budget = ReviewBudget()
    with pytest.raises(MandatoryContextOverflow):
        pack_request_context(dict(context_observations=[dict(side=s, text='x' * 600)
            for s in ('base', 'head')]), instruction='proof', limit=1000)
    assert budget.calls == 0
