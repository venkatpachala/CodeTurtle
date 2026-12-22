"""Inert Git fixtures: investigation admission is not verification authority."""
import json
import pytest
from tests.test_semantic_review import pinned_tools,assessment,proof_for
from tests.test_input_snapshot import git
from core.agent.bundle_agent import BundleAgent
from core.review.evidence_transport import EvidenceView
from core.input.tools import SnapshotBundleTools
from core.verification.diff_index import build_diff_index


def dependent_case(tmp_path):
    b,t=pinned_tools(tmp_path)
    padding='\n'+'# unrelated context\n'*160
    (tmp_path/'app.py').write_text('def request():\n    method = "GET"\n    return transform(method)\n'+padding)
    git(tmp_path,'commit','-am','independent dependency baseline');base=git(tmp_path,'rev-parse','HEAD')
    (tmp_path/'app.py').write_text('def request():\n    method = "POST"\n    return transform(method)\n'+padding)
    git(tmp_path,'commit','-am','independent local operation change')
    snapshot=t.provider.resolve(base)
    tools=SnapshotBundleTools(b,index=build_diff_index(t.provider.diff(snapshot)),provider=t.provider,snapshot=snapshot)
    tools.evidence_view=EvidenceView(tools.provider,tools.snapshot)
    return b,tools


def test_complete_local_operation_admits_investigation_but_not_promotion(tmp_path):
    b,t=dependent_case(tmp_path);requests=[]
    def respond(prompt):
        requests.append(prompt)
        return json.dumps(proof_for(prompt) if 'source_spans' in prompt else {'assessments':[assessment(regression=True)]})
    result=BundleAgent(llm=respond,discovery_protocol='semantic').run_result(b,t)
    assert len(requests)==2, 'authentic complete operation must reach one bounded proof investigation'
    row=result.proof_runs[0];assert row['status']=='completed'
    contract=row['evidence_admission'];assert contract['admitted'] and not contract['strict_verification_complete']
    assert contract['source_authenticity']=='authenticated'
    assert all(o['coverage']=='complete_function' for o in contract['operations'])
    assert any(o['dependencies'] for o in contract['operations'])
    assert all(o.status=='truncated' for o in t.evidence_view.observations.values() if o.scope=='python_function')
    packet=json.loads(requests[1].split('\nPACKAGE\n',1)[1])
    assert packet['investigation']['evidence_admission']==contract
    assert packet['evidence_context']['gaps']
    assert not result.candidates and row['investigation']['disposition']=='unresolved'
    assert any(o['role'].startswith('evidence:') for o in row['investigation']['obligations'])


def test_missing_authority_preproof_is_context_not_invalid_model_response(tmp_path):
    b,t=pinned_tools(tmp_path);t.evidence_view=EvidenceView(t.provider,t.snapshot)
    b.requirements=[dict(id='missing',paths=['app.py'],acceptance_criterion='Untrusted model contract')]
    row=assessment(regression=True)
    row.update(contract_basis='explicit_requirement',contract_reference='missing')
    seen=[]
    def respond(prompt):seen.append(prompt);return json.dumps({'assessments':[row]})
    result=BundleAgent(llm=respond,discovery_protocol='semantic').run_result(b,t)
    p=result.proof_runs[0]
    assert len(seen)==1 and p['attempts']==[]
    assert p['status']=='context_unavailable'
    assert p['assessment']['protocol_status']=='not_checked'
    assert p['assessment']['evidence_status']=='incomplete'
    assert p['assessment']['reason_category']=='context'
    assert not result.candidates

from core.review.evidence_transport import resolve_evidence_context,admit_investigation
from core.domain.observations import observation_id


def captured_case(tmp_path):
    b,t=dependent_case(tmp_path)
    for side in ('base','head'):t.read_source('app.py',symbol='request',side=side,anchor=2)
    view=t.evidence_view
    context=view.context(('app.py',),bundle_id=b.id,origin_id='H-001',observations=tuple(view.observations.values()))
    return b,t,context


def admit(t,context,*,paths=('app.py',),**kwargs):
    resolved=resolve_evidence_context(context,t.evidence_view,paths=paths,candidate_path='app.py')
    return resolved,admit_investigation(context,resolved,t.evidence_view,paths=paths,path='app.py',symbol='request',**kwargs)


