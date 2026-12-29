"""Phase07 deterministic policy/reporting contracts, no native inference."""
from core.review.contract import evaluate_policy, ReviewCoverage, ReviewHealth
from tests.test_production_contract import finding


def test_severity_and_model_status_alone_cannot_block():
    outcome=evaluate_policy(health=ReviewHealth(status='completed'),coverage=ReviewCoverage(eligible=1,packed=1,inspected=1),
        findings=[finding()],unresolved=[],execution={})
    assert outcome.decision=='COMMENT' and not outcome.approval_eligible


def test_attempted_execution_without_completion_is_inconclusive():
    outcome=evaluate_policy(health=ReviewHealth(status='completed'),coverage=ReviewCoverage(eligible=1,packed=1,inspected=1),
        findings=[],unresolved=[],execution={'skipped':False,'exit_code':None})
    assert outcome.decision=='COMMENT'
    assert outcome.review_disposition=='INCONCLUSIVE'

import json
from dataclasses import replace
from types import SimpleNamespace
import pytest
from core.review.contract import finding_assessment
from core.review.finding import ReviewFinding
from core.review.budget import ReviewBudget
from core.runtime.review_runtime import ReviewRuntime
from core.runtime.models import ReviewResult
from core.output.publication import build_publication_plan,render_review_report,deliver_review
from tests.test_input_snapshot import repository
from tests.test_source_finding_verifier import verification_case,candidate,PROTECTED,BROKEN
from tests.test_behavioral_execution import actual_boundary,setup_check
from core.verification.source_verifier import SourceFindingVerifier


def static_review(verification_case, *, prepared=False):
    provider,snapshot=verification_case()
    extra={}
    if prepared:
        from core.input.preparation import prepare_pr_snapshot
        target=dict(repo='owner/repo',number=1,base_sha=snapshot.base_sha,head_sha=snapshot.head_sha)
        provider,snapshot,report=prepare_pr_snapshot(provider.root,snapshot.base_sha,snapshot.head_sha,'',
            remote_inventory={'entries':[dict(path='app.py',previous_path='app.py',status='modified')],
                              'expected_count':1,'status':'complete','reasons':[]},remote_target=target)
        extra=dict(repo='owner/repo',number=1,pr_review_snapshot=snapshot,pr_input_provider=provider,source_preparation=report)
    c=candidate();c.severity="high"
    runtime=ReviewRuntime(agent=SimpleNamespace(run=lambda *a,**k:[c]),rule_engine=lambda *a,**k:[],finding_source_rules=True)
    result=runtime.run(SimpleNamespace(repo_dir=str(provider.root),pr_base_sha=snapshot.base_sha,pr_head_sha=snapshot.head_sha,
        review_snapshot=snapshot,input_provider=provider,files_changed=['app.py'],full_diff=provider.diff(snapshot),requirement_strategy='off',**extra))
    return result,provider.diff(snapshot)


@pytest.mark.parametrize('health',['completed','partial','failed','skipped'])
def test_independent_static_blocker_survives_other_analysis_failures(verification_case,health):
    result,_=static_review(verification_case)
    result.health=ReviewHealth(status=health)
    outcome=result.policy_outcome
    assert outcome.decision=='REQUEST_CHANGES' and outcome.review_disposition=='BLOCK'
    assert result.finding_assessments[0]['disposition']=='STATIC_CONFIRMED'
    assert result.finding_assessments[0]['attribution']=='INTRODUCED'
    assert result.health.status==health and not outcome.approval_eligible


@pytest.mark.parametrize('severity',['low','medium','high','critical'])
def test_severity_does_not_elevate_plain_model_support(tmp_path,severity):
    from tests.test_production_contract import result as source_result
    result=source_result()
    result.findings[0].severity=severity
    assert result.finding_assessments[0]['disposition']=='SOURCE_SUPPORTED'
    assert not result.finding_assessments[0]['blocking']
    assert result.policy_outcome.decision=='COMMENT'


@pytest.mark.parametrize('severity,blocks',[('low',False),('medium',False),('high',True),('critical',True),('blocking',False)])
def test_independent_evidence_severity_table(verification_case,severity,blocks):
    result,_=static_review(verification_case)
    result.findings[0].severity=severity
    assert result.finding_assessments[0]['blocking']==blocks
    assert (result.policy_outcome.decision=='REQUEST_CHANGES')==blocks


