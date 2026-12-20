"""Actual controlled execution is separate from mocked protocol checks."""
import json
from dataclasses import replace
import pytest
from core.review.behavioral_execution import (CheckSpec,CheckLimits,ExpectationGrant,BehavioralExecutor,BubblewrapCheckRunner,eligible_function,validate_execution_receipt)
from core.domain.finding_verification import Outcome
from core.review.budget import ReviewBudget
from tests.test_input_snapshot import repository
from tests.test_source_finding_verifier import verification_case,candidate,PROTECTED,BROKEN
from tests.test_analytical_reliability import bind_requirement
from core.verification.source_verifier import SourceFindingVerifier


@pytest.fixture
def actual_boundary():
    runner=BubblewrapCheckRunner()
    qualification=runner.qualify()
    if not qualification['qualified']:pytest.skip('actual Bubblewrap boundary unavailable: '+qualification['boundary'].get('output','')[:150])
    return runner


def setup_check(verification_case,tmp_path,runner,before=PROTECTED,after=BROKEN,expected=True):
    provider,snapshot=verification_case(before=before,after=after)
    c=candidate();c.violating_condition='size(items=None)';c.expected='0';c.actual='TypeError';c.start_line=2;c.existing_code='    return len(items)'
    if after==PROTECTED:c.start_line=4
    verifier=SourceFindingVerifier(provider,snapshot,lambda _:pytest.fail('no model needed for admitted execution'),ReviewBudget())
    c=bind_requirement(verifier,c,c.invariant)
    grants=(ExpectationGrant('Scoped',verifier.evidence_view.intent.source.content_hash,'app.py','size','{"items":null}',Outcome(kind='return_value',property='result',value='0')), ) if expected else ()
    service=BehavioralExecutor(runner,allowed_paths=('app.py',),artifact_root=tmp_path/'checks',expectations=grants)
    spec=service.admit(c,verifier.evidence_view)
    return provider,snapshot,c,verifier,service,spec


@pytest.mark.parametrize('after,expected,classification',[(BROKEN,True,'introduced_failure'),(PROTECTED,True,'preserved_expected'),(BROKEN,False,'behavioral_difference')])
def test_actual_identical_pair_and_scoped_requirement(verification_case,tmp_path,actual_boundary,after,expected,classification):
    provider,snapshot,c,verifier,service,spec=setup_check(verification_case,tmp_path,actual_boundary,after=after,expected=expected)
    check=service.execute(spec,provider,snapshot)
    assert check['classification']==classification
    assert all(len(check['sides'][s])==2 for s in ('base','head'))
    assert all(x['target_reached'] and x['cleanup'] for rows in check['sides'].values() for x in rows)
    assert check['sides']['base'][0]['outcome']['value']=='0'
    validate_execution_receipt(check,snapshot_id=snapshot.id)
    forged=dict(check,classification='forged')
    with pytest.raises(ValueError,match='altered'):validate_execution_receipt(forged)
    assert len(list((tmp_path/'checks').glob('*.json')))==1


def test_unavailable_never_executes_or_claims_difference(verification_case,tmp_path):
    runner=BubblewrapCheckRunner(executable='/missing/bwrap')
    provider,snapshot,c,verifier,service,spec=setup_check(verification_case,tmp_path,runner)
    check=service.execute(spec,provider,snapshot)
    assert check['verdict']=='unresolved' and check['classification']=='unavailable' and check['sides']['head']==[]
    assert not check['sides']['base'][0]['target_reached']
    with pytest.raises(ValueError,match='unavailable'):validate_execution_receipt(check)


def test_forged_spec_and_stale_revision_rejected(verification_case,tmp_path):
    provider,snapshot,c,verifier,service,spec=setup_check(verification_case,tmp_path,BubblewrapCheckRunner())
    with pytest.raises(ValueError,match='not admitted'):service.execute(spec.model_copy(update={'head_file_sha256':'0'*64}),provider,snapshot)
    with pytest.raises(ValueError):CheckSpec.model_validate(spec.model_dump(mode='json')|{'head_operation':[8,2]})
    with pytest.raises(ValueError):CheckSpec.model_validate(spec.model_dump(mode='json')|{'inputs_json':'{"items": (1,2)}'})


