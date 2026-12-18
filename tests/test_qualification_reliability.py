"""Qualification admission and authenticated witness regressions; no target execution or inference."""
import difflib
import json
from dataclasses import replace
from types import SimpleNamespace

import pytest
from core.runtime.models import Candidate, Bundle
from core.runtime.qualify import qualify_finding, NOT_A_DEFECT
from core.runtime.verify_loop import verify_candidates, _hunk_text
from core.verification.diff_index import build_diff_index
from tests.test_input_snapshot import repository, git
from tests.test_source_finding_verifier import verification_case, candidate, response_for, PROTECTED, BROKEN

NAMES=[('select_first','records','pkg/reader.py'),('take_entry','entries','nested/api/entry.py')]
KINDS=('removed','wrong_parameter','sibling','nested','conditional','comment','dynamic','error_print','xor_raise','invariant_tone')


def sample(kind,name,arg,path):
    operation=f'return {arg}[0]'
    before=f'def {name}({arg}, options=None, strict=False):\n    if not {arg}:\n        return []\n    {operation}\n'
    after=f'def {name}({arg}, options=None, strict=False):\n    {operation}\n'
    if kind=='wrong_parameter':after=f'def {name}({arg}, options=None, strict=False):\n    if not options:\n        return []\n    {operation}\n'
    if kind=='sibling':after+=f'\ndef other(options):\n    if not options:\n        return []\n    return options\n'
    if kind=='nested':after=f'def {name}({arg}, options=None, strict=False):\n    def unused():\n        if not {arg}:\n            return []\n    {operation}\n'
    if kind=='conditional':after=f'def {name}({arg}, options=None, strict=False):\n    if strict:\n        if not {arg}:\n            return []\n    {operation}\n'
    if kind=='comment':after=f'def {name}({arg}, options=None, strict=False):\n    # if not {arg}: legacy protection was removed\n    {operation}\n'
    if kind=='dynamic':after=f'def {name}({arg}, options=None, strict=False):\n    if unknown_policy():\n        if not {arg}:\n            return []\n    {operation}\n'
    title=f'Guard removed for empty {arg}'
    claim=f'{name} crashes with IndexError for an empty {arg}'
    invariant='An empty sequence returns the documented empty result'
    trigger=f'{arg}=[], options=["present"], strict=False'
    expected,actual='[]','IndexError'
    if kind in {'error_print','invariant_tone'}:
        after=f'def {name}({arg}, options=None, strict=False):\n    print("Error: empty argument")\n    {operation}\n'
        if kind=='error_print':title='Missing error handling';claim=f'{name} should handle missing sequence values before indexing'
        else:title='Empty input must return a default';claim='An empty argument produces IndexError'
    if kind=='xor_raise':
        operation='return left + right'
        before=f'def {name}(left, right, strict=False):\n    if (left is None) == (right is None):\n        raise ValueError("selection")\n    return left + right\n'
        after=f'def {name}(left, right, strict=False):\n    if strict:\n        raise ValueError("mode")\n    return left + right\n'
        title='Both selectors are accepted';claim='Exactly one selector is required but both are accepted'
        invariant='Exactly one input selector must be provided';trigger='left=1, right=2, strict=False';expected,actual='ValueError','3'
    diff=f'diff --git a/{path} b/{path}\n'+''.join(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile='a/'+path,tofile='b/'+path))
    c=Candidate(bundle_id='bundle',file=path,symbol=name,start_line=after.splitlines().index('    '+operation)+1,
        title=title,claim=claim,existing_code=operation,invariant=invariant,violating_condition=trigger,
        expected=expected,actual=actual,execution_path=[name],evidence_paths=[path],confidence=.9)
    return c,build_diff_index(diff)




@pytest.mark.parametrize('name,arg,path',NAMES)
@pytest.mark.parametrize('kind',KINDS)
def test_structured_investigation_is_reached_without_automatic_promotion(kind,name,arg,path):
    c,index=sample(kind,name,arg,path);calls=[]
    kept,dropped=verify_candidates([c],index=index,bundles=[Bundle(id='bundle',paths=[path])],source_verifier=lambda *args:calls.append(args) or 'UNCERTAIN')
    assert len(calls)==1, 'lexical qualification blocked independent verification'
    assert not kept and c.verify_status=='uncertain'
    assert dropped[0]['drop_reason']=='unproven'