@pytest.mark.parametrize('change',['decision','approval','revision','duplicate'])
def test_publication_replays_canonical_evidence_not_mutable_labels(verification_case,change):
    result,diff=static_review(verification_case,prepared=True)
    if change=='decision':result.decision='MERGE'
    if change=='approval':result.approval_eligible=True
    if change=='revision':result.target=result.target.model_copy(update={'head_sha':'0'*40})
    if change=='duplicate':result.findings.append(replace(result.findings[0],id='F-forged'))
    with pytest.raises(ValueError):build_publication_plan(result,full_diff=diff,approve=change=='approval')


def test_failed_discovery_independent_blocker_can_preview_but_never_approve(verification_case):
    result,diff=static_review(verification_case,prepared=True)
    result.health=ReviewHealth(status='failed')
    plan=build_publication_plan(result,full_diff=diff)
    assert plan.event=='REQUEST_CHANGES' and '**Analysis:** failed' in plan.body
    assert 'STATIC_CONFIRMED' in plan.body and 'INTRODUCED' in plan.body
    assert deliver_review(None,plan,dry_run=True).status=='dry_run'
    with pytest.raises(ValueError):build_publication_plan(result,full_diff=diff,approve=True)


@pytest.mark.parametrize('reason',['budget_exhausted','contradictory_evidence','missing_requirement_authority','context_clipped'])
def test_material_uncertainty_never_becomes_clean(reason):
    result=evaluate_policy(health=ReviewHealth(status='partial'),coverage=ReviewCoverage(eligible=2,packed=1,inspected=1),
        findings=[],unresolved=[dict(reason=reason)],execution={})
    assert result.review_disposition=='NEEDS_REVIEW' and result.decision=='COMMENT' and not result.approval_eligible


@pytest.mark.parametrize('execution',[dict(skipped=True,skip_reason='sandbox_unavailable'),dict(skipped=False,exit_code=None),dict(skipped=False,exit_code=1)])
def test_inconclusive_required_execution_has_own_disposition(execution):
    result=evaluate_policy(health=ReviewHealth(status='completed'),coverage=ReviewCoverage(eligible=1,packed=1,inspected=1),
        findings=[],unresolved=[],execution=execution)
    assert result.review_disposition=='INCONCLUSIVE' and result.exit_code==3


@pytest.mark.parametrize('health,disposition,exit_code',[('completed','NO_BLOCKERS_FOUND',0),('partial','NEEDS_REVIEW',2),('failed','INCONCLUSIVE',3)])
def test_complete_empty_and_partial_empty_reports_are_distinct(health,disposition,exit_code):
    result=ReviewResult(health=ReviewHealth(status=health),inspection=ReviewCoverage(eligible=1,packed=1,inspected=1))
    assert result.policy_outcome.review_disposition==disposition
    assert result.policy_outcome.exit_code==exit_code
    report=render_review_report(result)
    assert disposition in report and 'not proof that the PR is correct' in report


def test_source_supported_json_markdown_and_cli_report_agree(tmp_path):
    from tests.test_production_contract import result as source_result
    from cli.main import app
    from typer.testing import CliRunner
    from tests.input_identity_helpers import bind_remote_fixture
    result,_=bind_remote_fixture(source_result(),tmp_path/'source-repo');data=result.to_dict()
    assert data['policy']['decision']=='COMMENT' and data['finding_assessments'][0]['attribution']=='UNKNOWN'
    report=render_review_report(result)
    assert 'SOURCE_SUPPORTED' in report and '**Blocking:** False' in report
    path=tmp_path/'report.json';path.write_text(json.dumps(data))
    shown=CliRunner().invoke(app,['report',str(path)])
    assert shown.exit_code==2 and 'SOURCE_SUPPORTED' in shown.output
    explained=CliRunner().invoke(app,['explain',str(path),'F-001'])
    assert explained.exit_code==2 and 'FV-C1' in explained.output
    reproduction=CliRunner().invoke(app,['reproduce',str(path),'F-001'])
    assert reproduction.exit_code==2 and 'no check was executed' in reproduction.output