@pytest.mark.parametrize('source',['import os\ndef size(items):\n    return len(items)\n','def size(items):\n    while True: pass\n','@decorate\ndef size(items):\n    return len(items)\n','def size(items):\n    return eval(items)\n','def size(items):\n    return len(items)\ndef size(items):\n    return items\n'])
def test_unsupported_targets_are_not_executed(source):
    with pytest.raises((ValueError,SyntaxError)):eligible_function(source,'size')


def test_actual_boundary_timeout_cleanup(actual_boundary):
    # Trusted boundary probe, not an admitted model/target program.
    runner=BubblewrapCheckRunner(CheckLimits(wall_seconds=.15,cpu_seconds=2))
    result=runner._invoke(b'# controlled boundary fixture\n','while True: pass')
    assert result['status']=='timed_out' and result['cleanup']


def test_fake_qualification_cannot_certify_boundary(monkeypatch):
    runner=BubblewrapCheckRunner()
    monkeypatch.setattr(runner,'_invoke',lambda *a,**k:{'status':'completed','cleanup':True,'output':'{"checks":{"invented":true}}'})
    assert not runner.qualify()['qualified']


@pytest.mark.parametrize('after,answer',[(BROKEN,'VERIFIED'),(PROTECTED,'DISPROVED')])
def test_actual_source_verification_and_authenticated_record(verification_case,tmp_path,actual_boundary,after,answer):
    provider,snapshot,c,verifier,service,spec=setup_check(verification_case,tmp_path,actual_boundary,after=after)
    verifier.executable_verifier=service
    assert verifier.verify(c,None,[])==answer
    record=verifier.records[-1]
    assert record.verification_method=='isolated_execution' and not record.attempts
    assert record.assessment.semantic_check=='executed_scoped'
    record.validate_current(verifier.observations)
    assert verifier.budget.calls==0
    # Cold replay and forged evidence must not acquire execution authority.
    from core.review.behavioral_execution import _RECEIPTS
    receipt=record.execution_check
    known=_RECEIPTS.pop(receipt['receipt_id'])
    try:
        with pytest.raises(ValueError,match='reexecution'):record.validate_current(verifier.observations)
    finally:_RECEIPTS[receipt['receipt_id']]=known
    raw=record.model_dump(mode='json')
    raw['execution_check']['classification']='unavailable'
    with pytest.raises(ValueError,match='incomplete execution'):
        type(record).model_validate(raw)


def test_exact_function_countercitation_with_other_definitions(verification_case,tmp_path,actual_boundary):
    prefix='"""controlled pure module"""\ndef helper(value):\n    return value\n\n'
    provider,snapshot=verification_case(before=prefix+BROKEN,after=prefix+PROTECTED)
    c=candidate();c.violating_condition='size(items=None)';c.expected='0';c.actual='TypeError'
    c.start_line=4+len(prefix.splitlines());c.existing_code='    return len(items)'
    verifier=SourceFindingVerifier(provider,snapshot,lambda _:pytest.fail('no model call'),ReviewBudget())
    c=bind_requirement(verifier,c,c.invariant)
    grant=ExpectationGrant('Scoped',verifier.evidence_view.intent.source.content_hash,'app.py','size','{"items":null}',Outcome(kind='return_value',property='result',value='0'))
    verifier.executable_verifier=BehavioralExecutor(actual_boundary,allowed_paths=('app.py',),artifact_root=tmp_path/'checks',expectations=(grant,))
    assert verifier.verify(c,None,[])=='DISPROVED'
    record=verifier.records[-1];record.validate_current(verifier.observations)
    assert all('def helper' not in citation.quote for citation in record.decision.counter_citations)


def test_cancelled_and_changed_profile_do_not_launch(verification_case,tmp_path,monkeypatch):
    runner=BubblewrapCheckRunner()
    provider,snapshot,c,verifier,service,spec=setup_check(verification_case,tmp_path,runner)
    monkeypatch.setattr(runner,'_invoke',lambda *a,**k:pytest.fail('cancelled work must not launch'))
    result=service.execute(spec,provider,snapshot,cancelled=lambda:True)
    assert result['classification']=='deferred' and not result['sides']['base']
    runner.limits=CheckLimits(cpu_seconds=3)
    service.executions=0
    with pytest.raises(ValueError,match='profile differs'):service.execute(spec,provider,snapshot)