def runtime_case(verification_case, *, pinned=None):
    from core.agent.bundle_agent import AgentRunResult
    from core.runtime.review_runtime import ReviewRuntime
    provider,snapshot=pinned or verification_case(before='def size(items):\n    if not items:\n        return 0\n    return len(items)\n',after=BROKEN)
    c=candidate();c.title='Guard removed for missing items';c.hypothesis_id='lead-1'
    class Discovery:
        def run_result(self,bundle,tools):
            from core.agent.hypothesis import ReviewHypothesis
            return AgentRunResult(status='VALID_CANDIDATES',candidates=[replace(c,bundle_id=bundle.id)],hypotheses=[ReviewHypothesis(id='lead-1',bundle_id=bundle.id,file='app.py',observation='Removed guard',hypothesis=c.claim)])
    calls=[]
    def final(prompt):calls.append(prompt);return json.dumps(response_for(prompt,'unresolved'))
    result=ReviewRuntime(agent=Discovery(),rule_engine=lambda *a,**k:[],finding_source_rules=False,finding_verification_llm=final).run(SimpleNamespace(
        review_snapshot=snapshot,input_provider=provider,pr_base_sha=snapshot.base_sha,pr_head_sha=snapshot.head_sha,
        files_changed=['app.py'],full_diff=provider.diff(snapshot)))
    return result,calls




def test_runtime_preserves_unresolved_verification(verification_case):
    result,calls=runtime_case(verification_case)
    assert len(calls)==1 and len(result.finding_verifications)==1, 'candidate lost before authenticated verification'
    assert result.finding_verifications[0].verdict=='unresolved' and not result.product_findings
    assert any(u.get('hypothesis_id')=='lead-1' for u in result.unresolved)


def reflection_case(repository,changed,*,return_inputs=False):
    from core.input.snapshot import GitSnapshotProvider
    from core.intent.observations import collect_observations
    from core.review.evidence_transport import EvidenceView
    from core.reflector import reflect_candidate
    root,_=repository
    (root/'app.py').write_text('def api(value):\n    return value\n')
    (root/'client.py').write_text('from app import api\ndef entry():\n    return api(1)\n')
    git(root,'add','app.py','client.py');git(root,'commit','-m','base');base=git(root,'rev-parse','HEAD')
    (root/'app.py').write_text('def api(value, mode):\n    return value\n')
    if changed:(root/'client.py').write_text('from app import api\ndef entry():\n    return api(2)\n')
    git(root,'add','app.py','client.py');git(root,'commit','-m','head')
    provider=GitSnapshotProvider(root);snapshot=provider.resolve(base);obs,_=collect_observations(provider,snapshot,('app.py','client.py'))
    view=EvidenceView(provider,snapshot,observations=obs)
    c=Candidate(bundle_id='bundle',file='app.py',symbol='api',title='api caller fails after signature change',claim='api invocation in client is missing its mode argument',existing_code='def api(value, mode):',invariant='Existing caller remains callable',violating_condition='entry calls api with one argument',expected='return value',actual='TypeError',execution_path=['entry','api'],evidence_paths=['app.py','client.py'],confidence=.9,
        evidence_context=view.context(('app.py','client.py'),bundle_id='bundle',origin_id='lead',observations=obs))
    if return_inputs:return c,provider,snapshot
    return reflect_candidate(c,files_changed=['app.py','client.py'] if changed else ['app.py'],index=build_diff_index(provider.diff(snapshot)),line=1,bundle_paths=['app.py'],allow_summary_only=True)


def test_control_changed_caller_evidence_is_admitted(repository):assert reflection_case(repository,True)[0]
def test_runtime_authenticates_unchanged_caller_before_reflection(repository):
    from core.agent.bundle_agent import AgentRunResult
    from core.intent.service import load_intent
    from core.runtime.review_runtime import ReviewRuntime
    c,provider,snapshot=reflection_case(repository,False,return_inputs=True)
    c.evidence_context=None
    selected=provider.root/'selected-requirements.json'
    selected.write_text(json.dumps({'requirements':[{'id':'callability','description':'Caller compatibility',
        'acceptance_criterion':c.invariant,'paths':['app.py'],'context_paths':['client.py']}]}))
    class Discovery:
        def run_result(self,bundle,tools):return AgentRunResult(status='VALID_CANDIDATES',candidates=[replace(c,bundle_id=bundle.id)])
    calls=[]
    def final(prompt):
        calls.append(prompt);package=json.loads(prompt.split('\nPACKAGE\n',1)[1])
        return json.dumps(dict(verdict='unresolved',checked_trigger=package['required_checked_trigger'],rationale='Call binding requires investigation',path_analysis='Caller source is context, not dispatch proof',supporting_citations=[],counter_citations=[],missing_evidence=['dynamic binding'],refutation_basis='none'))
    result=ReviewRuntime(agent=Discovery(),rule_engine=lambda *a,**k:[],finding_source_rules=False,finding_verification_llm=final).run(SimpleNamespace(
        review_snapshot=snapshot,input_provider=provider,review_intent=load_intent(selected),requirement_strategy='off',
        pr_base_sha=snapshot.base_sha,pr_head_sha=snapshot.head_sha,files_changed=['app.py'],full_diff=provider.diff(snapshot)))
    assert len(calls)==1 and len(result.finding_verifications)==1, 'authenticated context witness was rejected as a finding anchor'
    assert not result.product_findings



