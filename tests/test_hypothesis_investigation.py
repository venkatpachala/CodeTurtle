"""Offline Phase05 runtime contracts; fixture source is never executed."""
import json
from tests.test_semantic_review import pinned_tools, assessment, proof_for
from core.agent.bundle_agent import BundleAgent


def test_default_semantic_proof_carries_hypothesis_obligations(tmp_path):
    bundle, tools = pinned_tools(tmp_path)
    packages = []
    def respond(prompt):
        if 'source_spans' not in prompt:
            return json.dumps({'assessments': [assessment(regression=True)]})
        package = json.loads(prompt.split('\nPACKAGE\n')[1])
        packages.append(package)
        return json.dumps(proof_for(prompt))
    result = BundleAgent(llm=respond, discovery_protocol='semantic').run_result(bundle, tools)
    row = result.proof_runs[0]['investigation']
    assert row['hypothesis_id'] == result.hypotheses[0].id
    assert row['root_cause_id'] == result.hypotheses[0].root_cause_id
    assert packages[0]['investigation']['id'] == row['id']
    assert {o['role'] for o in row['obligations']} >= {'base_operation', 'head_operation', 'introduced_behavior'}
    assert row['false_rejection'] == 'not_adjudicated'
    assert row['semantic_correctness'] == 'not_verified'
    assert row['disposition'] == 'supported'
    assert len(result.candidates) == 1

import pytest
from types import SimpleNamespace
from core.agent.semantic import ChangeAssessment, RegressionLead, RegressionProof
from core.agent.hypothesis import ReviewHypothesis
from core.domain.finding_verification import DispositionAssessment
from core.review import investigation
from core.intent.observations import collect_observations
from core.review.evidence_transport import EvidenceView
from tests.test_input_snapshot import git


def run_scripted(bundle, tools, row=None, answer=None):
    row = row or assessment(regression=True)
    prompts = []
    def respond(prompt):
        prompts.append(prompt)
        if 'source_spans' not in prompt:
            return json.dumps({'assessments': [row]})
        return json.dumps(answer(prompt) if answer else proof_for(prompt))
    result = BundleAgent(llm=respond, discovery_protocol='semantic').run_result(bundle, tools)
    return result, prompts


def test_authenticated_source_reuse_avoids_additional_capture(tmp_path, monkeypatch):
    bundle, tools = pinned_tools(tmp_path)
    observations, _ = collect_observations(tools.provider, tools.snapshot, ('app.py',))
    tools.evidence_view = EvidenceView(tools.provider, tools.snapshot, observations=observations)
    tools.source_observations.update({o.id:o for o in observations})
    def forbidden(*a, **k):
        raise AssertionError('redundant source capture')
    monkeypatch.setattr(tools, 'read_source', forbidden)
    result, _ = run_scripted(bundle, tools)
    assert len(result.candidates) == 1
    assert all(c['result'].get('reused_observation_id') for c in result.tool_calls if c['request']['tool']=='read_source')


def test_explicit_authority_is_original_criterion_not_model_echo(tmp_path):
    from tests.test_evidence_transport import intent_for
    bundle, tools = pinned_tools(tmp_path)
    intent = intent_for(tmp_path)
    tools.evidence_view = EvidenceView(tools.provider,tools.snapshot,intent=intent)
    bundle.requirements = [intent.items[0].model_dump(mode='json')]
    row = assessment(regression=True)
    row.update(contract_basis='explicit_requirement', contract_reference='contract', contract='model paraphrase')
    result, prompts = run_scripted(bundle, tools, row)
    assert result.candidates[0].invariant == intent.items[0].acceptance_criterion
    ledger = result.proof_runs[0]['investigation']
    assert ledger['requirement']['source_hash'] == intent.source.content_hash
    assert ledger['requirement']['requirement']['acceptance_criterion'] in prompts[-1]