def test_changed_environment_and_stale_source_refused(verification_case,tmp_path,monkeypatch):
    runner=BubblewrapCheckRunner()
    provider,snapshot,c,verifier,service,spec=setup_check(verification_case,tmp_path,runner)
    monkeypatch.setattr(runner,'environment_id',lambda:'f'*64)
    with pytest.raises(ValueError,match='environment differs'):service.execute(spec,provider,snapshot)
    service.executions=0
    with pytest.raises(ValueError,match='stale check snapshot'):
        service.execute(spec,provider,snapshot.model_copy(update={'config_sha256':'0'*64}))


def test_budget_and_owner_path_admission(verification_case,tmp_path):
    provider,snapshot,c,verifier,service,spec=setup_check(verification_case,tmp_path,BubblewrapCheckRunner())
    service.executions=service.max_checks
    with pytest.raises(ValueError,match='budget exhausted'):service.execute(spec,provider,snapshot)
    service.allowed_paths=frozenset()
    with pytest.raises(ValueError,match='scope unsupported'):service.admit(c,verifier.evidence_view)


@pytest.mark.parametrize('before,after,expected,classification',[
    (BROKEN,PROTECTED,'0','intentional_repair'),
    (BROKEN,BROKEN,'0','preexisting_failure'),
    ('def size(items):\n    return items > 5\n','def size(items):\n    return items >= 5\n','False','introduced_failure'),
])
def test_actual_inverse_preexisting_and_boundary(verification_case,tmp_path,actual_boundary,before,after,expected,classification):
    provider,snapshot=verification_case(before=before,after=after)
    c=candidate();c.violating_condition='size(items=5)' if 'items >' in before else 'size(items=None)'
    c.expected=expected;c.actual='True' if expected=='False' else 'TypeError'
    c.start_line=len(after.splitlines());c.existing_code=after.splitlines()[-1]
    verifier=SourceFindingVerifier(provider,snapshot,lambda _:pytest.fail('no model call'),ReviewBudget())
    c=bind_requirement(verifier,c,c.invariant)
    inputs='{"items":5}' if expected=='False' else '{"items":null}'
    grant=ExpectationGrant('Scoped',verifier.evidence_view.intent.source.content_hash,'app.py','size',inputs,Outcome(kind='return_value',property='result',value=expected))
    service=BehavioralExecutor(actual_boundary,allowed_paths=('app.py',),artifact_root=tmp_path/'checks',expectations=(grant,))
    check=service.execute(service.admit(c,verifier.evidence_view),provider,snapshot)
    assert check['classification']==classification
    assert check['verdict']==('supported' if classification=='introduced_failure' else 'refuted')


def test_actual_exception_is_not_generic_wrong_outcome_proof(verification_case,tmp_path,actual_boundary):
    provider,snapshot,c,verifier,service,spec=setup_check(verification_case,tmp_path,actual_boundary)
    service._claims[spec.id]=service._claims[spec.id].model_copy(update={'actual':'ValueError'})
    check=service.execute(spec,provider,snapshot)
    assert check['classification']=='introduced_failure' and check['verdict']=='unresolved'
    assert 'exact candidate' in check['reason']


def test_actual_boundary_environment_network_and_memory_restrictions(actual_boundary):
    assert len(actual_boundary.qualification['checks'])==13
    assert all(actual_boundary.qualification['checks'].values())
    # Trusted probes execute only after actual qualification, not target programs.
    net=actual_boundary._invoke(b'# boundary fixture',"import socket\ns=socket.socket();s.settimeout(.1)\ntry:s.connect(('192.0.2.1',443))\nexcept OSError:print('NETWORK_DENIED')\nelse:raise SystemExit(9)")
    assert net['status']=='completed' and 'NETWORK_DENIED' in net['output'] and net['cleanup']
    mem=actual_boundary._invoke(b'# boundary fixture',"try:bytearray(1024*1024*1024)\nexcept MemoryError:print('MEMORY_DENIED')\nelse:raise SystemExit(9)")
    assert mem['status']=='completed' and 'MEMORY_DENIED' in mem['output'] and mem['cleanup']


