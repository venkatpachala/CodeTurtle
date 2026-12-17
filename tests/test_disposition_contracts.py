"""01.1 mechanism regressions; scripted fixtures are not fresh model evidence."""
import pytest
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from dataclasses import replace
from types import SimpleNamespace

from core.runtime.models import ReviewResult, Candidate
from core.review.budget import ReviewBudget
from core.verification.source_verifier import SourceFindingVerifier
from tests.test_input_snapshot import repository
from tests.test_requirement_investigator import requirement_case
from tests.test_requirement_first_runtime import run_case
from tests.test_source_finding_verifier import verification_case, candidate
from tests.test_source_finding_verifier import response_for, PROTECTED
from core.domain.finding_verification import DispositionAssessment, BehavioralClaim, FindingVerificationRecord, Outcome, disposition_for
from core.runtime.review_runtime import ReviewRuntime
from core.agent.bundle_agent import AgentRunResult
from core.review.contract import ReviewTarget, ReviewHealth


@pytest.mark.parametrize('tamper',['missing','duplicate','claim','fingerprint','snapshot','decision_response','legacy_flag','behavior_inputs','behavior_actual','behavior_authority','hypothesis','capture_missing','attempt_invalid'])
def test_current_canonical_integrity_rejects_independent_tampering(requirement_case,tamper):
    raw=run_case(requirement_case).to_dict();record=raw['finding_verifications'][0]
    if tamper in ('missing','legacy_flag'):
        raw['finding_verifications']=[]
        if tamper=='legacy_flag':raw['provenance']['legacy_unknown']=True;raw['migration']={'from':'2.0'}
    elif tamper=='duplicate':raw['finding_verifications'].append({**copy.deepcopy(record),'id':'other'})
    elif tamper=='claim':record['claim']['actual']='different'
    elif tamper=='fingerprint':record['candidate_fingerprint']='a'*64
    elif tamper=='snapshot':record['snapshot_id']='a'*64
    elif tamper=='decision_response':record['decision']['rationale']='changed after capture'
    elif tamper=='behavior_inputs':record['behavior'].update(trigger_kind='direct_invocation',inputs_json='{"invented":1}')
    elif tamper=='behavior_actual':record['behavior'].update(actual={'kind':'raises','property':'result','value':'InventedError'},actual_basis='bounded_calculation')
    elif tamper=='behavior_authority':
        raw['requirements'].append({**raw['requirements'][0],'id':'R2','acceptance_criterion':'Different requirement'})
        record['behavior'].update(requirement_refs=['R2'],expectation_authority='explicit_requirement')
        raw.pop('requirement_coverage')
    elif tamper=='hypothesis':record['behavior']['hypothesis_refs']=['invented']
    elif tamper=='capture_missing':
        for key in ('response_sha256','response_characters','retained_sha256'):record['attempts'][-1][key]=None
    else:record['attempts'][-1]['assessment']=disposition_for('invalid_response',protocol='parse_invalid',category='parse').model_dump(mode='json')
    with pytest.raises(ValueError):ReviewResult.from_dict(raw)


@pytest.mark.parametrize('state',['unresolved_support','invalid_claim_support','deferred_support','model_bounded','source_rule_attempt'])
def test_impossible_method_status_disposition_tuples_are_rejected(requirement_case,state):
    raw=run_case(requirement_case).to_dict();record=raw['finding_verifications'][0]
    if state=='unresolved_support':record.update(verdict='unresolved',decision=None)
    elif state=='invalid_claim_support':record.update(status='invalid_claim',claim=None,candidate_fingerprint=None,decision=None,verdict='unresolved')
    elif state=='deferred_support':record.update(status='budget_exhausted')
    elif state=='model_bounded':record['assessment']['semantic_check']='bounded_supported'
    else:record.update(verification_method='source_rule',source_rule_id='python-none-len-v1')
    with pytest.raises(ValueError):FindingVerificationRecord.model_validate(record)
    with pytest.raises(ValueError):ReviewResult.from_dict(raw)


def test_non_json_invalid_claim_does_not_escape_capture():
    verifier=SourceFindingVerifier(None,None,lambda _:pytest.fail('no request'),ReviewBudget())
    c=candidate();c.execution_path={'unordered','invalid'}
    assert verifier.verify(c,None,[])=='UNCERTAIN'
    assert verifier.records[0].status=='invalid_claim'
    assert verifier.records[0].raw_claim_encoding=='unsupported_types'