def test_actual_execution_report_and_forged_receipt_are_separate(verification_case,tmp_path,actual_boundary):
    provider,snapshot,c,verifier,service,spec=setup_check(verification_case,tmp_path,actual_boundary)
    verifier.executable_verifier=service
    assert verifier.verify(c,None,[])=='VERIFIED'
    c.verify_status='verified';c.severity='high'
    record=verifier.records[-1]
    f=ReviewFinding.from_candidate_and_comment(c,c.start_line,finding_id='F-1',candidate_id=c.candidate_id,verification_record=record)
    assessment=finding_assessment(f,record,verifier.observations.values())
    assert assessment['disposition']=='RUNTIME_CONFIRMED' and assessment['blocking']
    # Report uses the same canonical join; no additional invocation is made.
    result=SimpleNamespace(findings=[f],finding_assessments=[assessment],finding_verifications=[record],source_observations=list(verifier.observations.values()))
    from core.output.publication import render_finding_report
    text=render_finding_report(result,f)
    assert 'Reproduction input' in text and 'single' in text.lower() and 'isolated_execution' in text
    raw=record.model_dump(mode='json');raw['execution_check']['classification']='preserved_expected'
    forged=record.model_copy(update={'execution_check':raw['execution_check']})
    assert not finding_assessment(f,forged,verifier.observations.values())['blocking']


def test_isolated_repair_refutation_retains_all_original_authority_checks(verification_case,tmp_path,actual_boundary):
    provider,snapshot,c,verifier,service,spec=setup_check(verification_case,tmp_path,actual_boundary,before=BROKEN,after=PROTECTED)
    verifier.executable_verifier=service
    assert verifier.verify(c,None,[])=='DISPROVED'
    assert verifier.validated_refutation(c) is not None
    c.violating_condition='different trigger'
    assert verifier.validated_refutation(c) is None


@pytest.mark.parametrize('status',['budget_exhausted','provider_error','invalid_response','context_unavailable'])
def test_dropped_verification_record_cannot_disappear_into_clean_review(status):
    from tests.test_production_contract import result as source_result
    from core.domain.finding_verification import disposition_for
    source=source_result()
    raw=source.finding_verifications[0]
    record=raw.model_copy(update=dict(status=status,verdict='unresolved',decision=None,attempts=(),assessment=disposition_for(status)))
    record.validate_current({o.id:o for o in source.source_observations})
    outcome=evaluate_policy(health=ReviewHealth(status='completed'),coverage=ReviewCoverage(eligible=1,packed=1,inspected=1),
        findings=[],unresolved=[],execution={},verification_records=[record],source_observations=source.source_observations)
    assert outcome.decision=='COMMENT' and not outcome.approval_eligible
    assert 'unresolved_hypotheses' in outcome.reasons


def test_canonical_rule_replay_is_not_substitute_for_pinned_git_authentication(verification_case,tmp_path):
    from tests.input_identity_helpers import bind_remote_fixture
    result,_=static_review(verification_case)
    result.target=result.target.model_copy(update=dict(repo='owner/repo',number=1))
    # The canonical final verifier remains the proof authority; remove only
    # redundant runtime summary evidence before the fixture's identity migration.
    changed=[]
    for record in result.finding_verifications:
        origins=tuple(o.model_copy(update={'kind':'rule','origin_id':result.findings[0].hypothesis_id or 'rule'}) for o in record.evidence_context.origins)
        changed.append(record.model_copy(update={'evidence_context':record.evidence_context.model_copy(update={'origins':origins})}))
    result=replace(result,evidence=[],investigations=[],finding_verifications=changed,
        findings=[replace(f,evidence_ids=[],source='rule') for f in result.findings])
    forged,diff=bind_remote_fixture(result,tmp_path/'different')
    # Internal references remain self-consistent; the new repository contains
    # different bytes. Publication must authenticate, not trust those hashes.
    forged._validate_contract_links()
    from cli.main import app
    from typer.testing import CliRunner
    stored=tmp_path/'forged.json';stored.write_text(json.dumps(forged.to_dict()))
    shown=CliRunner().invoke(app,['report',str(stored)])
    assert shown.exit_code==3 and 'UNQUALIFIED' in shown.output
    assert 'STATIC_CONFIRMED' not in shown.output
    with pytest.raises(ValueError,match='pinned Git'):
        build_publication_plan(forged,full_diff=diff)


