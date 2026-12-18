"""Required bounded context, rather than optional provider presence, drives health."""
from types import SimpleNamespace
import pytest
from tests.test_snapshot_graphify import make_graph, IDENTITY
from core.agent.bundle_agent import AgentRunResult
from core.runtime.review_runtime import ReviewRuntime


def inspected(bundle):
    return [dict(unit_id=u.id, status='inspected', behavioral_delta='literal changed',
                 hypothesis_outcome='bounded inspection completed', evidence_refs=[u.id]) for u in bundle.units]


def run_context(provider, snap):
    return SimpleNamespace(review_snapshot=snap,input_provider=provider,
        files_changed=['src/lib/api.py','src/lib/client.py'],full_diff=provider.diff(snap),
        pr_head_sha=snap.head_sha,pr_base_sha=snap.base_sha)


@pytest.mark.parametrize('enabled',[False,True])
def test_adequate_lexical_lookup_does_not_fail_for_optional_graph(make_graph,monkeypatch,enabled):
    p,s,store,_=make_graph('05_unchanged_caller')
    from config import settings
    monkeypatch.setattr(settings,'graphify_enabled',enabled)
    monkeypatch.setattr(settings,'graphify_snapshot_artifact_dir',str(store.root/'missing'))
    monkeypatch.setattr('core.repository_knowledge.graph_artifacts.installed_identity',lambda:IDENTITY)
    class Inspector:
        def run_result(self,bundle,tools):
            assert tools.graph_callers('check')['matches']
            return AgentRunResult(status='VALID_EMPTY',assessments=inspected(bundle))
    result=ReviewRuntime(agent=Inspector()).run(run_context(p,s))
    assert result.health.status=='completed'
    assert not any(stage.code=='graph_unavailable' for stage in result.health.stages)
    ledger=result.provenance['context_obligations']
    assert any(o['operation']=='callers' and o['status']=='satisfied' for o in ledger)
    assert all(o['snapshot_id']==s.id for o in ledger)


def test_missing_required_evidence_degrades_even_with_graph(make_graph,monkeypatch):
    p,s,store,_=make_graph('05_unchanged_caller')
    from config import settings
    monkeypatch.setattr(settings,'graphify_enabled',True)
    monkeypatch.setattr(settings,'graphify_snapshot_artifact_dir',str(store.root))
    monkeypatch.setattr('core.repository_knowledge.graph_artifacts.installed_identity',lambda:IDENTITY)
    class Inspector:
        def run_result(self,bundle,tools):
            tools.graph_callers('check')
            return AgentRunResult(status='VALID_EMPTY',assessments=inspected(bundle),
                contract_assessments=[{'unit_id':bundle.units[0].id,'missing_evidence':['caller contract unavailable']}])
    context=run_context(p,s)
    context.files_changed=['src/lib/api.py']
    result=ReviewRuntime(agent=Inspector()).run(context)
    assert result.health.status=='partial'
    assert not result.approval_eligible
    assert any(o['status']=='unresolved' and o['operation']=='contract_evidence'
               for o in result.provenance['context_obligations'])

from core.review.context_health import request_outcome, context_obligations, apply_context_health, valid_recorded_obligations
from core.review.contract import ReviewHealth, ReviewCoverage
from core.repository_knowledge.snapshot_graph import SnapshotLeadRetrieval, RetrievalBudget, LeadResult
from core.input.tools import SnapshotBundleTools
from core.runtime.models import Bundle
from core.verification.diff_index import build_diff_index


@pytest.mark.parametrize('result,status',[
    ({'matches':[{'path':'witness.py'}],'graph_status':'unavailable','lexical_status':'success'},'satisfied'),
    ({'matches':[{}],'graph_status':'ambiguous','lexical_status':'success'},'satisfied'),
    ({'matches':[],'graph_status':'ambiguous','lexical_status':'empty'},'ambiguous'),
    ({'matches':[],'lexical_status':'empty'},'unresolved'),
    ({'matches':[{}],'truncated':True},'clipped'),
    ({'truncated':True,'lexical_status':'budget_exhausted'},'deferred'),
    ({'error':'stale_source'},'unavailable'),
])
def test_request_status_is_separate_from_graph_presence(make_graph,result,status):
    _,s,_,_=make_graph()
    row=request_outcome(s,'callers',result,symbol='leaf')
    assert row['status']==status and row['snapshot_id']==s.id and row['revision_sha']==s.head_sha


@pytest.mark.parametrize('bad_side',['foreign',''])
def test_invalid_source_side_preserves_denial(make_graph,bad_side):
    p,s,_,_=make_graph()
    tools=SnapshotBundleTools(Bundle(id='B',paths=['ops.py']),index=build_diff_index(p.diff(s)),provider=p,snapshot=s)
    assert tools.read_source('ops.py',side=bad_side)['status']=='denied'
    assert next(iter(tools.context_obligations.values()))['status']=='unavailable'