@pytest.mark.parametrize('call_limit',[0,1])
def test_budget_deferral_is_distinct_from_invalid_response_and_not_reached(verification_case,call_limit):
    provider,snapshot=verification_case();calls=[]
    def invalid(prompt):calls.append(prompt);return 'not JSON'
    verifier=SourceFindingVerifier(provider,snapshot,invalid,ReviewBudget(max_model_calls=call_limit))
    assert verifier.verify(candidate(),None,[])=='UNCERTAIN'
    record=verifier.records[0]
    assert record.assessment.disposition=='deferred' and record.status=='budget_exhausted'
    assert len(calls)==len(record.attempts)==call_limit
    if call_limit:assert record.attempts[0].assessment.protocol_status=='parse_invalid'


def test_returned_response_hash_clipping_and_invalid_prefix_cannot_promote(verification_case):
    provider,snapshot=verification_case()
    raw=' '*16001+json.dumps({'verdict':'supported'})
    verifier=SourceFindingVerifier(provider,snapshot,lambda _:raw,ReviewBudget())
    assert verifier.verify(candidate(),None,[])=='UNCERTAIN'
    for a in verifier.records[0].attempts:
        assert a.response_clipped and a.response_characters==len(raw)
        assert a.response_sha256==hashlib.sha256(raw.encode()).hexdigest()
        assert a.retained_sha256==hashlib.sha256(raw[:16000].encode()).hexdigest()
        assert a.assessment.disposition=='invalid'


@pytest.mark.parametrize('source_rule',[False,True])
def test_sound_narrow_refutation_keeps_method_and_semantic_strength(verification_case,source_rule):
    provider,snapshot=verification_case(after=PROTECTED)
    verifier=SourceFindingVerifier(provider,snapshot,lambda p:json.dumps(response_for(p,'refuted',basis='head_guard')),ReviewBudget(),source_rules=source_rule)
    assert verifier.verify(candidate(),None,[])=='DISPROVED'
    r=verifier.records[0];r.validate_current(verifier.observations)
    assert r.assessment.disposition=='refuted' and r.assessment.evidence_status=='valid'
    assert r.assessment.semantic_check==('bounded_refuted' if source_rule else 'not_established')
    assert len(r.attempts)==(0 if source_rule else 1)


def test_valid_unresolved_protocol_preserves_completed_evidence_check(verification_case):
    provider,snapshot=verification_case()
    verifier=SourceFindingVerifier(provider,snapshot,lambda p:json.dumps(response_for(p,'unresolved')),ReviewBudget())
    assert verifier.verify(candidate(),None,[])=='UNCERTAIN'
    assert verifier.records[0].assessment.work_status=='completed'
    assert verifier.records[0].assessment.evidence_status=='valid'
    assert verifier.records[0].assessment.disposition=='unresolved'


def test_legacy_verifier_survivor_without_record_remains_unresolved(verification_case):
    provider,snapshot=verification_case(before='def size(items):\n    return 0\n')
    class Discovery:
        def run_result(self,bundle,tools):
            c=candidate();c.bundle_id=bundle.id
            return AgentRunResult(status='VALID_CANDIDATES',candidates=[c])
    result=ReviewRuntime(agent=Discovery(),rule_engine=lambda *a,**k:[],finding_verifier_mode='legacy',verification_llm=lambda _:'VERIFIED').run(SimpleNamespace(
        review_snapshot=snapshot,input_provider=provider,pr_base_sha=snapshot.base_sha,pr_head_sha=snapshot.head_sha,
        files_changed=['app.py'],full_diff=provider.diff(snapshot)))
    assert not result.product_findings and not result.approval_eligible
    assert result.health.status=='partial'
    assert any(x.get('reason')=='verification_provenance_missing' for x in result.unresolved)