def test_dependency_and_authority_dimensions_remain_distinct(tmp_path):
    _,t,c=captured_case(tmp_path);resolved,a=admit(t,c)
    assert a.admitted and not resolved.complete
    assert a.packet()['behavioral_authority']=='not_provided'
    assert a.packet()['semantic_entailment']=='not_established'
    assert all(o['dependency_completeness']=='unresolved' for o in a.packet()['operations'])
    assert any('transform' in o['dependencies'] for o in a.packet()['operations'])
    assert any(g.required for g in resolved.gaps)
    assert not resolve_evidence_context(c,t.evidence_view,paths=('app.py',)).complete


@pytest.mark.parametrize('field,value',[('revision_sha','f'*40),('revision_side','base'),('snapshot_id','f'*64),
    ('file_sha256','0'*64),('path','other.py'),('start_line',2),('scope_symbol','other')])
def test_investigation_rejects_wrong_source_identity(tmp_path,field,value):
    _,t,c=captured_case(tmp_path)
    obs=next(o for o in t.evidence_view.observations.values() if o.revision_side=='head')
    t.evidence_view.observations[obs.id]=obs.model_copy(update={field:value})
    assert not admit(t,c)[1].admitted


def test_forged_nested_reference_snapshot_rejected(tmp_path):
    _,t,c=captured_case(tmp_path)
    changed=c.model_copy(update={'sources':(c.sources[0].model_copy(update={'snapshot_id':'0'*64}),*c.sources[1:])})
    assert not admit(t,changed)[1].admitted


def test_cropped_function_cannot_claim_complete_operation(tmp_path):
    _,t,c=captured_case(tmp_path);view=t.evidence_view
    for obs in list(view.observations.values()):
        text='\n'.join(obs.text.splitlines()[:2])
        import hashlib
        cropped=obs.model_copy(update={'text':text,'end_line':obs.start_line+1,
            'excerpt_sha256':hashlib.sha256(text.encode()).hexdigest(),
            'id':observation_id(obs.snapshot_id,obs.revision_side,obs.path,text,obs.status,start_line=obs.start_line,scope=obs.scope,symbol=obs.scope_symbol)})
        view.observations.pop(obs.id);view.register((cropped,))
    c=view.context(('app.py',),bundle_id='B-001',origin_id='H-001',observations=tuple(view.observations.values()))
    assert not admit(t,c)[1].admitted


def test_incomplete_caller_context_is_an_obligation_not_a_proof(tmp_path):
    _,t,c=captured_case(tmp_path)
    c=c.model_copy(update={'required_paths':('app.py','caller.py')})
    resolved,a=admit(t,c,paths=('app.py','caller.py'))
    assert a.admitted and not resolved.complete
    assert any(g['reference']=='head:caller.py' for g in a.packet()['unresolved_proof_obligations'])


def test_claimed_dependency_metadata_is_not_trusted(tmp_path):
    _,t,c=captured_case(tmp_path)
    for obs in list(t.evidence_view.observations.values()):
        t.evidence_view.observations[obs.id]=obs.model_copy(update={'unresolved_dependencies':()})
    _,a=admit(t,c)
    assert a.admitted and all('transform' in o['dependencies'] for o in a.packet()['operations'])


def test_exact_serialized_admission_budget(tmp_path):
    _,t,c=captured_case(tmp_path);_,a=admit(t,c);size=len(a.packet_json)
    assert admit(t,c,max_chars=size)[1].admitted
    overflow=admit(t,c,max_chars=size-1)[1]
    assert not overflow.admitted and 'omitted_packet_sha256' in overflow.packet()


def test_original_context_overflow_cannot_be_admitted(tmp_path):
    _,t,c=captured_case(tmp_path)
    r=resolve_evidence_context(c,t.evidence_view,paths=('app.py',),max_chars=1)
    assert not admit_investigation(c,r,t.evidence_view,paths=('app.py',),path='app.py',symbol='request').admitted


def test_actual_bad_proof_response_remains_protocol_failure(tmp_path):
    b,t=dependent_case(tmp_path);seen=[]
    def respond(prompt):
        seen.append(prompt)
        return '{}' if 'source_spans' in prompt else json.dumps({'assessments':[assessment(regression=True)]})
    r=BundleAgent(llm=respond,discovery_protocol='semantic').run_result(b,t);p=r.proof_runs[0]
    assert len(seen)==3 and len(p['attempts'])==2
    assert p['status']=='invalid_response' and p['assessment']['protocol_status']=='schema_invalid'
    assert not r.candidates and p['investigation']['disposition']=='unresolved'