def test_cached_queries_do_not_reset_or_duplicate_obligations(make_graph):
    p,s,_,graph=make_graph()
    retrieval=SnapshotLeadRetrieval(p,s,graph=graph,budget=RetrievalBudget(max_queries=2))
    first=retrieval.query('leaf',side='base')
    old=list(retrieval.context_queries.values())
    assert retrieval.query('leaf',side='base')==first
    assert list(retrieval.context_queries.values())==old and retrieval.budget.queries==2
    assert old[0]['revision_sha']==s.base_sha and old[0]['side']=='base'
    retrieval.query('entry',side='head')
    assert list(retrieval.context_queries.values())[-1]['status']=='deferred'


@pytest.mark.parametrize('kind',['corrupt','stale','conflict'])
def test_provider_defects_remain_diagnostic_if_fallback_fulfills_request(make_graph,kind):
    p,s,store,graph=make_graph('01_direct')
    if kind=='conflict':
        class Conflict:
            def query(self,*args,**kwargs):return LeadResult('ambiguous','conflicting_or_ambiguous_identity')
        graph=Conflict()
    else:
        import json
        from core.repository_knowledge.graph_artifacts import encode
        target=store.path(p,s)
        if kind=='corrupt':target.write_bytes(b'{')
        else:
            body=json.loads(target.read_text());body['identity']['revision']='stale';target.write_bytes(encode(body))
    retrieval=SnapshotLeadRetrieval(p,s,graph=graph)
    assert retrieval.search('leaf')['matches']
    row=next(iter(retrieval.context_queries.values()))
    assert row['status']=='satisfied' and row['lexical_status']=='success'
    assert row['graph_status'] in {'unavailable','ambiguous'}


def test_shared_budget_clipping_degrades_required_context(make_graph):
    p,s,_,graph=make_graph()
    retrieval=SnapshotLeadRetrieval(p,s,graph=graph,budget=RetrievalBudget(max_chars=1))
    result=retrieval.search('leaf')
    assert result['truncated'] and not result['matches']
    health=ReviewHealth(status='completed');unresolved=[]
    apply_context_health(health,unresolved,list(retrieval.context_queries.values()))
    assert health.status=='partial' and unresolved[0]['status']=='clipped'
    assert 'verification' not in unresolved[0]


def test_required_unplannable_and_deferred_requests_are_retained(make_graph):
    from core.agent.bundle_agent import BundleAgent
    from core.agent.hypothesis import ReviewHypothesis
    p,s,_,_=make_graph()
    tools=SnapshotBundleTools(Bundle(id='B',paths=['ops.py']),index=build_diff_index(p.diff(s)),provider=p,snapshot=s)
    hyp=ReviewHypothesis(id='H',bundle_id='B',file='ops.py',observation='changed',hypothesis='may fail',required_evidence=['callers'])
    BundleAgent(llm=lambda _: '')._collect_evidence([hyp],tools,[{}]*12)
    statuses={o['status'] for o in tools.context_obligations.values()}
    assert statuses=={'deferred','unavailable'}


@pytest.mark.parametrize('mutation',[{'snapshot_id':'stale'},{'revision_sha':'stale'},{'status':[]},{'bundle_id':'other'}])
def test_checkpoint_accounting_is_identity_checked(make_graph,mutation):
    _,s,_,_=make_graph()
    row=request_outcome(s,'read_source',{'status':'success'},bundle_id='B',path='ops.py')
    assert valid_recorded_obligations([row],s,'B')
    row.update(mutation)
    assert not valid_recorded_obligations([row],s,'B')
    ledger=context_obligations(s,ReviewCoverage(),[{'bundle_id':'B','context_obligations':[row]}])
    assert ledger[0]['reason']=='invalid_context_record'


@pytest.mark.parametrize('status,attempted,expected',[('not_assessed',False,'deferred'),('unresolved',True,'unresolved')])
def test_requirement_work_without_capture_gaps_is_not_complete(make_graph,status,attempted,expected):
    _,s,_,_=make_graph()
    run=SimpleNamespace(status=status,attempted=attempted,reason='required context unavailable',gaps=(),requirement=SimpleNamespace(id='R'))
    ledger=context_obligations(s,ReviewCoverage(),[],requirement_runs=[run])
    assert ledger[0]['status']==expected and ledger[0]['base_sha']==s.base_sha and ledger[0]['head_sha']==s.head_sha


def test_failed_and_skipped_health_are_not_upgraded(make_graph):
    _,s,_,_=make_graph()
    for status in ['failed','skipped']:
        health=ReviewHealth(status=status)
        apply_context_health(health,[],[request_outcome(s,'callers',{'matches':[]})])
        assert health.status==status