def test_missing_requirement_authority_is_not_semantic_refutation(tmp_path):
    bundle, tools = pinned_tools(tmp_path)
    row = assessment(regression=True)
    row.update(contract_basis='explicit_requirement', contract_reference='untrusted')
    bundle.requirements=[dict(id='untrusted',paths=['app.py'],acceptance_criterion='untrusted criterion')]
    tools.evidence_view=EvidenceView(tools.provider,tools.snapshot)
    result, prompts = run_scripted(bundle, tools, row)
    assert not result.candidates
    ledger = result.proof_runs[0]['investigation']
    assert ledger['disposition']=='unresolved'
    assert ledger['false_rejection']=='not_adjudicated'
    assert len(prompts)==1


def ledger_with_invocation(tmp_path, before, after, *, trigger='score(x=5)', expected='True'):
    bundle, tools = pinned_tools(tmp_path)
    (tmp_path/'app.py').write_text(before)
    git(tmp_path,'commit','-am','predicate base')
    base = git(tmp_path,'rev-parse','HEAD')
    (tmp_path/'app.py').write_text(after)
    git(tmp_path,'commit','--allow-empty','-am','predicate head')
    tools.snapshot=tools.provider.resolve(base)
    tools.evidence_view=EvidenceView(tools.provider,tools.snapshot)
    obs,_=collect_observations(tools.provider,tools.snapshot,('app.py',))
    tools.evidence_view.register(obs)
    tools.source_observations={o.id:o for o in obs}
    lead=RegressionLead(symbol='score',trigger=trigger,expected=dict(kind='return_value',property='return_value',value=expected),
                        suspected=dict(kind='return_value',property='return_value',value='False' if expected=='True' else 'True'))
    hyp=ReviewHypothesis(id='H-001',bundle_id=bundle.id,file='app.py',symbol='score',observation='changed predicate',
                         hypothesis='provided invocation violates contract',root_cause_id='root')
    assessment_row=ChangeAssessment.model_validate(assessment(regression=True))
    resolved=SimpleNamespace(observations=tuple(obs),packet=lambda:{'original_requirements':[]})
    row=investigation.prepare(hyp,lead,assessment_row,tools,bundle,[],resolved)
    return row,tools


def observed_proof(base='True',head='False',conclusion='violation_supported'):
    def obs(value,side):
        return dict(kind='return_value',property='return_value',value=value,source=dict(evidence_id=side,start_line=2,end_line=2))
    return RegressionProof(conclusion=conclusion,reason='scripted judgment',base=obs(base,'base'),head=obs(head,'head'),missing_evidence=[])


@pytest.mark.parametrize('before,after,x,base,head',[
    ('x <= 10','x < 10',10,'True','False'),
    ('x >= 10','x > 10',10,'True','False'),
    ('x is None','x is not None',None,'True','False'),
])
def test_changed_predicate_support_is_scoped_not_requirement_authority(tmp_path,before,after,x,base,head):
    row,_=ledger_with_invocation(tmp_path,f'def score(x):\n    return {before}\n',f'def score(x):\n    return {after}\n',trigger=f'score(x={x!r})')
    assert row['invocation_status']=='evaluated'
    assert row['invocation']['base']['value']==base and row['invocation']['head']['value']==head
    state=investigation.conclude(row,observed_proof(base,head),DispositionAssessment(work_status='completed',protocol_status='valid',evidence_status='valid'),validated_support=True)
    assert state=='supported'
    assert row['semantic_correctness']=='not_verified'
    assert next(o for o in row['obligations'] if o['role']=='expectation_authority')['status']=='unresolved'


def test_inverse_repair_scoped_refutation_and_contradictory_model(tmp_path):
    row,_=ledger_with_invocation(tmp_path,'def score(x):\n    return x < 5\n','def score(x):\n    return x <= 5\n')
    # A contradictory assertion cannot erase the mechanically observed HEAD True.
    assert investigation.conclude(row,observed_proof('False','False'),DispositionAssessment(work_status='completed',protocol_status='valid'),validated_support=True)=='unresolved'
    assert row['mechanical_conflict']
    assert row['assessment']['disposition']=='unresolved'
    # When interpretation agrees, only this supplied invocation is refuted.
    row['mechanical_conflict']=False
    assert investigation.conclude(row,observed_proof('False','True','violation_refuted'),DispositionAssessment(work_status='completed',protocol_status='valid'))=='refuted'
    assert row['refutation_scope']=={'symbol':'score','inputs':{'x':5}}
    assert row['false_rejection']=='not_adjudicated'