def test_cold_execution_reproduce_displays_unqualified_recorded_values(verification_case,tmp_path,actual_boundary):
    from core.review.behavioral_execution import _RECEIPTS
    from typer.testing import CliRunner
    from cli.main import app
    provider,snapshot,c,verifier,service,spec=setup_check(verification_case,tmp_path,actual_boundary)
    c.evidence_context=None
    runtime=ReviewRuntime(agent=SimpleNamespace(run=lambda *a,**k:[c]),rule_engine=lambda *a,**k:[],finding_source_rules=False,executable_verifier=service)
    result=runtime.run(SimpleNamespace(repo_dir=str(provider.root),pr_base_sha=snapshot.base_sha,pr_head_sha=snapshot.head_sha,
        files_changed=['app.py'],full_diff=provider.diff(snapshot),review_intent=verifier.evidence_view.intent,requirement_strategy='off'))
    path=tmp_path/'execution.json';path.write_text(json.dumps(result.to_dict()))
    check=result.finding_verifications[-1].execution_check
    known=_RECEIPTS.pop(check['receipt_id'])
    try:
        shown=CliRunner().invoke(app,['reproduce',str(path),result.findings[0].id])
        assert shown.exit_code==3 and 'UNQUALIFIED STORED OBSERVATIONS' in shown.output
        assert spec.inputs_json in shown.output and spec.base_revision in shown.output
        assert 'TypeError' in shown.output and 'nothing was executed' in shown.output
        assert service.executions==1
    finally:_RECEIPTS[check['receipt_id']]=known


def test_independent_rule_finding_is_retained_when_discovery_actually_fails(verification_case):
    from core.agent.bundle_agent import AgentRunResult
    provider,snapshot=verification_case()
    c=candidate();c.severity='high';c.source='rule'
    runtime=ReviewRuntime(agent=SimpleNamespace(run_result=lambda *a,**k:AgentRunResult(status='INVALID_SCHEMA')),
        rule_engine=lambda *a,**k:[c],finding_source_rules=True)
    result=runtime.run(SimpleNamespace(repo_dir=str(provider.root),pr_base_sha=snapshot.base_sha,pr_head_sha=snapshot.head_sha,
        files_changed=['app.py'],full_diff=provider.diff(snapshot),requirement_strategy='off'))
    assert result.health.status=='failed'
    assert len(result.product_findings)==1 and result.policy_outcome.review_disposition=='BLOCK'
    assert result.decision=='REQUEST_CHANGES'


from tests.test_gateway_http import ollama_server


def test_default_semantic_to_canonical_publication_preview(verification_case,ollama_server):
    from core.input.preparation import prepare_pr_snapshot
    from tests.test_semantic_review import assessment
    provider,snapshot=verification_case()
    target=dict(repo='owner/repo',number=1,base_sha=snapshot.base_sha,head_sha=snapshot.head_sha)
    provider,snapshot,prep=prepare_pr_snapshot(provider.root,snapshot.base_sha,snapshot.head_sha,'',
        remote_inventory={'entries':[dict(path='app.py',previous_path='app.py',status='modified')],
                          'expected_count':1,'status':'complete','reasons':[]},remote_target=target)
    requests,state=ollama_server
    def respond(prompt):
        package=json.loads(prompt.split('\nPACKAGE\n')[1])
        if 'units' in package:
            rows=[]
            for unit in package['units']:
                row=assessment(unit['unit_id'],regression=True)
                row['hypothesis']=dict(symbol='size',trigger='items is None',expected=dict(kind='return_value',property='return',value='0'),suspected=dict(kind='raises',property='return',value='TypeError'))
                rows.append(row)
            return json.dumps({'assessments':rows})
        values={}
        for side,line,kind,value in [('base',3,'return_value','0'),('head',2,'raises','TypeError')]:
            span=next(s for s in package['source_spans'] if s['side']==side and s['start_line']==s['end_line']==line)
            values[side]=dict(kind=kind,property='return',value=value,span_id=span['span_id'])
        return json.dumps(dict(conclusion='violation_supported',reason='None guard removed',missing_evidence=[],**values))
    state['respond']=respond
    result=ReviewRuntime(rule_engine=lambda *a,**k:[]).run(SimpleNamespace(**target,repo_dir=str(provider.root),
        pr_base_sha=snapshot.base_sha,pr_head_sha=snapshot.head_sha,pr_review_snapshot=snapshot,pr_input_provider=provider,
        files_changed=['app.py'],full_diff=provider.diff(snapshot),source_preparation=prep,requirement_strategy='off'))
    assert len(requests)==2 and len(result.product_findings)==1
    assert result.agent_runs[0]['proof_runs'][0]['investigation']['publication']=='promoted'
    plan=build_publication_plan(result,full_diff=provider.diff(snapshot))
    assert plan.event=='COMMENT' and 'STATIC_CONFIRMED' in plan.comments[0]['body']
    assert result.policy_outcome.review_disposition=='NEEDS_REVIEW'
    assert result.product_findings[0].severity=='medium' and not result.finding_assessments[0]['blocking']
    assert result.finding_assessments[0]['hypothesis_id']==result.product_findings[0].hypothesis_id
    assert deliver_review(None,plan).status=='dry_run'