def test_semantic_packaging_omission_is_recorded_without_changing_prompt(tmp_path,monkeypatch):
    import json
    from tests.test_semantic_review import pinned_tools, assessment
    from core.agent.bundle_agent import BundleAgent
    bundle,tools=pinned_tools(tmp_path)
    bundle.units[0]['symbols']=['request']
    monkeypatch.setattr(tools,'graph_callers',lambda _:dict(matches=[{'path':f'caller{i}.py'} for i in range(4)],truncated=False))
    def respond(prompt):
        context=json.loads(prompt.split('\nPACKAGE\n')[1])['impact_context'][0]
        assert len(context['matches'])==3 and context['package_clipped']
        return json.dumps({'assessments':[assessment()]})
    BundleAgent(llm=respond,discovery_protocol='semantic').run_result(bundle,tools)
    assert any(row['operation']=='caller_packaging' and row['status']=='clipped' for row in tools.context_obligations.values())


def test_lexical_inventory_omissions_and_empty_lookup_are_not_complete(make_graph):
    from core.input.impact import SnapshotImpactIndex
    p,s,_,_=make_graph()
    index=SnapshotImpactIndex(p,s,max_files=0)
    assert index.search('leaf')['truncated']
    assert next(iter(index.context_queries.values()))['status']=='clipped'
    index=SnapshotImpactIndex(p,s)
    assert not index.search('not_present')['matches']
    assert next(iter(index.context_queries.values()))['status']=='unresolved'


def test_direct_callee_error_is_a_required_context_gap(make_graph):
    p,s,_,_=make_graph()
    tools=SnapshotBundleTools(Bundle(id='B',paths=['ops.py']),index=build_diff_index(p.diff(s)),provider=p,snapshot=s)
    assert tools.callee_contract('NotValid')['status']=='denied'
    assert next(iter(tools.context_obligations.values()))['status']=='unavailable'


def test_dynamic_lookup_does_not_erase_separate_contract_obligation(make_graph):
    p,s,_,graph=make_graph('11_dynamic')
    retrieval=SnapshotLeadRetrieval(p,s,graph=graph)
    result=retrieval.search('leaf')
    assert result['matches']
    rows=context_obligations(s,ReviewCoverage(),[{'bundle_id':'B','contract_assessments':[
        {'unit_id':'U','missing_evidence':['dynamic caller contract unresolved']}]}],queries=retrieval.context_queries.values())
    assert any(row['status']=='satisfied' and row['operation']=='callers' for row in rows)
    assert any(row['status']=='unresolved' and row['operation']=='contract_evidence' for row in rows)
    health=ReviewHealth(status='completed');apply_context_health(health,[],rows)
    assert health.status=='partial'


def test_cached_work_status_is_recomputed_without_model_calls(make_graph):
    from core.review.context_health import replay_context_work
    p,s,_,_=make_graph()
    tools=SnapshotBundleTools(Bundle(id='B',paths=['ops.py']),index=build_diff_index(p.diff(s)),provider=p,snapshot=s)
    row=request_outcome(s,'callers',{'matches':[{}]},bundle_id='B',symbol='does_not_exist')
    record={'context_obligations':[row]}
    replay_context_work(tools,record)
    assert record['context_obligations'][0]['status']=='unresolved'
    assert record['context_obligations'][0]['snapshot_id']==s.id


def test_nonreplayable_checkpoint_context_requires_recapture(make_graph):
    from core.review.context_health import replay_context_work
    p,s,_,_=make_graph()
    tools=SnapshotBundleTools(Bundle(id='B',paths=['ops.py']),index=build_diff_index(p.diff(s)),provider=p,snapshot=s)
    row=request_outcome(s,'caller_packaging',{'truncated':True},bundle_id='B',symbol='leaf')
    with pytest.raises(ValueError,match='recapture'):
        replay_context_work(tools,{'context_obligations':[row]})


def test_zero_context_contrast_resume_does_not_add_caller_lookups(make_graph,monkeypatch):
    from core.review.context_health import replay_context_work
    p,s,_,_=make_graph()
    tools=SnapshotBundleTools(Bundle(id='B',paths=['ops.py'],symbols=['leaf']),index=build_diff_index(p.diff(s)),provider=p,snapshot=s)
    monkeypatch.setattr(tools.impact,'search',lambda *a,**k:pytest.fail('contrast resume added lookup'))
    record={'context_obligations':[],'discovery_protocol':'semantic-v1','stage_status':{'discovery':'PURE_CONTRACT_INTERPRETATION'}}
    replay_context_work(tools,record)
    assert record['context_obligations']==[]


def test_ambiguous_cached_seed_selection_recaptures_instead_of_adding_work(make_graph,monkeypatch):
    from core.review.context_health import replay_context_work
    p,s,_,_=make_graph()
    bundle=Bundle(id='B',paths=['ops.py'],units=[{'id':'U','symbols':['leaf','entry','another']}])
    tools=SnapshotBundleTools(bundle,index=build_diff_index(p.diff(s)),provider=p,snapshot=s)
    monkeypatch.setattr(tools.impact,'search',lambda *a,**k:pytest.fail('ambiguous resume added lookup'))
    record={'context_obligations':[],'stage_status':{'discovery':'SEMANTIC_CONTRACT'},'admission':[{'unit_id':'U','selected':True}]}
    with pytest.raises(ValueError,match='recapture'):
        replay_context_work(tools,record)