@pytest.mark.parametrize('status',['unresolved','ambiguous','unavailable','clipped','deferred','available_uninspected'])
def test_required_relationship_is_not_satisfied_by_successful_lookup(tmp_path,status):
    row,_=ledger_with_invocation(tmp_path,'def score(x):\n    return x <= 5\n','def score(x):\n    return x < 5\n')
    row['obligations'].append(dict(role='relationship:caller',required=True,status=status,side='head'))
    assert investigation.conclude(row,observed_proof(),DispositionAssessment(work_status='completed',protocol_status='valid'),validated_support=True)==('deferred' if status=='deferred' else 'unresolved')


def test_unsupported_invocation_and_budget_deferral_are_distinct(tmp_path):
    row,_=ledger_with_invocation(tmp_path,'def score(x):\n    return external(x)\n','def score(x):\n    return external(x)+1\n')
    assert row['invocation_status']=='unsupported'
    assert investigation.conclude(row,None,DispositionAssessment(work_status='deferred',disposition='deferred',reason_code='budget_exhausted'))=='deferred'
    assert row['assessment']['protocol_status']=='not_checked'
    assert row['false_rejection']=='not_adjudicated'


def test_role_delivery_cannot_be_forged_by_observation_presence():
    row={'hypothesis_id':'H-1','obligations':[dict(role='relationship:q',required=True,status='available_uninspected')]}
    tools=SimpleNamespace(context_questions={'q':dict(role_status='retrieved',observation_refs=['obs'],delivered_to=[])})
    investigation.delivered_roles(row,tools,prompt_sha256='a'*64)
    assert investigation.blocked(row)
    tools.context_questions['q'].update(role_status='fulfilled',delivered_to=['semantic_proof'],
                                        proof_delivery_receipts=[('H-1','a'*64)])
    investigation.delivered_roles(row,tools,prompt_sha256='a'*64)
    assert not investigation.blocked(row)


def test_historical_investigation_must_recapture():
    from core.review.context_health import replay_context_work
    with pytest.raises(ValueError,match='authenticated recapture'):
        replay_context_work(None,{'proof_runs':[{'investigation':{'disposition':'supported'}}]})

@pytest.mark.parametrize('default,binding', [('', 'incompatible'), ('=0', 'compatible')])
def test_cross_file_binding_propositions_preserve_side_and_default(tmp_path,default,binding):
    bundle,tools=pinned_tools(tmp_path)
    (tmp_path/'app.py').write_text('def request(value):\n    return value\n')
    (tmp_path/'caller.py').write_text('from app import request\ndef public(value):\n    return request(value)\n')
    git(tmp_path,'add','caller.py')
    git(tmp_path,'commit','-am','caller baseline')
    base=git(tmp_path,'rev-parse','HEAD')
    (tmp_path/'app.py').write_text(f'def request(value, extra{default}):\n    return value\n')
    git(tmp_path,'commit','-am','signature change')
    tools.snapshot=tools.provider.resolve(base)
    obs,_=collect_observations(tools.provider,tools.snapshot,('app.py','caller.py'))
    tools.evidence_view=EvidenceView(tools.provider,tools.snapshot,observations=obs)
    tools.source_observations={o.id:o for o in obs}
    lead=RegressionLead(symbol='request',trigger='public(value=1)',expected=dict(kind='return_value',property='return',value='1'),suspected=dict(kind='raises',property='return',value='TypeError'))
    hyp=ReviewHypothesis(id='H-001',bundle_id=bundle.id,file='app.py',symbol='request',observation='signature changed',hypothesis='caller incompatible',root_cause_id='call-root')
    resolved=SimpleNamespace(observations=tuple(obs),packet=lambda:{'original_requirements':[]})
    row=investigation.prepare(hyp,lead,ChangeAssessment.model_validate(assessment(regression=True)),tools,bundle,[],resolved)
    assert next(f for f in row['mechanical_facts'] if f['side']=='head')['binding']==binding
    evidence=[e for e in row['evidence'] if e['proposition']=='argument_binding']
    assert next(e for e in evidence if e['side']=='base')['direction']=='contextual'
    assert next(e for e in evidence if e['side']=='head')['direction']==('supporting' if binding=='incompatible' else 'opposing')
    # A shared view alone does not admit a foreign caller into this allegation.
    resolved.observations=tuple(o for o in obs if o.path=='app.py')
    scoped=investigation.prepare(hyp,lead,ChangeAssessment.model_validate(assessment(regression=True)),tools,bundle,[],resolved)
    assert not scoped['mechanical_facts']