@pytest.mark.parametrize('version',['2.0','2.1','2.2','2.3','2.4','2.5'])
def test_historical_publication_worker_display_and_serialization_boundaries(tmp_path,version):
    from core.output.publication import build_publication_plan
    from core.output.terminal import render_result_terminal
    from core.review.worker import _validate
    from rich.console import Console
    from core.review.finding import ReviewFinding
    raw=ReviewResult().to_dict();raw.update(schema_version=version,decision='MERGE',approval_eligible=True)
    raw['findings']=[ReviewFinding(id='old',file='app.py',line=1,title='Historical defect',claim='Old claim',verification_status='verified').to_dict()]
    historical=ReviewResult.from_dict(raw)
    assert not historical.product_findings and not historical.approval_eligible
    assert historical.findings[0].claim=='Old claim'
    stream=io.StringIO();render_result_terminal(historical,console=Console(file=stream))
    assert 'Historical defect' in stream.getvalue() and 'unqualified' in stream.getvalue()
    with pytest.raises(ValueError,match='historical'):build_publication_plan(historical,full_diff='',approve=True)
    path=tmp_path/'old.json';path.write_text(json.dumps(historical.to_dict()))
    with pytest.raises(ValueError,match='historical'):_validate(path,{})
    assert ReviewResult.from_dict(json.loads(path.read_text())).schema_version==version


def test_unknown_behavior_is_immutable_and_does_not_infer_from_text():
    b=BehavioralClaim(raw_trigger='None',raw_expected='0',raw_actual='raises')
    assert b.trigger_kind=='unknown' and b.inputs_json is None and b.actual is None
    with pytest.raises(ValueError):b.raw_actual='TypeError'
    assert Outcome(kind='return_value',property='value',value=' ').value==' '
    with pytest.raises(ValueError):BehavioralClaim(raw_trigger='x',raw_expected='a',raw_actual='b',trigger_kind='direct_invocation')


@pytest.mark.parametrize('predicate',['removed_zero_guard','config_lookup','duplicate_override','external_cli'])
def test_every_shortcut_reports_unavailable_source_without_model_attempts(predicate):
    verifier=SourceFindingVerifier(None,None,lambda _:pytest.fail('no inference'),ReviewBudget())
    assert verifier.record_source_check(candidate(),predicate,None,[])=='UNCERTAIN'
    record=verifier.records[0];record.validate_current({})
    assert record.verification_method=='source_heuristic' and record.heuristic_id==predicate
    assert record.status=='context_unavailable' and not record.attempts


@pytest.mark.parametrize('predicate',['removed_zero_guard','config_lookup'])
def test_source_heuristic_authenticated_payload_is_checked_without_model_decision(verification_case,predicate):
    from core.verification.diff_index import build_diff_index
    from core.rules.python_contracts import removed_zero_guard_candidates
    if predicate=='removed_zero_guard':
        provider,snapshot=verification_case(before='def divide(x, y):\n    if y == 0:\n        return 0\n    return x / y\n',after='def divide(x, y):\n    return x / y\n')
        c=removed_zero_guard_candidates(build_diff_index(provider.diff(snapshot)),{'app.py':'B1'})[0]
    else:
        provider,snapshot=verification_case(before='limit = settings.limit\n',after='limit = 10\n')
        c=Candidate(bundle_id='B1',file='app.py',title='Configured limit ignored',claim='Configuration limit is ignored',
            existing_code='limit = 10',invariant='Use settings limit',violating_condition='Configured limit differs',expected='20',actual='10')
    verifier=SourceFindingVerifier(provider,snapshot,lambda _:pytest.fail('no model request'),ReviewBudget())
    assert verifier.record_source_check(c,predicate,None,[])=='VERIFIED'
    record=verifier.records[0];record.validate_current(verifier.observations)
    assert record.decision is None and not record.attempts and record.evidence_level=='source_heuristic'
    assert record.assessment.semantic_check=='not_established'
    with pytest.raises(ValueError):record.validate_current({})
    changed=record.heuristic_check.model_copy(update={'diff_text':record.heuristic_check.diff_text+'\n'})
    with pytest.raises(ValueError):record.model_copy(update={'heuristic_check':changed}).validate_current(verifier.observations)


