"""Generalized native03C source reuse, direction and bounded admission contracts."""
from dataclasses import replace
import json
from types import SimpleNamespace
import pytest
from tests.test_context_questions import setup_case
from core.review.context_selection import retrieve_context_questions
from core.repository_knowledge.snapshot_graph import LeadResult


def test_exact_lookup_source_reused_without_extra_capture(tmp_path):
    _,_,_,t,qs=setup_case(tmp_path)
    # Initial lexical import window is incomplete; first capture costs normal work.
    row=retrieve_context_questions(t,qs[:1])[0]
    assert row['role_status']=='retrieved'
    assert t.impact.budget.queries==2
    assert row['capture_status']=='fulfilled'
    used=t.impact.budget.queries
    other=retrieve_context_questions(t,[replace(qs[0],unit_id='other')])[0]
    assert other['observation_refs']==row['observation_refs']
    assert t.impact.budget.queries==used
    assert other['question']['id']!=row['question']['id']


def test_breadth_gives_active_owners_first_opportunity(tmp_path):
    _,s,_,t,qs=setup_case(tmp_path)
    other=replace(qs[0],unit_id='second',symbol='different')
    calls=[]
    original=t._graph_leads
    def spy(symbol,*args,**kwargs):
        calls.append((symbol,kwargs.get('side')))
        return original(symbol,*args,**kwargs)
    t._graph_leads=spy
    # Invalid seed still has an explicit outcome; scheduling itself is separately inspectable.
    from core.review.context_selection import schedule_questions
    ordered=schedule_questions([*qs,other])
    assert [(q.unit_id,q.side) for q in ordered][:2]==[(qs[0].unit_id,'head'),('second','head')]
    assert len(ordered)==3


@pytest.mark.parametrize('mutation',['text','side','revision','hash','range'])
def test_reuse_rejects_forged_canonical_source(tmp_path,mutation):
    _,_,_,t,qs=setup_case(tmp_path)
    row=retrieve_context_questions(t,qs[:1])[0]
    obs=t.impact.observations[row['observation_refs'][0]]
    changes={'text':{'text':'forged'},'side':{'revision_side':'base'},'revision':{'revision_sha':'0'*40},
             'hash':{'file_sha256':'0'*64},'range':{'start_line':2}}
    bad=obs.model_copy(update=changes[mutation])
    t.impact.observations[obs.id]=bad
    t.source_observations[obs.id]=bad
    t.impact.budget.queries=t.impact.budget.max_queries
    other=retrieve_context_questions(t,[replace(qs[0],unit_id='other')])[0]
    assert not other['observation_refs'] and other['role_status']=='deferred'


def test_relevant_graph_window_skips_lexical_but_retains_provenance(tmp_path):
    _,_,_,t,qs=setup_case(tmp_path)
    class Graph:
        def query(self,*a,**kw):
            return LeadResult('partial','coverage_unknown','manual',json.dumps([
                {'path':'client.py','line':3,'relation':'calls','source_path':'client.py','source_symbol':'submit',
                 'target_path':'app.py','target_symbol':'accept','resolution':'source_anchored_lead'}]))
    t.impact.graph=Graph()
    row=retrieve_context_questions(t,qs[:1])[0]
    assert row['role_status']=='retrieved'
    assert t.impact.budget.queries==1
    assert row['lookup']['lexical_status']=='not_requested'
    assert row['lookup']['relationships']


def test_unavailable_graph_keeps_lexical_eligible_and_failed_work_charged(tmp_path):
    _,_,_,t,qs=setup_case(tmp_path)
    class Graph:
        def query(self,*a,**kw):raise ValueError('unavailable')
    t.impact.graph=Graph()
    row=retrieve_context_questions(t,qs[:1])[0]
    assert row['role_status']=='retrieved' and t.impact.budget.queries==3
    assert row['lookup']['lexical_status']!='not_requested'


def test_last_admission_can_capture_complete_lookup_window(tmp_path):
    _,_,_,t,qs=setup_case(tmp_path)
    class Graph:
        def query(self,*a,**kw):return LeadResult('partial','coverage_unknown','manual',json.dumps([{'path':'client.py','line':3}]))
    t.impact.graph=Graph()
    t.impact.budget.queries=3
    row=retrieve_context_questions(t,qs[:1])[0]
    assert row['role_status']=='retrieved' and t.impact.budget.queries==4


def test_oversized_graph_witness_keeps_lexical_eligible(tmp_path):
    # Graph sees a valid but too-large caller. Lexical can find a separate fitting caller.
    _,_,_,t,qs=setup_case(tmp_path,extras={
        'large.py':'from app import accept\ndef large(x):\n    return accept("'+'x'*4100+'")\n',
        'small.py':'from app import accept\ndef small(x):\n    return accept(x)\n'})
    class Graph:
        def query(self,*a,**kw):return LeadResult('partial','unknown','manual',json.dumps([{'path':'large.py','line':3}]))
    t.impact.graph=Graph()
    row=retrieve_context_questions(t,qs[:1])[0]
    assert row['role_status']=='retrieved' and row['observations'][0]['path']=='small.py'
    assert row['lookup']['lexical_status']!='not_requested'
    assert len(row['observations'][0]['text'])<=4000


def test_invalid_graph_source_does_not_block_lexical(tmp_path):
    _,_,_,t,qs=setup_case(tmp_path,extras={'broken.py':'not valid python (\n',
        'client.py':'from app import accept\ndef submit(x):\n    return accept(x)\n'})
    class Graph:
        def query(self,*a,**kw):return LeadResult('partial','unknown','manual',json.dumps([{'path':'broken.py','line':1}]))
    t.impact.graph=Graph()
    row=retrieve_context_questions(t,qs[:1])[0]
    assert row['role_status']=='retrieved' and row['observations'][0]['path']=='client.py'
    assert row['lookup']['candidate_errors']


def test_provider_specific_cache_keys_do_not_hide_lexical_work(tmp_path):
    _,_,_,t,_=setup_case(tmp_path)
    graph=t.impact.query('accept',path='app.py',providers='graph')
    assert graph['lexical_status']=='not_requested' and t.impact.budget.queries==0
    lexical=t.impact.query('accept',path='app.py',providers='lexical')
    assert lexical['matches'] and t.impact.budget.queries==1
    assert t.impact.query('accept',path='app.py',providers='graph')==graph
    assert t.impact.budget.queries==1


def test_reused_source_reference_metadata_obeys_shared_character_cap(tmp_path):
    _,_,_,t,qs=setup_case(tmp_path)
    row=retrieve_context_questions(t,qs[:1])[0]
    used=t.impact.budget.queries
    t.impact.budget.max_chars=t.impact.budget.chars
    other=retrieve_context_questions(t,[replace(qs[0],unit_id='new')])[0]
    assert other['role_status']=='clipped' and not other['observation_refs']
    assert t.impact.budget.queries==used