def test_two_root_causes_keep_independent_investigations(tmp_path):
    bundle,tools=pinned_tools(tmp_path)
    before='def request():\n    method = "GET"\n    return method\n\ndef write():\n    method = "PUT"\n    return method\n'
    (tmp_path/'app.py').write_text(before)
    git(tmp_path,'commit','-am','two contracts')
    base=git(tmp_path,'rev-parse','HEAD')
    (tmp_path/'app.py').write_text(before.replace('GET','POST').replace('PUT','DELETE'))
    git(tmp_path,'commit','-am','two distinct operations')
    tools.snapshot=tools.provider.resolve(base)
    bundle.units=[dict(id='CU-A',path='app.py',kind='source',start_line=2),dict(id='CU-B',path='app.py',kind='source',start_line=6)]
    def respond(prompt):
        package=json.loads(prompt.split('\nPACKAGE\n')[1])
        if 'source_spans' in package:
            values={};line=2 if package['expected']['value']=='GET' else 6
            for side,value in [('base',package['expected']['value']),('head',package['suspected']['value'])]:
                span=next(s for s in package['source_spans'] if s['side']==side and s['start_line']==s['end_line']==line)
                values[side]=dict(kind='literal',property='method',value=value,span_id=span['span_id'])
            return json.dumps(dict(conclusion='violation_supported',reason='independent operation contract',missing_evidence=[],**values))
        rows=[]
        for uid,symbol,old,new in [('CU-A','request','GET','POST'),('CU-B','write','PUT','DELETE')]:
            row=assessment(uid,regression=True)
            row['hypothesis']=dict(symbol=symbol,trigger=symbol+'()',expected=dict(kind='literal',property='method',value=old),suspected=dict(kind='literal',property='method',value=new))
            rows.append(row)
        return json.dumps({'assessments':rows})
    result=BundleAgent(llm=respond,discovery_protocol='semantic').run_result(bundle,tools)
    assert len(result.hypotheses)==len(result.candidates)==2
    assert len({p['investigation']['root_cause_id'] for p in result.proof_runs})==2
    assert len({p['investigation']['id'] for p in result.proof_runs})==2


def test_unresolved_obligations_reach_existing_context_health(tmp_path):
    from core.review.context_health import context_obligations
    bundle,tools=pinned_tools(tmp_path)
    run={'bundle_id':bundle.id,'proof_runs':[{'investigation':{'snapshot_id':tools.snapshot.id,'id':'INV-test',
        'hypothesis_id':'H-001','root_cause_id':'root','obligations':[dict(role='caller',required=True,status='available_uninspected',side='head')]}}]}
    rows=context_obligations(tools.snapshot,SimpleNamespace(assessments=[]),[run])
    row=next(r for r in rows if r['operation']=='hypothesis_investigation')
    assert row['status']=='unresolved' and row['hypothesis_id']=='H-001'