def test_new_admission_is_not_cold_checkpoint_verification_authority(tmp_path):
    _,t,c=captured_case(tmp_path);assert admit(t,c)[1].admitted
    view=EvidenceView(t.provider,t.snapshot)
    record={'hypotheses':[{'id':'H-001','file':'app.py','evidence_context':c.model_dump(mode='json')}],
        'source_observations':[o.model_dump(mode='json') for o in t.evidence_view.observations.values()]}
    with pytest.raises(ValueError,match='evidence unavailable'):view.restore_record(record,bundle_id='B-001',paths=('app.py',))


def test_final_verifier_keeps_strict_source_requirement(tmp_path):
    from core.verification.source_verifier import SourceFindingVerifier
    from core.review.budget import ReviewBudget
    from core.runtime.models import Candidate
    _,t,c=captured_case(tmp_path);assert admit(t,c)[1].admitted
    proposed=Candidate(bundle_id='B-001',file='app.py',symbol='request',start_line=2,candidate_id='C-001',
        title='Unverified operation claim',claim='Request method changed incorrectly',invariant='GET for reads',
        violating_condition='read request',expected='GET',actual='POST',existing_code='method = "POST"',
        hypothesis_id='H-001',evidence_context=c)
    called=[]
    verifier=SourceFindingVerifier(t.provider,t.snapshot,lambda p:called.append(p) or '{}',ReviewBudget(),evidence_view=t.evidence_view)
    assert verifier.verify(proposed,None,[])=='UNCERTAIN'
    assert not called and verifier.records[0].verdict=='unresolved'
    assert any(g.required for g in verifier.records[0].evidence_gaps)


def test_default_runtime_retains_unresolved_hypothesis_without_publication(tmp_path):
    from types import SimpleNamespace
    from core.runtime.review_runtime import ReviewRuntime
    _,t=dependent_case(tmp_path);diff=t.provider.diff(t.snapshot);seen=[]
    context=SimpleNamespace(repo='',number=0,repo_dir='',review_snapshot=t.snapshot,input_provider=t.provider,
        pr_base_sha=t.snapshot.base_sha,pr_head_sha=t.snapshot.head_sha,files_changed=['app.py'],full_diff=diff,
        review_intent=None,analysis_mode='model',requirement_strategy='investigate',max_requirements=8)
    def respond(prompt):
        seen.append(prompt);package=json.loads(prompt.split('\nPACKAGE\n',1)[1])
        return json.dumps(proof_for(prompt) if 'source_spans' in package else
            {'assessments':[assessment(u['unit_id'],regression=True) for u in package['units']]})
    result=ReviewRuntime(agent=BundleAgent(llm=respond,discovery_protocol='semantic'),rule_engine=lambda *a,**k:[]).run(context)
    assert len(seen)==2 and not result.findings
    assert 'proof_runs' in result.agent_runs[0],result.agent_runs[0]
    row=result.agent_runs[0]['proof_runs'][0]
    assert len(row['attempts'])==1 and row['evidence_admission']['admitted']
    assert row['investigation']['final_disposition']=='unresolved'
    assert result.policy_outcome.review_disposition=='NEEDS_REVIEW'
    assert not result.approval_eligible and result.unresolved


def test_existing_budget_exhaustion_remains_deferred(tmp_path):
    from core.review.budget import ReviewBudget
    b,t=dependent_case(tmp_path);called=[]
    def respond(prompt):called.append(prompt);return json.dumps({'assessments':[assessment(regression=True)]})
    agent=BundleAgent(llm=respond,discovery_protocol='semantic');agent.budget=ReviewBudget(max_model_calls=1)
    result=agent.run_result(b,t)
    assert len(called)==1 and not result.candidates
    p=result.proof_runs[0]
    assert p['status']=='budget_exhausted' and p['assessment']['disposition']=='deferred'


def test_authenticated_requirement_text_is_not_qualified_behavior(tmp_path):
    from tests.test_evidence_transport import intent_for
    b,t,_=captured_case(tmp_path);t.evidence_view.intent=intent_for(tmp_path)
    c=t.evidence_view.context(('app.py',),bundle_id=b.id,origin_id='H-001',observations=tuple(t.evidence_view.observations.values()))
    resolved,a=admit(t,c)
    assert a.admitted and a.packet()['behavioral_authority']=='authenticated_requirement_text'
    assert a.packet()['semantic_entailment']=='not_established' and not resolved.complete