def test_unavailable_other_evidence_cannot_erase_authenticated_blocker(verification_case):
    from core.domain.finding_verification import disposition_for
    from core.domain.observations import SourceObservation,observation_id
    import hashlib
    result,diff=static_review(verification_case,prepared=True)
    good=result.finding_verifications[0]
    missing=SourceObservation(id=observation_id(good.snapshot_id,'head','app.py','','error'),snapshot_id=good.snapshot_id,
        revision_sha=result.target.head_sha,revision_side='head',path='app.py',status='error',text='',
        excerpt_sha256=hashlib.sha256(b'').hexdigest(),detail='controlled unavailable source')
    record=good.model_copy(update=dict(id='FV-other',candidate_id='C-other',verification_method='model',source_rule_id='',
        status='context_unavailable',verdict='unresolved',decision=None,observation_refs=(missing.id,),
        assessment=disposition_for('context_unavailable')))
    result.source_observations.append(missing);result.finding_verifications.append(record)
    result.health=ReviewHealth(status='failed')
    assert result.policy_outcome.review_disposition=='BLOCK'
    assert build_publication_plan(result,full_diff=diff).event=='REQUEST_CHANGES'


@pytest.mark.parametrize('before,after,classification,attribution',[
    (BROKEN,PROTECTED,'intentional_repair','INTENDED_CHANGE'),
    (BROKEN,BROKEN,'preexisting_failure','PRE_EXISTING'),
    (PROTECTED,PROTECTED,'preserved_expected','UNKNOWN'),
])
def test_actual_refuted_outcomes_are_attributed_and_nonblocking(verification_case,tmp_path,actual_boundary,before,after,classification,attribution):
    provider,snapshot,c,verifier,service,spec=setup_check(verification_case,tmp_path,actual_boundary,before=before,after=after)
    verifier.executable_verifier=service
    assert verifier.verify(c,None,[])=='DISPROVED'
    c.verify_status='disproved'
    record=verifier.records[-1]
    assert record.execution_check['classification']==classification
    f=ReviewFinding.from_candidate_and_comment(c,c.start_line,finding_id='F-1',candidate_id=c.candidate_id,verification_record=record)
    result=finding_assessment(f,record,verifier.observations.values())
    assert result['disposition']=='REFUTED' and result['attribution']==attribution
    assert not result['blocking']
    policy=evaluate_policy(health=ReviewHealth(status='completed'),coverage=ReviewCoverage(eligible=1,packed=1,inspected=1),
        findings=[f],unresolved=[],execution={},verification_records=[record],source_observations=verifier.observations.values())
    assert policy.review_disposition!='BLOCK'
    display=SimpleNamespace(_validate_contract_links=lambda:record.validate_current(verifier.observations),
        policy_outcome=policy,health=ReviewHealth(status='completed'),inspection=ReviewCoverage(eligible=1,packed=1,inspected=1),
        target=SimpleNamespace(comparison_base_sha='',base_sha=snapshot.base_sha,head_sha=snapshot.head_sha),
        schema_version='2.6',decision=policy.decision,approval_eligible=policy.approval_eligible,
        unresolved=[],agent_runs=[],finding_verifications=[record],source_observations=list(verifier.observations.values()),findings=[])
    report=render_review_report(display)
    assert classification in report and record.reason in report
    assert 'refuted/completed' in report and 'Opposing evidence: HEAD' in report