@pytest.mark.parametrize('predicate',['duplicate_override','external_cli'])
def test_unvalidated_signal_text_cannot_mint_authenticated_shortcut_provenance(verification_case,predicate):
    provider,snapshot=verification_case()
    c=candidate()
    c.risk_signals=[{'kind':'duplicate_definition','symbol':'size','evidence':['app.py:1: def size(a)','app.py:2: def size(a,b)']},
                   {'kind':'cross_file_argument_contract','evidence':['known_cli_contract: gifsicle --resize-fit','gifsicle --resize-fit']}]
    verifier=SourceFindingVerifier(provider,snapshot,lambda _:pytest.fail('no model request'),ReviewBudget())
    assert verifier.record_source_check(c,predicate,None,[])=='UNCERTAIN'
    assert verifier.records[0].heuristic_id==predicate and verifier.records[0].verdict=='unresolved'


@pytest.mark.skipif(not Path('/baseline/core').is_dir(),reason='requires preserved pre-implementation source mount')
def test_exact_provider_schemas_and_claim_finding_fingerprints_match_checkpoint():
    # The same deterministic input is evaluated by the actual old and new classes,
    # not a restatement of their hash or schema-generation implementation.
    code='''import json
from core.agent.semantic import _assessment_schema, span_proof_schema
from core.domain.finding_verification import FindingClaim, FindingDecision
from core.intent.investigator import RequirementDecision
from core.review.finding import ReviewFinding
claim=FindingClaim(file="app.py",symbol="size",claim="None raises",existing_code="    return len(items)",invariant="None returns zero",violating_condition="None",expected="0",actual="raises",execution_path=("size",))
finding=ReviewFinding(id="F1",file="app.py",line=2,title="Test",claim="None raises",existing_code=claim.existing_code,violating_condition="None",actual="raises")
print(json.dumps(dict(claim=claim.fingerprint,finding=finding.fingerprint,schemas=[_assessment_schema(["CU-001"],["R1"]).model_json_schema(),span_proof_schema([{"span_id":"B1","side":"base"},{"span_id":"H1","side":"head"}]).model_json_schema(),FindingDecision.model_json_schema(),RequirementDecision.model_json_schema()]),sort_keys=True))
'''
    observations=[]
    for source in ('/baseline','/workspace'):
        p=subprocess.run([sys.executable,'-B','-c',code],cwd='/tmp',env=os.environ|{'PYTHONPATH':source},capture_output=True,text=True)
        assert p.returncode==0,p.stderr
        observations.append(json.loads(p.stdout))
    assert observations[0]==observations[1]


@pytest.mark.skipif(not Path('/phase00c/cases').is_dir(),reason='requires frozen diagnostic inputs')
@pytest.mark.parametrize('case',['C01','C02','C03','C04','C05','C06'])
def test_actual_historical_artifacts_retain_raw_predictions_claim_identity_and_unknown_provenance(case):
    from core.domain.finding_verification import FindingClaim
    raw=json.loads((Path('/phase00c/cases')/case/'result.json').read_text())
    legacy=ReviewResult.from_dict(raw);output=legacy.to_dict()
    assert legacy.schema_version=='2.4' and not legacy.product_findings
    assert output['agent_runs']==raw['agent_runs']
    assert output['dropped']==raw['dropped']
    for old,new in zip(raw['finding_verifications'],output['finding_verifications']):
        assert FindingClaim.model_validate(old['claim']).fingerprint==old['candidate_fingerprint']==new['candidate_fingerprint']
        assert [a['response'] for a in new['attempts']]==[a['response'] for a in old['attempts']]
        assert new['assessment'] is None and new['behavior'] is None


def test_richer_behavior_requires_replayable_fact_not_structural_validity_alone(verification_case):
    from tests.test_pure_contract_verifier import BEFORE,AFTER,CONTRACT,case_candidate,bind_authenticated_requirement
    from core.runtime.models import Bundle
    provider,snapshot=verification_case(before=BEFORE,after=AFTER)
    def choose(prompt):
        options=json.loads(prompt.split('\nPACKAGE\n',1)[1])['options']
        return json.dumps({'selected':next(k for k,v in options.items() if v=='False'),'reason':'Scripted contract interpretation'})
    verifier=SourceFindingVerifier(provider,snapshot,lambda _:pytest.fail('no generic request'),ReviewBudget(),contract_complete=choose)
    bundle=Bundle(id='B1',requirements=[{'id':'R1','acceptance_criterion':CONTRACT,'paths':['app.py']}])
    assert verifier.verify(bind_authenticated_requirement(verifier,case_candidate()),bundle,[])=='VERIFIED'
    record=verifier.records[0];record.validate_current(verifier.observations)
    assert record.behavior.trigger_kind=='direct_invocation' and record.behavior.actual_basis=='bounded_calculation'
    assert record.assessment.semantic_check=='not_established'  # expectation interpretation remains a model opinion
    assert record.evidence_level=='bounded_transition_model_contract'
    behavior=record.behavior.model_copy(update={'inputs_json':'{"invented":1}'})
    with pytest.raises(ValueError):record.model_copy(update={'behavior':behavior}).validate_current(verifier.observations)