def test_pressure_does_not_expand_request_budget(tmp_path,monkeypatch):
    import core.review.context_budget as budget
    bundle,tools=pinned_tools(tmp_path)
    monkeypatch.setattr(budget,'context_character_limit',lambda:2500)
    result,prompts=run_scripted(bundle,tools)
    assert not result.candidates
    assert all(len(p)<=2500 for p in prompts)
    assert result.status in {'PARTIAL','INVALID_SCHEMA','BUDGET_EXHAUSTED'}


def scripted_predicate_runtime(tmp_path, *, expected, suspected, base_value, head_value, monkeypatch=None):
    tmp_path.mkdir(parents=True,exist_ok=True)
    row,tools=ledger_with_invocation(tmp_path,'def score(x):\n    return x <= 10\n','def score(x):\n    return x < 10\n',trigger='score(x=10)',expected=expected)
    bundle=tools.bundle
    bundle.units[0].update(symbols=['score'],excerpt='-    return x <= 10\n+    return x < 10')
    proposal=assessment(regression=True)
    proposal['hypothesis']=dict(symbol='score',trigger='score(x=10)',expected=dict(kind='return_value',property='return_value',value=expected),suspected=dict(kind='return_value',property='return_value',value=suspected))
    def answer(prompt):
        package=json.loads(prompt.split('\nPACKAGE\n')[1])
        values={}
        for side,value in [('base',base_value),('head',head_value)]:
            span=next(s for s in package['source_spans'] if s['side']==side and s['start_line']==s['end_line']==2)
            values[side]=dict(kind='return_value',property='return_value',value=value,span_id=span['span_id'])
        return dict(conclusion='violation_supported',reason='scripted claim',missing_evidence=[],**values)
    if monkeypatch is not None:
        def without_gate(row,proof,typed,**kwargs):
            row['assessment']=typed.model_dump(mode='json')
            row['reason']='gate_disabled_local_comparator'
            return 'supported'
        monkeypatch.setattr(investigation,'conclude',without_gate)
    return run_scripted(bundle,tools,proposal,answer)[0]


def test_default_semantic_contradiction_withholds_candidate(tmp_path):
    result=scripted_predicate_runtime(tmp_path,expected='False',suspected='True',base_value='False',head_value='True')
    ledger=result.proof_runs[0]['investigation']
    assert not result.candidates and result.status=='PARTIAL'
    assert ledger['mechanical_conflict'] and ledger['disposition']=='unresolved'
    assert result.proof_runs[0]['assessment']['disposition']=='unresolved'


def test_investigation_off_on_frozen_scripted_proposal(tmp_path,monkeypatch):
    # Local ablation of the new gate only. Same allegation and source bytes;
    # this is a deterministic admission comparison, not model quality.
    active=scripted_predicate_runtime(tmp_path/'on',expected='False',suspected='True',base_value='False',head_value='True')
    legacy=scripted_predicate_runtime(tmp_path/'off',expected='False',suspected='True',base_value='False',head_value='True',monkeypatch=monkeypatch)
    assert len(legacy.candidates)==1 and len(active.candidates)==0
    assert legacy.request_attempts==active.request_attempts==2
    assert active.proof_runs[0]['investigation']['false_rejection']=='not_adjudicated'


@pytest.mark.parametrize('protected',[True,False])
def test_default_proof_uses_only_active_head_guard(tmp_path,protected):
    before='def score(x):\n    if x is None:\n        return 0\n    return len(x)\n'
    after=before if protected else 'def score(x):\n    return len(x)\n'
    row,tools=ledger_with_invocation(tmp_path,before,after,trigger='x is None',expected='0')
    bundle=tools.bundle
    proposal=assessment(regression=True)
    proposal['hypothesis']=dict(symbol='score',trigger='x is None',expected=dict(kind='return_value',property='return',value='0'),suspected=dict(kind='raises',property='return',value='TypeError'))
    def answer(prompt):
        package=json.loads(prompt.split('\nPACKAGE\n')[1]);values={}
        for side,line,kind,value in [('base',3,'return_value','0'),('head',4 if protected else 2,'raises','TypeError')]:
            span=next(s for s in package['source_spans'] if s['side']==side and s['start_line']==s['end_line']==line)
            values[side]=dict(kind=kind,property='return',value=value,span_id=span['span_id'])
        return dict(conclusion='violation_supported',reason='alleged None failure',missing_evidence=[],**values)
    result,_=run_scripted(bundle,tools,proposal,answer)
    ledger=result.proof_runs[0]['investigation']
    assert bool(result.candidates)==(not protected)
    if protected:
        assert ledger['disposition']=='unresolved'
        assert 'alternate_operations_unresolved' in ledger['reason']
        assert any(e['direction']=='opposing' and e['side']=='head' for e in ledger['evidence'])
    else:
        assert ledger['disposition']=='supported'