def legacy_case(kind):
    path='lib/catalog.py';operation='return records[0]'
    if kind=='snippet':operation='raise ValueError("records rejected")'
    c=Candidate(bundle_id='bundle',file=path,symbol='fetch',title='Records return the wrong result',
        claim='Invalid records raise the wrong exception' if kind=='snippet' else 'Empty records crash at indexing',
        existing_code=operation,invariant='Invalid records require TypeError',violating_condition='records=[]',
        expected='TypeError',actual='ValueError' if kind=='snippet' else 'IndexError',execution_path=['fetch'],confidence=.9)
    diff=f'diff --git a/{path} b/{path}\n--- a/{path}\n+++ b/{path}\n@@ -1 +1,2 @@\n+def fetch(records):\n+    {operation}\n'
    units=[{'path':'tests/test_records.py','excerpt':'def test_records():\n    assert unrelated\n'}] if kind=='test_text' else []
    client=SimpleNamespace(get_node=lambda _:SimpleNamespace(raw_text='raise validate records'),get_neighbors=lambda _:SimpleNamespace(raw_text='')) if kind=='graph' else None
    calls=[]
    kept,dropped=verify_candidates([c],index=build_diff_index(diff),bundles=[Bundle(id='bundle',paths=[path],units=units)],client=client,
        llm=lambda prompt:calls.append(prompt) or ('DISPROVED' if kind=='word' else 'UNCERTAIN'))
    return c,calls,kept,dropped




@pytest.mark.parametrize('kind',['snippet','graph','test_text','word'])
def test_legacy_missing_proof_is_unresolved_not_refuted(kind):
    c,calls,kept,dropped=legacy_case(kind)
    assert c.verify_status=='uncertain','an unauthenticated hint or verdict word cannot refute a defect'
    assert not kept and dropped[0]['assessment']['disposition']=='unresolved'


@pytest.mark.parametrize('method',['source_rule','model'])
def test_genuine_protection_requires_and_receives_authenticated_refutation(verification_case,method):
    from core.review.budget import ReviewBudget
    from core.verification.source_verifier import SourceFindingVerifier
    provider,snapshot=verification_case(before=BROKEN,after=PROTECTED)
    c=candidate();c.title='Guard removed for missing items'
    calls=[]
    def model(prompt):calls.append(prompt);return json.dumps(response_for(prompt,'refuted',basis='head_guard'))
    verifier=SourceFindingVerifier(provider,snapshot,model,ReviewBudget(),source_rules=method=='source_rule')
    kept,dropped=verify_candidates([c],index=build_diff_index(provider.diff(snapshot)),bundles=[Bundle(id=c.bundle_id,paths=[c.file])],
        source_verifier=verifier.verify,refutation_validator=verifier.validated_refutation,verification_records=verifier.records)
    assert not kept and dropped[0]['verify_status']=='disproved'
    assert dropped[0]['assessment']['disposition']=='refuted'
    assert dropped[0]['assessment']['semantic_check']==('bounded_refuted' if method=='source_rule' else 'not_established')
    assert len(calls)==(0 if method=='source_rule' else 1)
    assert verifier.validated_refutation(c) is not None


@pytest.mark.parametrize('tamper', ['missing','duplicate','candidate_id','fingerprint','snapshot','deferred','invalid','supported','required_gap',
    'missing_context','foreign_context','missing_observation','stale_observation','missing_view_record','hypothesis','bundle','changed_claim'])