def test_provider_value_error_is_not_invalid_model_json(verification_case):
    provider,snapshot=verification_case()
    def fail(_):raise ValueError('provider fixture error, no model response')
    verifier=SourceFindingVerifier(provider,snapshot,fail,ReviewBudget())
    assert verifier.verify(candidate(),None,[])=='UNCERTAIN'
    record=verifier.records[0];record.validate_current(verifier.observations)
    assert record.status=='provider_error' and record.assessment.reason_category=='provider'
    assert record.attempts[0].response is None


def test_source_rule_semantic_direction_must_agree_with_replayed_verdict(verification_case):
    provider,snapshot=verification_case()
    verifier=SourceFindingVerifier(provider,snapshot,lambda _:pytest.fail('no inference'),ReviewBudget(),source_rules=True)
    assert verifier.verify(candidate(),None,[])=='VERIFIED'
    record=verifier.records[0]
    bad=record.assessment.model_copy(update={'semantic_check':'bounded_refuted'})
    with pytest.raises(ValueError):record.model_copy(update={'assessment':bad}).validate_current(verifier.observations)


@pytest.mark.parametrize('mode',['disabled','admission','budget0','budget1','provider'])
def test_requirement_work_dispositions_and_actual_attempts(requirement_case,mode):
    from core.intent.investigator import RequirementInvestigator
    from tests.test_requirement_investigator import decision_for
    provider,snapshot,intent=requirement_case
    calls=[]
    def complete(stage,prompt):
        calls.append(stage)
        if mode=='provider':raise RuntimeError('fixture failure')
        return json.dumps(decision_for(prompt))
    investigator=RequirementInvestigator(complete,ReviewBudget(max_model_calls=0 if mode=='budget0' else 1 if mode=='budget1' else 12),max_requirements=0 if mode=='admission' else 8)
    run=investigator.run(intent,provider,snapshot,['app.py'],enabled=mode!='disabled')[0]
    disposition=run.to_dict()['assessment']
    expected='not_reached' if mode=='disabled' else 'unresolved' if mode=='provider' else 'deferred'
    assert disposition['disposition']==expected
    assert len(calls)==len(run.responses)==(1 if mode in ('budget1','provider') else 0)
    if mode=='provider':assert run.responses[0]['capture']['response'] is None
    assert run.candidate is None


def test_requirement_final_assessment_reconciles_failed_promotion_without_erasing_calls(requirement_case):
    result=run_case(requirement_case,verdict='DISPROVED')
    run=result.provenance['requirement_runs'][0]
    assert run['status']=='unresolved' and run['assessment']['disposition']=='unresolved'
    assert run['responses'][-1]['assessment']['disposition']=='suspected'


@pytest.mark.parametrize('mode',['provider','invalid_transition'])
def test_native_semantic_proof_typed_failure_retains_model_and_transport_distinction(tmp_path,mode):
    from tests.test_semantic_review import pinned_tools,assessment,proof_for
    from core.agent.bundle_agent import BundleAgent
    bundle,tools=pinned_tools(tmp_path)
    def respond(prompt):
        package=json.loads(prompt.split('\nPACKAGE\n',1)[1])
        if 'units' in package:return json.dumps({'assessments':[assessment(regression=True)]})
        if mode=='provider':raise RuntimeError('fixture provider failure')
        return json.dumps(proof_for(prompt,head_value='GET'))
    result=BundleAgent(llm=respond,discovery_protocol='semantic').run_result(bundle,tools)
    record=result.proof_runs[0]
    assert record['assessment']['disposition'] in ('unresolved','invalid')
    if mode=='provider':
        assert record['assessment']['reason_category']=='provider'
        assert record['attempts'][0]['response'] is None
    else:
        assert record['assessment']['reported_conclusion']=='violation_supported'
        assert record['assessment']['evidence_status']=='invalid'
        assert record['attempts'][0]['response'] is not None