@pytest.mark.parametrize('protected',[True,False])
def test_default_private_helper_claim_preserves_public_precondition(tmp_path,protected):
    guard='    if items is None:\n        return 0\n' if protected else ''
    before='def _helper(items):\n    if items is None:\n        return 0\n    return len(items)\n\ndef public(items):\n'+guard+'    return _helper(items)\n'
    after='def _helper(items):\n    return len(items)\n\ndef public(items):\n'+guard+'    return _helper(items)\n'
    _,tools=ledger_with_invocation(tmp_path,before,after)
    bundle=tools.bundle
    proposal=assessment(regression=True)
    proposal['hypothesis']=dict(symbol='_helper',trigger='public(None)',expected=dict(kind='return_value',property='return',value='0'),suspected=dict(kind='raises',property='return',value='TypeError'))
    def answer(prompt):
        package=json.loads(prompt.split('\nPACKAGE\n')[1]);values={}
        for side,line,kind,value in [('base',3,'return_value','0'),('head',2,'raises','TypeError')]:
            span=next(s for s in package['source_spans'] if s['side']==side and s['start_line']==s['end_line']==line)
            values[side]=dict(kind=kind,property='return',value=value,span_id=span['span_id'])
        return dict(conclusion='violation_supported',reason='public invocation reaches private helper',missing_evidence=[],**values)
    result,_=run_scripted(bundle,tools,proposal,answer)
    ledger=result.proof_runs[0]['investigation']
    assert ledger['claimed_caller_reachable']==(not protected)
    assert bool(result.candidates)==(not protected)
    assert ledger['disposition']==('refuted' if protected else 'supported')
    assert ledger['false_rejection']=='not_adjudicated'


def test_proof_packet_pressure_is_attributed_after_discovery(tmp_path,monkeypatch):
    import core.review.context_budget as budget
    bundle,tools=pinned_tools(tmp_path)
    _,prompts=run_scripted(bundle,tools)
    discovery_chars=len(prompts[0])
    assert len(prompts[1])>discovery_chars
    # Force a mandatory proof-packet overflow while preserving discovery.
    monkeypatch.setattr(budget,'context_character_limit',lambda:discovery_chars+10)
    result,emitted=run_scripted(bundle,tools)
    assert result.hypotheses and result.proof_runs[0]['investigation']
    assert not result.candidates
    assert len(emitted)==1
    assert 'budget' in result.proof_runs[0]['reason'].lower() or 'context' in result.proof_runs[0]['reason'].lower()
    assert result.proof_runs[0]['investigation']['disposition'] in {'unresolved','deferred'}