@pytest.mark.parametrize('outcome',[dict(kind='unknown',property='result',value='unknown'),dict(kind='side_effect',property='writes',value='yes')])
def test_unsupported_expectation_cannot_refute_result(verification_case,tmp_path,outcome):
    provider,snapshot,c,verifier,service,spec=setup_check(verification_case,tmp_path,BubblewrapCheckRunner())
    with pytest.raises(ValueError):CheckSpec.model_validate(spec.model_dump(mode='json')|{'expected':outcome})


def test_actual_runtime_owner_enabled_without_authority_stays_unresolved(verification_case,tmp_path,actual_boundary):
    from types import SimpleNamespace
    from core.runtime.review_runtime import ReviewRuntime
    provider,snapshot=verification_case()
    c=candidate();c.violating_condition='size(items=None)';c.expected='0';c.actual='TypeError'
    service=BehavioralExecutor(actual_boundary,allowed_paths=('app.py',),artifact_root=tmp_path/'checks')
    runtime=ReviewRuntime(agent=SimpleNamespace(run=lambda *a,**k:[c]),rule_engine=lambda *a,**k:[],finding_source_rules=False,executable_verifier=service)
    result=runtime.run(SimpleNamespace(repo_dir=str(provider.root),pr_base_sha=snapshot.base_sha,pr_head_sha=snapshot.head_sha,files_changed=['app.py'],full_diff=provider.diff(snapshot),requirement_strategy='off'))
    assert result.run_id==service.review_id
    assert not result.product_findings
    record=result.finding_verifications[-1]
    assert record.verdict=='unresolved' and record.execution_check['classification']=='behavioral_difference'
    assert record.execution_check['sides']['head'][0]['target_reached']
    from core.runtime.models import ReviewResult
    assert ReviewResult.from_dict(result.to_dict()).to_dict()==result.to_dict()


def test_actual_runtime_promotion_requires_original_authority(verification_case,tmp_path,actual_boundary):
    from types import SimpleNamespace
    from core.runtime.review_runtime import ReviewRuntime
    from core.runtime.models import ReviewResult
    provider,snapshot,c,verifier,service,spec=setup_check(verification_case,tmp_path,actual_boundary)
    c.evidence_context=None  # Runtime must recapture using its own snapshot/context.
    runtime=ReviewRuntime(agent=SimpleNamespace(run=lambda *a,**k:[c]),rule_engine=lambda *a,**k:[],finding_source_rules=False,executable_verifier=service)
    result=runtime.run(SimpleNamespace(repo_dir=str(provider.root),pr_base_sha=snapshot.base_sha,pr_head_sha=snapshot.head_sha,files_changed=['app.py'],full_diff=provider.diff(snapshot),review_intent=verifier.evidence_view.intent,requirement_strategy='off'))
    assert len(result.product_findings)==1
    record=result.finding_verifications[-1]
    assert record.verification_method=='isolated_execution' and record.verdict=='supported'
    assert ReviewResult.from_dict(result.to_dict()).to_dict()==result.to_dict()
    raw=result.to_dict();raw['run_id']='another-review'
    with pytest.raises(ValueError,match='another review'):ReviewResult.from_dict(raw)
    raw=result.to_dict();raw['intent_sources']=[]
    with pytest.raises(ValueError):ReviewResult.from_dict(raw)
    behavior=record.behavior.model_copy(update={'hypothesis_refs':('another-hypothesis',)})
    with pytest.raises(ValueError,match='hypothesis identity'):
        record.model_copy(update={'behavior':behavior}).validate_current({o.id:o for o in result.source_observations})


@pytest.mark.parametrize('field,value',[('snapshot_id','0'*64),('source_id','foreign-source')])
def test_wrong_requirement_context_never_grants_expectation(verification_case,tmp_path,field,value):
    provider,snapshot,c,verifier,service,spec=setup_check(verification_case,tmp_path,BubblewrapCheckRunner())
    ref=c.evidence_context.requirements[0].model_copy(update={field:value})
    c.evidence_context=c.evidence_context.model_copy(update={'requirements':(ref,)})
    assert service.admit(c,verifier.evidence_view).expected is None