def test_refutation_adapter_rejects_missing_or_mismatched_provenance(verification_case,tamper):
    from core.review.budget import ReviewBudget
    from core.verification.source_verifier import SourceFindingVerifier
    from core.domain.finding_verification import EvidenceGap
    provider,snapshot=verification_case(before=BROKEN,after=PROTECTED)
    c=candidate();c.hypothesis_id='original-lead'
    verifier=SourceFindingVerifier(provider,snapshot,lambda _:pytest.fail('no inference'),ReviewBudget(),source_rules=True)
    assert verifier.verify(c,None,[])=='DISPROVED'
    record=verifier.records[0]
    assert verifier.validated_refutation(c) is not None
    updates={}
    if tamper=='missing':verifier.records.clear()
    elif tamper=='duplicate':verifier.records.append(record.model_copy(update={'id':'duplicate'}))
    elif tamper=='candidate_id':updates['candidate_id']='other'
    elif tamper=='fingerprint':updates['candidate_fingerprint']='0'*64
    elif tamper=='snapshot':updates['snapshot_id']='0'*64
    elif tamper=='deferred':updates['status']='budget_exhausted'
    elif tamper=='invalid':updates['status']='invalid_response'
    elif tamper=='supported':updates['verdict']='supported'
    elif tamper=='required_gap':updates['evidence_gaps']=(EvidenceGap(status='incomplete',cause='required evidence omitted'),)
    elif tamper=='missing_context':updates['evidence_context']=None
    elif tamper=='foreign_context':updates['evidence_context']=record.evidence_context.model_copy(update={'snapshot_id':'0'*64})
    elif tamper=='missing_observation':verifier.observations.pop(record.observation_refs[0])
    elif tamper=='stale_observation':
        ref=record.observation_refs[0];verifier.observations[ref]=verifier.observations[ref].model_copy(update={'file_sha256':'0'*64})
    elif tamper=='missing_view_record':verifier.evidence_view.observations.clear()
    elif tamper=='hypothesis':c.hypothesis_id='different-lead'
    elif tamper=='bundle':c.bundle_id='different-bundle'
    else:c.actual='different outcome'
    if updates:verifier.records[0]=record.model_copy(update=updates)
    before=c.to_dict()
    assert verifier.validated_refutation(c) is None
    assert c.to_dict()==before and verifier.budget.calls==0


def test_bare_structured_disproved_without_producer_validation_stays_unresolved():
    c,index=sample('removed',*NAMES[0])
    kept,dropped=verify_candidates([c],index=index,source_verifier=lambda *a:'DISPROVED')
    assert not kept and c.verify_status=='uncertain'
    assert dropped[0]['assessment']['reported_conclusion']=='DISPROVED'
    assert dropped[0]['assessment']['disposition']=='unresolved'


def test_witness_allowlist_never_authorizes_an_unchanged_same_basename_anchor():
    from core.reflector import reflect_candidate
    c,index=sample('removed',*NAMES[0]);c.file='reader.py';c.evidence_paths=[NAMES[0][2]]
    keep,reason=reflect_candidate(c,files_changed=[NAMES[0][2]],index=index,line=2,bundle_paths=[NAMES[0][2]],
        authenticated_evidence_paths=[c.file])
    assert not keep and reason=='file_not_in_pr'