@pytest.mark.parametrize('dynamic',[False,True])
def test_alternate_private_callsite_cannot_be_refuted_by_unreachable_last_site(tmp_path,dynamic):
    first='(_helper if items is None else str)(items)' if dynamic else '_helper(items) + 0'
    before='def _helper(items):\n    if items is None:\n        return 0\n    return len(items)\n\ndef public(items):\n    if items is None:\n        return '+first+'\n    return _helper(items)\n'
    after=before.replace('    if items is None:\n        return 0\n','',1)
    _,tools=ledger_with_invocation(tmp_path,before,after)
    bundle=tools.bundle
    proposal=assessment(regression=True)
    proposal['hypothesis']=dict(symbol='_helper',trigger='public(None)',expected=dict(kind='return_value',property='return',value='0'),suspected=dict(kind='raises',property='return',value='TypeError'))
    def answer(prompt):
        package=json.loads(prompt.split('\nPACKAGE\n')[1]);values={}
        for side,line,kind,value in [('base',3,'return_value','0'),('head',2,'raises','TypeError')]:
            span=next(s for s in package['source_spans'] if s['side']==side and s['start_line']==s['end_line']==line)
            values[side]=dict(kind=kind,property='return',value=value,span_id=span['span_id'])
        return dict(conclusion='violation_supported',reason='alternate helper path',missing_evidence=[],**values)
    result,_=run_scripted(bundle,tools,proposal,answer)
    ledger=result.proof_runs[0]['investigation']
    assert ledger['disposition']!='refuted'
    if dynamic:
        assert ledger['disposition']=='unresolved' and not result.candidates
    else:
        assert ledger['claimed_caller_reachable'] is True and result.candidates


def test_unreachable_citation_does_not_refute_alternate_failing_operation(tmp_path):
    before='def score(x):\n    if x is None:\n        return 0\n    return len(x)\n'
    after='def score(x):\n    if x is None:\n        return len(x)\n    return len(x) + 0\n'
    _,tools=ledger_with_invocation(tmp_path,before,after,trigger='x is None',expected='0')
    proposal=assessment(regression=True)
    proposal['hypothesis']=dict(symbol='score',trigger='x is None',expected=dict(kind='return_value',property='return',value='0'),suspected=dict(kind='raises',property='return',value='TypeError'))
    def answer(prompt):
        package=json.loads(prompt.split('\nPACKAGE\n')[1]);values={}
        for side,line,kind,value in [('base',3,'return_value','0'),('head',4,'raises','TypeError')]:
            span=next(s for s in package['source_spans'] if s['side']==side and s['start_line']==s['end_line']==line)
            values[side]=dict(kind=kind,property='return',value=value,span_id=span['span_id'])
        return dict(conclusion='violation_supported',reason='model selected wrong operation',missing_evidence=[],**values)
    result,_=run_scripted(tools.bundle,tools,proposal,answer)
    ledger=result.proof_runs[0]['investigation']
    assert ledger['disposition']=='unresolved' and not ledger['bounded_refutation']
    assert not result.candidates and len(result.hypotheses)==1
    assert 'alternate_operations_unresolved' in ledger['reason']


def test_unqualified_caller_with_multiple_paths_stays_unresolved(tmp_path):
    bundle,tools=pinned_tools(tmp_path)
    (tmp_path/'app.py').write_text('def request(items):\n    return len(items)\n')
    for name in ('first.py','second.py'):
        (tmp_path/name).write_text('from app import request\ndef public(items):\n    if items is None:\n        return 0\n    return request(items)\n')
    git(tmp_path,'add','first.py','second.py')
    git(tmp_path,'commit','-am','ambiguous public names')
    tools.snapshot=tools.provider.resolve(git(tmp_path,'rev-parse','HEAD'))
    obs,_=collect_observations(tools.provider,tools.snapshot,('app.py','first.py','second.py'))
    tools.evidence_view=EvidenceView(tools.provider,tools.snapshot,observations=obs)
    lead=RegressionLead(symbol='request',trigger='public(None)',expected=dict(kind='return_value',property='return',value='0'),suspected=dict(kind='raises',property='return',value='TypeError'))
    hyp=ReviewHypothesis(id='H-001',bundle_id=bundle.id,file='app.py',symbol='request',observation='scope',hypothesis='alleged public failure',root_cause_id='root')
    row=investigation.prepare(hyp,lead,ChangeAssessment.model_validate(assessment(regression=True)),tools,bundle,[],SimpleNamespace(observations=tuple(obs),packet=lambda:{'original_requirements':[]}))
    assert 'claimed_caller_reachable' not in row
    assert investigation.blocked(row)