def test_current_result_requires_verification_for_every_product_finding(requirement_case):
    raw = run_case(requirement_case).to_dict()
    raw['finding_verifications'] = []
    with pytest.raises(ValueError, match='verification'):
        ReviewResult.from_dict(raw)


def test_duplicate_promoted_findings_cannot_share_final_record(requirement_case):
    raw=run_case(requirement_case).to_dict()
    raw['findings'].append({**copy.deepcopy(raw['findings'][0]),'id':'F-another'})
    original=raw['findings'][0]['id']
    for evidence in raw['evidence']:
        if original in evidence['supports_claim_refs']:
            evidence['supports_claim_refs'].append('F-another')
    for investigation in raw['investigations']:
        if original in investigation['claim_refs']:
            investigation['claim_refs'].append('F-another')
    with pytest.raises(ValueError,match='duplicate.*verification'):
        ReviewResult.from_dict(raw)


def test_pure_trigger_text_cannot_diverge_from_authenticated_structured_inputs(verification_case):
    from tests.test_pure_contract_verifier import BEFORE,AFTER,CONTRACT,case_candidate,bind_authenticated_requirement
    from core.runtime.models import Bundle
    from core.domain.finding_verification import FindingClaim
    provider,snapshot=verification_case(before=BEFORE,after=AFTER)
    def choose(prompt):
        options=json.loads(prompt.split('\nPACKAGE\n',1)[1])['options']
        return json.dumps({'selected':next(k for k,v in options.items() if v=='False'),'reason':'Scripted interpretation'})
    verifier=SourceFindingVerifier(provider,snapshot,lambda _:pytest.fail('no generic inference'),ReviewBudget(),contract_complete=choose)
    assert verifier.verify(bind_authenticated_requirement(verifier,case_candidate()),Bundle(id='B1',requirements=[{'id':'R1','acceptance_criterion':CONTRACT,'paths':['app.py']}]),[])=='VERIFIED'
    record=verifier.records[0]
    changed=FindingClaim.model_validate(record.claim.model_dump(mode='json')|{'violating_condition':"permits(text='ascii', limit=999)"})
    tampered=record.model_copy(update={'claim':changed,'candidate_fingerprint':changed.fingerprint,
        'behavior':record.behavior.model_copy(update={'raw_trigger':changed.violating_condition}),
        'decision':record.decision.model_copy(update={'checked_trigger':changed.violating_condition})})
    with pytest.raises(ValueError,match='invocation|trigger'):
        tampered.validate_current(verifier.observations)


def test_model_only_support_is_not_static_proof(requirement_case):
    result = run_case(requirement_case)
    assert result.product_findings[0].evidence_level == 'source_supported'


def test_invalid_claim_is_retained_without_invented_fingerprint():
    verifier = SourceFindingVerifier(None, None, lambda _: pytest.fail('no request'), ReviewBudget())
    assert verifier.verify(Candidate(bundle_id='B1', file='app.py'), None, []) == 'UNCERTAIN'
    record = verifier.records[0]
    assert record.status == 'invalid_claim' and record.claim is None
    assert record.candidate_fingerprint is None and record.raw_claim_sha256


def test_actual_provider_failure_preserves_an_attempt(verification_case):
    provider, snapshot = verification_case()
    def fail(_):
        raise RuntimeError('fixture transport failure')
    verifier = SourceFindingVerifier(provider, snapshot, fail, ReviewBudget())
    assert verifier.verify(candidate(), None, []) == 'UNCERTAIN'
    assert verifier.records[0].status == 'provider_error'
    assert len(verifier.records[0].attempts) == 1
    assert verifier.records[0].attempts[0].response is None


@pytest.mark.parametrize('version', ['2.0','2.1','2.2','2.3','2.4','2.5'])
def test_historical_schema_is_retained_without_fresh_eligibility(version):
    raw = ReviewResult().to_dict()
    raw['schema_version'] = version
    result = ReviewResult.from_dict(raw)
    assert result.schema_version == version
    assert result.to_dict()['schema_version'] == version
    assert not result.approval_eligible