@pytest.mark.parametrize('tamper',['foreign','stale','missing','unselected','same_basename','unavailable'])
def test_runtime_rejects_untrusted_unchanged_witnesses(repository,tamper):
    from core.agent.bundle_agent import AgentRunResult
    from core.intent.service import load_intent
    from core.intent.observations import collect_observations
    from core.runtime.review_runtime import ReviewRuntime
    c,provider,snapshot=reflection_case(repository,False,return_inputs=True)
    selected=provider.root/'selected-witness.json'
    selected.write_text(json.dumps({'requirements':[{'id':'callability','description':'Caller compatibility',
        'acceptance_criterion':c.invariant,'paths':['app.py'],'context_paths':['client.py']}]}))
    class Discovery:
        def run_result(self,bundle,tools):
            item=replace(c,bundle_id=bundle.id)
            view=tools.evidence_view
            observations,_=collect_observations(provider,snapshot,('app.py','client.py'))
            view.register(observations);tools.source_observations.update({o.id:o for o in observations})
            item.evidence_context=view.context(('app.py','client.py'),requirement_paths=('app.py',),bundle_id=bundle.id,origin_id='fixture',observations=observations)
            caller=[o for o in observations if o.path=='client.py']
            if tamper=='foreign':item.evidence_context=item.evidence_context.model_copy(update={'snapshot_id':'0'*64})
            elif tamper=='stale':
                for o in caller:view.observations[o.id]=o.model_copy(update={'file_sha256':'0'*64})
            elif tamper=='missing':
                for o in caller:view.observations.pop(o.id)
            elif tamper=='unselected':item.evidence_paths=['app.py','private.py']
            elif tamper=='same_basename':item.evidence_paths=['app.py','nested/app.py']
            elif tamper=='unavailable':
                item.evidence_paths=['app.py','missing.py']
            return AgentRunResult(status='VALID_CANDIDATES',candidates=[item])
    # Unavailable is explicitly selected but absent; no arbitrary source access is granted.
    if tamper=='unavailable':
        raw=json.loads(selected.read_text());raw['requirements'][0]['context_paths']=['client.py','missing.py'];selected.write_text(json.dumps(raw))
    runtime=ReviewRuntime(agent=Discovery(),rule_engine=lambda *a,**k:[],finding_source_rules=False,
        finding_verification_llm=lambda _:pytest.fail('witness failure must not reach inference'))
    result=runtime.run(SimpleNamespace(review_snapshot=snapshot,input_provider=provider,review_intent=load_intent(selected),
        requirement_strategy='off',pr_base_sha=snapshot.base_sha,pr_head_sha=snapshot.head_sha,
        files_changed=['app.py'],full_diff=provider.diff(snapshot)))
    assert not result.product_findings and not result.finding_verifications
    if tamper in {'unselected','same_basename'}:
        assert result.dropped[0]['drop_reason']=='evidence_not_in_pr'
        assert any(u['reason']=='evidence_not_in_pr' for u in result.unresolved)
    else:
        assert result.dropped[0]['drop_reason']=='evidence_context_unavailable'
        assert result.health.status=='partial'
        assert any(u['reason']=='evidence_context_unavailable' for u in result.unresolved)
    assert result.dropped[0]['verify_status']=='uncertain'
    assert result.health.status=='partial'


def test_reflector_without_backend_allowlist_does_not_trust_context_ids(repository):
    assert reflection_case(repository,False)==(False,'evidence_not_in_pr')


def test_retained_lead_exhausted_budget_remains_deferred(verification_case):
    from core.review.budget import ReviewBudget
    from core.verification.source_verifier import SourceFindingVerifier
    provider,snapshot=verification_case(before='def size(items):\n    if not items:\n        return 0\n    return len(items)\n',after=BROKEN)
    c=candidate();c.title='Guard removed for missing items'
    verifier=SourceFindingVerifier(provider,snapshot,lambda _:pytest.fail('budget zero'),ReviewBudget(max_model_calls=0))
    kept,dropped=verify_candidates([c],index=build_diff_index(provider.diff(snapshot)),source_verifier=verifier.verify,
        refutation_validator=verifier.validated_refutation,verification_records=verifier.records)
    assert not kept and c.verify_status=='uncertain'
    assert dropped[0]['assessment']['disposition']=='deferred'
    assert verifier.records[0].status=='budget_exhausted' and not verifier.records[0].attempts


def test_newly_retained_flow_diagnostics_are_noninterfering(verification_case,monkeypatch):
    import importlib
    import time
    import uuid
    from core.review.budget import ReviewBudget
    from core.review.diagnostics import ReviewDiagnostics, capture
    pinned=verification_case(before='def size(items):\n    if not items:\n        return 0\n    return len(items)\n',after=BROKEN)
    monkeypatch.setattr(time,'monotonic',lambda:1000.0)
    monkeypatch.setattr(time,'perf_counter',lambda:1000.0)
    monkeypatch.setattr(time,'time',lambda:1000.0)
    monkeypatch.setattr(uuid,'uuid4',lambda:uuid.UUID(int=1))
    monkeypatch.setattr(importlib.import_module('core.runtime.review_runtime'),'ReviewBudget',lambda:ReviewBudget(started=1000.0))
    outputs=[];requests=[]
    for mode in ('off','on','failing'):
        trace=None if mode=='off' else ReviewDiagnostics('qualification-retention',capture_responses=True)
        if mode=='failing':
            def fail(*args,**kwargs):raise RuntimeError('failed diagnostic recorder')
            trace.record=fail
        with capture(trace):result,calls=runtime_case(None,pinned=pinned)
        assert len(calls)==1 and not result.product_findings
        assert result.provenance['budget']['calls']==1
        assert result.provenance['budget']['prompt_chars']==len(calls[0])
        assert any(u.get('hypothesis_id')=='lead-1' for u in result.unresolved)
        requests.append(calls);outputs.append(result.to_dict())
    assert requests[0]==requests[1]==requests[2]
    assert outputs[0]==outputs[1]==outputs[2]