@pytest.mark.parametrize('records',[[None],{},['not a record']])
def test_malformed_stored_records_exit_inconclusive_not_block(tmp_path,records):
    from cli.main import app
    from typer.testing import CliRunner
    path=tmp_path/'invalid.json';path.write_text(json.dumps({'schema_version':'2.6','decision':'COMMENT','finding_verifications':records}))
    shown=CliRunner().invoke(app,['report',str(path)])
    assert shown.exit_code==3 and ('UNQUALIFIED' in shown.output or 'Unable to render' in shown.output)


@pytest.mark.parametrize('duplicate',[False,True])
def test_unrepresented_or_duplicate_supported_records_cannot_approve(duplicate):
    from tests.test_production_contract import result as source_result
    source=source_result();record=source.finding_verifications[0]
    records=[record,record] if duplicate else [record]
    outcome=evaluate_policy(health=ReviewHealth(status='completed'),coverage=ReviewCoverage(eligible=1,packed=1,inspected=1),
        findings=[],unresolved=[],execution={},verification_records=records,source_observations=source.source_observations)
    assert outcome.decision=='COMMENT' and not outcome.approval_eligible
    assert 'unresolved_hypotheses' in outcome.reasons


@pytest.mark.parametrize('case',['boundary','equivalent_refactoring'])
def test_changed_pure_code_policy_uses_authorized_observation_not_difference_alone(verification_case,tmp_path,actual_boundary,case):
    from tests.test_analytical_reliability import bind_requirement
    from core.review.behavioral_execution import BehavioralExecutor,ExpectationGrant
    from core.domain.finding_verification import Outcome
    if case=='boundary':
        before='def size(items):\n    return items <= 11\n';after=before.replace('<=','<')
        inputs='{"items":11}';expected='True';actual='False';line=2
        criterion='Accept values at most eleven';classification='introduced_failure';verdict='VERIFIED'
    else:
        before=PROTECTED;after=PROTECTED.replace('items is None','not (items is not None)')
        inputs='{"items":null}';expected='0';actual='TypeError';line=4
        criterion='None input returns zero';classification='preserved_expected';verdict='DISPROVED'
    assert before!=after  # An actual syntactic change, not an identical-source control.
    provider,snapshot=verification_case(before=before,after=after)
    c=candidate();c.severity='high';c.violating_condition='size(items='+('11' if case=='boundary' else 'None')+')'
    c.expected=expected;c.actual=actual;c.start_line=line;c.invariant=criterion;c.existing_code=after.splitlines()[line-1]
    verifier=SourceFindingVerifier(provider,snapshot,lambda _:pytest.fail('no model request'),ReviewBudget())
    c=bind_requirement(verifier,c,criterion)
    grant=ExpectationGrant('Scoped',verifier.evidence_view.intent.source.content_hash,'app.py','size',inputs,
        Outcome(kind='return_value',property='result',value=expected))
    service=BehavioralExecutor(actual_boundary,allowed_paths=('app.py',),artifact_root=tmp_path/'policy-checks',expectations=(grant,))
    verifier.executable_verifier=service
    assert verifier.verify(c,None,[])==verdict
    c.verify_status='verified' if verdict=='VERIFIED' else 'disproved'
    record=verifier.records[-1]
    assert record.execution_check['classification']==classification
    f=ReviewFinding.from_candidate_and_comment(c,line,finding_id='F-check',candidate_id=c.candidate_id,verification_record=record)
    assessment=finding_assessment(f,record,verifier.observations.values())
    assert assessment['blocking']==(case=='boundary')
    assert assessment['expectation_authority']=='explicit_requirement'
    assert assessment['requirement_refs']==['Scoped']


def test_duration_and_reconciled_cost_are_reported_once():
    result = ReviewResult(provenance={
        "budget": {"elapsed_seconds": 2.15, "provider_attempts": 1, "provider_successes": 1},
        "model_calls": [{"success": True, "retries": 0, "actual_cost_nano": 1400000}],
    })
    report = render_review_report(result)
    assert report.count("Review duration 2.15 s") == 1
    assert report.count("Recorded model cost $0.001400") == 1
    result.provenance["budget"]["provider_attempts"] = 2
    assert "Recorded model cost" not in render_review_report(result)
    result.provenance["model_calls"][0]["actual_cost_nano"] = None
    result.provenance["budget"]["provider_attempts"] = 1
    assert "Recorded model cost" not in render_review_report(result)