@pytest.mark.parametrize('source,reason',[('from other import count\ndef size(items):\n    return count(items)\n','module effects'),('def size(items,extra):\n    return len(items)\n','cross-signature')])
def test_cross_file_and_signature_changes_are_explicitly_ineligible(verification_case,tmp_path,source,reason):
    provider,snapshot=verification_case(before=PROTECTED,after=source)
    c=candidate();c.violating_condition='size(items=None)'
    verifier=SourceFindingVerifier(provider,snapshot,lambda _: '',ReviewBudget())
    service=BehavioralExecutor(BubblewrapCheckRunner(),allowed_paths=('app.py',),artifact_root=tmp_path/'checks')
    with pytest.raises(ValueError,match=reason):service.admit(c,verifier.evidence_view)
    assert service.executions==0


def test_actual_unreached_head_operation_cannot_support_claim(verification_case,tmp_path,actual_boundary):
    before='def size(items):\n    return 0\n'
    after='def size(items):\n    if len(items):\n        return 0\n    return 1\n'
    provider,snapshot=verification_case(before=before,after=after)
    c=candidate();c.violating_condition='size(items=None)';c.start_line=4;c.existing_code='    return 1'
    verifier=SourceFindingVerifier(provider,snapshot,lambda _: '',ReviewBudget())
    c=bind_requirement(verifier,c,c.invariant)
    grant=ExpectationGrant('Scoped',verifier.evidence_view.intent.source.content_hash,'app.py','size','{"items":null}',Outcome(kind='return_value',property='result',value='0'))
    service=BehavioralExecutor(actual_boundary,allowed_paths=('app.py',),artifact_root=tmp_path/'checks',expectations=(grant,))
    check=service.execute(service.admit(c,verifier.evidence_view),provider,snapshot)
    assert check['classification']=='introduced_failure' and check['verdict']=='unresolved'
    assert 'not reached' in check['reason']


def test_execution_cannot_bypass_later_source_decision_validation(verification_case,tmp_path,actual_boundary,monkeypatch):
    import core.verification.source_verifier as source
    provider,snapshot,c,verifier,service,spec=setup_check(verification_case,tmp_path,actual_boundary)
    verifier.executable_verifier=service
    def reject(*a,**k):raise ValueError('controlled downstream evidence gate rejection')
    monkeypatch.setattr(source,'validate_finding_decision',reject)
    assert verifier.verify(c,None,[])=='UNCERTAIN'
    record=verifier.records[-1]
    assert record.verdict=='unresolved' and record.decision is None
    assert record.execution_check['verdict']=='supported' # Observation retained, gate still wins.
    assert record.status=='invalid_response' and not record.attempts


@pytest.mark.parametrize('failure',['environment','unstable','partial'])
def test_scripted_pair_failures_remain_inconclusive(verification_case,tmp_path,actual_boundary,monkeypatch,failure):
    # Scripted protocol classification only; these rows are not execution evidence.
    provider,snapshot,c,verifier,service,spec=setup_check(verification_case,tmp_path,actual_boundary)
    calls=[]
    def scripted(*a,**k):
        calls.append(1);n=len(calls)
        if failure=='partial' and n==3:return {'status':'timed_out','target_reached':False,'cleanup':True}
        return dict(status='completed',target_reached=True,operation_reached=True,
            environment_id='first' if n<=2 or failure!='environment' else 'other',python='scripted',
            outcome=dict(kind='return_value',property='result',value='1' if n==2 and failure=='unstable' else '0'))
    monkeypatch.setattr(actual_boundary,'run',scripted)
    check=service.execute(spec,provider,snapshot)
    assert check['classification']=='inconclusive' and check['verdict']=='unresolved'
    assert len(calls)==(3 if failure=='partial' else 4)


def test_actual_output_limit_is_bounded_and_cleaned(actual_boundary):
    result=actual_boundary._invoke(b'# trusted boundary fixture',"print('x'*100000)")
    assert result['status'] in ('output_limit','infrastructure_failure')
    assert len(result['output'].encode())<=actual_boundary.limits.output_bytes and result['cleanup']