def test_legacy_verified_word_after_retention_cannot_create_product_finding(verification_case):
    from core.agent.bundle_agent import AgentRunResult
    from core.runtime.review_runtime import ReviewRuntime
    provider,snapshot=verification_case(before='def size(items):\n    if not items:\n        return 0\n    return len(items)\n',after=BROKEN)
    class Discovery:
        def run_result(self,bundle,tools):
            c=candidate();c.bundle_id=bundle.id;c.title='Guard removed for missing items'
            return AgentRunResult(status='VALID_CANDIDATES',candidates=[c])
    result=ReviewRuntime(agent=Discovery(),rule_engine=lambda *a,**k:[],finding_verifier_mode='legacy',
        verification_llm=lambda _: 'VERIFIED').run(SimpleNamespace(review_snapshot=snapshot,input_provider=provider,
            pr_base_sha=snapshot.base_sha,pr_head_sha=snapshot.head_sha,files_changed=['app.py'],full_diff=provider.diff(snapshot)))
    assert not result.product_findings
    assert any(d['drop_reason']=='verification_provenance_missing' for d in result.dropped)
    assert any(u['reason']=='verification_provenance_missing' for u in result.unresolved)


def test_refutation_adapter_rejects_forged_requirement_authority(verification_case):
    from core.review.budget import ReviewBudget
    from core.verification.source_verifier import SourceFindingVerifier
    provider,snapshot=verification_case(before=BROKEN,after=PROTECTED)
    c=candidate()
    verifier=SourceFindingVerifier(provider,snapshot,lambda _:pytest.fail('no inference'),ReviewBudget(),source_rules=True)
    assert verifier.verify(c,None,[])=='DISPROVED'
    record=verifier.records[0]
    forged=record.behavior.model_copy(update={'requirement_refs':('invented',),'expectation_authority':'explicit_requirement'})
    verifier.records[0]=record.model_copy(update={'behavior':forged})
    assert verifier.validated_refutation(c) is None


def test_positive_heuristic_cannot_be_inverted_into_refutation(verification_case):
    from core.review.budget import ReviewBudget
    from core.domain.finding_verification import disposition_for
    from core.verification.source_verifier import SourceFindingVerifier
    provider,snapshot=verification_case(before='limit = settings.limit\n',after='limit = 10\n')
    c=Candidate(bundle_id='bundle',file='app.py',source='rule',title='Configured limit ignored',claim='Configured limit is ignored',
        existing_code='limit = 10',invariant='Use settings limit',violating_condition='Configured limit differs',expected='20',actual='10')
    verifier=SourceFindingVerifier(provider,snapshot,lambda _:pytest.fail('no inference'),ReviewBudget())
    assert verifier.record_source_check(c,'config_lookup',None,[])=='VERIFIED'
    verifier.records[0]=verifier.records[0].model_copy(update={'verdict':'refuted',
        'assessment':disposition_for('completed','refuted',protocol='valid',evidence='valid')})
    # Structural validation and replay of a positive predicate are insufficient directionality.
    verifier.records[0].validate_current(verifier.observations)
    assert verifier.validated_refutation(c) is None


@pytest.mark.parametrize('matching',[True,False])
def test_refutation_authority_binds_the_exact_original_criterion(verification_case,tmp_path,matching):
    from core.review.budget import ReviewBudget
    from core.review.evidence_transport import EvidenceView
    from core.intent.service import load_intent
    from core.verification.source_verifier import SourceFindingVerifier
    provider,snapshot=verification_case(before=BROKEN,after=PROTECTED)
    c=candidate();path=tmp_path/'original-requirements.json'
    path.write_text(json.dumps({'requirements':[{'id':'original','description':'Selected obligation',
        'acceptance_criterion':c.invariant if matching else 'An unrelated original obligation', 'paths':['app.py']}]}))
    view=EvidenceView(provider,snapshot,intent=load_intent(path))
    c.evidence_context=view.context(('app.py',),bundle_id=c.bundle_id,origin_id='lead')
    verifier=SourceFindingVerifier(provider,snapshot,lambda _:pytest.fail('no inference'),ReviewBudget(),source_rules=True,evidence_view=view)
    assert verifier.verify(c,None,[])=='DISPROVED'
    record=verifier.records[0]
    if not matching:
        verifier.records[0]=record.model_copy(update={'behavior':record.behavior.model_copy(update={
            'requirement_refs':('original',),'expectation_authority':'explicit_requirement'})})
    assert (verifier.validated_refutation(c) is not None)==matching
