"""Generalized mechanical regressions, never fresh model-quality evidence."""
import json

import pytest

from core.review.budget import ReviewBudget
from core.runtime.models import Bundle
from core.verification.source_verifier import SourceFindingVerifier
from tests.test_input_snapshot import repository
from tests.test_source_finding_verifier import verification_case, response_for
from tests.test_pure_contract_verifier import (
    BEFORE, AFTER, CONTRACT, case_candidate, bind_authenticated_requirement,
)


@pytest.mark.parametrize('trigger,expected,actual', [
    ('len(text.encode("utf-8")) <= limit', 'len(text) <= limit', 'len(text.encode("utf-8")) <= limit'),
    ("permits(text='é', limit=999)", 'False', 'True'),
])
def test_eligible_unmapped_claim_cannot_fall_through_to_generic(verification_case, trigger, expected, actual):
    provider,snapshot=verification_case(before=AFTER,after=BEFORE)
    calls=[]
    def generic(prompt):
        calls.append(prompt)
        return json.dumps(response_for(prompt))
    verifier=SourceFindingVerifier(provider,snapshot,generic,ReviewBudget(),
        contract_complete=lambda _:pytest.fail('unmapped input must not be invented'))
    c=case_candidate();c.start_line=2;c.existing_code='    return len(text.encode("utf-8")) <= limit'
    c.violating_condition=trigger;c.expected=expected;c.actual=actual
    bundle=Bundle(id='B1',requirements=[{'id':'R1','acceptance_criterion':CONTRACT,'paths':['app.py']}])
    assert verifier.verify(bind_authenticated_requirement(verifier,c),bundle,[])=='UNCERTAIN'
    assert not calls
    assert verifier.records[-1].decision is None

from pathlib import Path
from copy import deepcopy
from core.domain.finding_verification import FindingClaim
from core.domain.observations import SourceObservation, SourceCitation
from core.verification.citation_catalog import build_catalog, materialize, selection_schema
from core.verification.source_verifier import candidate_fingerprint, validate_finding_decision
from tests.test_source_finding_verifier import candidate


ERRORS=json.loads((Path(__file__).parent/'fixtures/analytical_reliability/eleven-quote-mismatches.json').read_text())['fixtures']


def claim_of(c):
    from core.domain.finding_verification import CLAIM_FIELDS
    return FindingClaim(**{k:getattr(c,k) for k in CLAIM_FIELDS})


def selection(catalog, entry, *, verdict='supported', basis='none'):
    ref={'citation_id':entry['citation_id'],'relevance':'Exact claimed operation'}
    refs=[ref]
    if verdict=='supported' and entry['side']=='head':
        base=next((e for e in catalog['entries'] if e['side']=='base'),None)
        if base:refs.append({'citation_id':base['citation_id'],'relevance':'Historical applicable source'})
    return {'catalog_id':catalog['catalog_id'],'verdict':verdict,'checked_trigger':'items is None',
            'rationale':'Scripted mechanical response, not quality evidence','path_analysis':'Known source scope',
            'supporting_refs':refs if verdict=='supported' else [],
            'counter_refs':[ref] if verdict=='refuted' else [],'missing_evidence':[], 'refutation_basis':basis}


@pytest.mark.parametrize('row',ERRORS,ids=[f"{r['arm']}-{r['case']}-{r['wire']}-{i}" for i,r in enumerate(ERRORS)])
def test_eleven_saved_bad_quotes_remain_invalid_but_explicit_selection_materializes(row):
    obs=SourceObservation.model_validate(row['observation'])
    with pytest.raises(ValueError,match='quote does not match'):
        SourceCitation.model_validate(row['raw_citation']).validate_against({obs.id:obs})
    c=candidate();c.symbol='can_register' if 'can_register' in obs.text else 'size'
    claim=claim_of(c);catalog=build_catalog(claim,[obs],obs.snapshot_id,1)
    raw=row['raw_citation']
    entry=next(e for e in catalog['entries'] if (e['start_line'],e['end_line'])==(raw['start_line'],raw['end_line']))
    decision=materialize(selection(catalog,entry),claim,[obs],obs.snapshot_id,1)
    assert decision.supporting_citations[0].quote==entry['text']
    decision.supporting_citations[0].validate_against({obs.id:obs})
    # Materialization alone neither runs semantic checks nor promotes a finding.


def test_native_selection_reauthenticates_and_cold_replay_is_exact(verification_case):
    provider,snapshot=verification_case();c=candidate();seen=[]
    def complete(prompt):
        package=json.loads(prompt.split('\nPACKAGE\n')[1]);catalog=package['citation_catalog'];seen.append(catalog)
        entry=next(e for e in catalog['entries'] if e['side']=='head' and e['start_line']==2)
        answer=selection(catalog,entry)
        selection_schema(prompt).model_validate(answer)
        return json.dumps(answer)
    verifier=SourceFindingVerifier(provider,snapshot,complete,ReviewBudget())
    assert verifier.verify(c,None,[])=='VERIFIED'
    record=verifier.records[0];record.validate_current(verifier.observations)
    clone=type(record).model_validate_json(record.model_dump_json());clone.validate_current(verifier.observations)
    assert clone.decision.supporting_citations[0].quote=='    return len(items)'
    raw=json.loads(clone.attempts[-1].response);raw['catalog_id']='CAT-wrong'
    from core.domain.finding_verification import VerificationAttempt
    attempt=VerificationAttempt.capture('changed',json.dumps(raw),1,'verification:final',clone.attempts[-1].assessment)
    with pytest.raises(ValueError,match='catalog'):
        clone.model_copy(update={'attempts':(attempt,)}).validate_current(verifier.observations)


@pytest.mark.parametrize('mutation', ['unknown','side','catalog','claim','attempt','revision','range','ambiguous','irrelevant'])
def test_catalog_tampering_and_scope_never_repair_silently(verification_case,mutation):
    provider,snapshot=verification_case(after='def size(items):\n    return len(items)\ndef helper():\n    return 9\n')
    from core.intent.observations import collect_observations
    from core.review.evidence_transport import EvidenceView
    observations,_=collect_observations(provider,snapshot,['app.py'])
    claim=claim_of(candidate());catalog=build_catalog(claim,observations,snapshot.id,1)
    entry=next(e for e in catalog['entries'] if e['side']=='head' and e['start_line']==2)
    answer=selection(catalog,entry);attempt=1
    view=EvidenceView(provider,snapshot)
    if mutation=='unknown':answer['supporting_refs'][0]['citation_id']='CS-forged'
    if mutation=='side':answer['supporting_refs'][0]['side']='base'
    if mutation=='catalog':answer['catalog_id']='CAT-old'
    if mutation=='claim':claim=claim.model_copy(update={'claim':'different claim'})
    if mutation=='attempt':attempt=2
    if mutation=='revision':observations=tuple(o.model_copy(update={'revision_sha':'1'*40}) if o.revision_side=='head' else o for o in observations)
    if mutation=='range':observations=tuple(o.model_copy(update={'start_line':2,'end_line':o.end_line+1}) if o.revision_side=='head' else o for o in observations)
    if mutation=='ambiguous':observations=(*observations,observations[0])
    if mutation=='irrelevant':
        assert not any(e['side']=='head' and e['start_line']>=3 for e in catalog['entries'])
        answer['supporting_refs'][0]['citation_id']='CS-unrelated-helper'
    with pytest.raises(ValueError):
        materialize(answer,claim,observations,snapshot.id,attempt,authenticate=lambda o:view.authenticate(o,['app.py']))


def test_wrong_refuted_verdict_is_not_flipped_after_materialization(verification_case):
    provider,snapshot=verification_case()
    def complete(prompt):
        catalog=json.loads(prompt.split('\nPACKAGE\n')[1])['citation_catalog']
        entry=next(e for e in catalog['entries'] if e['side']=='head')
        return json.dumps(selection(catalog,entry,verdict='refuted',basis='head_guard'))
    verifier=SourceFindingVerifier(provider,snapshot,complete,ReviewBudget())
    assert verifier.verify(candidate(),None,[])=='UNCERTAIN'
    assert len(verifier.records[0].attempts)==2
    assert 'guard' in verifier.records[0].reason


@pytest.mark.parametrize('choice',['unknown','disagree','agree'])
def test_neutral_expected_outcome_is_separate_from_source_and_earlier_opinion(verification_case,choice):
    provider,snapshot=verification_case(before=BEFORE,after=AFTER)
    def challenge(prompt):
        options=json.loads(prompt.split('\nPACKAGE\n')[1])['options']
        key='unknown' if choice=='unknown' else next(k for k,v in options.items() if v==('False' if choice=='agree' else 'True'))
        return json.dumps({'selected':key,'reason':'Scripted independent requirement interpretation'})
    verifier=SourceFindingVerifier(provider,snapshot,lambda _:pytest.fail('no generic fallback'),ReviewBudget(),contract_complete=challenge)
    bundle=Bundle(id='B1',requirements=[{'id':'R1','acceptance_criterion':CONTRACT,'paths':['app.py']}])
    c=bind_authenticated_requirement(verifier,case_candidate())
    # Earlier model opinion is not used as authority or a veto.
    result=verifier.verify(c,bundle,['earlier model said fix_consistent'])
    assert result==('VERIFIED' if choice=='agree' else 'UNCERTAIN')
    record=verifier.records[-1];record.validate_current(verifier.observations)
    assert (record.contract_check is not None)==(choice=='agree')
    if choice=='agree':
        assert record.behavior.expected.value=='False' and record.behavior.actual.value=='True'


def test_mapping_statuses_and_effectful_sibling_noninterference(verification_case):
    from core.verification.pure_contract import qualify_transition
    before='def permits(text, limit):\n    print(text)\n    return False\ndef pure(x):\n    return x > 0\n'
    after=before.replace('x > 0','x >= 0')
    provider,snapshot=verification_case(before=before,after=after)
    c=case_candidate();bundle=Bundle(id='B1',requirements=[{'acceptance_criterion':CONTRACT,'paths':['app.py']}])
    from core.intent.observations import collect_observations
    observations,_=collect_observations(provider,snapshot,['app.py'])
    mapping=qualify_transition(c,bundle,provider,snapshot,observations)
    assert mapping.status=='ineligible'  # sibling differences confer no target eligibility


def test_no_optional_bundle_cannot_bypass_eligible_gate(verification_case):
    provider,snapshot=verification_case(before=AFTER,after=BEFORE)
    verifier=SourceFindingVerifier(provider,snapshot,lambda _:pytest.fail('no generic call'),ReviewBudget())
    c=case_candidate();c.existing_code='    return len(text.encode("utf-8")) <= limit'
    c.violating_condition='len(text.encode("utf-8")) <= limit';c.expected='old expression';c.actual='new expression'
    assert verifier.verify(bind_authenticated_requirement(verifier,c),None,[])=='UNCERTAIN'


@pytest.mark.parametrize('symbol',['size','missing'])
def test_ambiguous_or_missing_owner_does_not_broaden_to_whole_module(verification_case,symbol):
    provider,snapshot=verification_case(after='def size(items):\n    return len(items)\ndef size(items):\n    return len(items)\n')
    from core.intent.observations import collect_observations
    observations,_=collect_observations(provider,snapshot,['app.py'])
    c=candidate();c.symbol=symbol
    catalog=build_catalog(claim_of(c),observations,snapshot.id,1)
    assert not any(e['side']=='head' for e in catalog['entries'])


def test_current_generic_record_cannot_bypass_expectation_on_replay(verification_case):
    provider,snapshot=verification_case(before=BEFORE,after=AFTER)
    # Build a valid historical generic record, then challenge current replay.
    verifier=SourceFindingVerifier(provider,snapshot,lambda p:json.dumps(response_for(p)),ReviewBudget())
    c=case_candidate()
    assert verifier.verify(c,None,[])=='VERIFIED'  # no selected authoritative requirement
    record=verifier.records[-1]
    behavior=record.behavior.model_copy(update={'requirement_refs':('R1',)})
    with pytest.raises(ValueError,match='qualified expectation'):
        record.model_copy(update={'behavior':behavior}).validate_current(verifier.observations)
    old=record.model_copy(update={'behavior':behavior,'prompt_version':'finding-source-v6-integer-relations'})
    old.validate_current(verifier.observations)  # historical contracts not rewritten


def test_budget_exhaustion_never_falls_back_after_qualified_mapping(verification_case):
    provider,snapshot=verification_case(before=BEFORE,after=AFTER)
    verifier=SourceFindingVerifier(provider,snapshot,lambda _:pytest.fail('generic bypass'),ReviewBudget(max_model_calls=0),
        contract_complete=lambda _:pytest.fail('exhausted budget'))
    assert verifier.verify(bind_authenticated_requirement(verifier,case_candidate()),None,[])=='UNCERTAIN'
    assert verifier.records[-1].status=='budget_exhausted'


def bind_requirement(verifier,c,criterion,paths=('app.py',),rid='Scoped'):
    import hashlib
    from datetime import datetime,timezone
    from core.intent.service import ReviewIntent,ScopedRequirement
    from core.domain.review_contracts import IntentSource
    from core.review.evidence_transport import EvidenceView
    item=ScopedRequirement(id=rid,description=criterion,acceptance_criterion=criterion,paths=paths)
    source=IntentSource(id='bounded-intent',kind='task',source_ref='selected-mechanical-fixture',
        content_hash=hashlib.sha256(item.model_dump_json().encode()).hexdigest(),captured_at=datetime.now(timezone.utc),
        authority_level='authoritative',trusted_for=(rid,))
    view=EvidenceView(verifier.provider,verifier.snapshot,intent=ReviewIntent(source=source,items=(item,)))
    verifier.evidence_view=view;verifier._standalone_view=False
    c.evidence_context=view.context((c.file,),bundle_id=c.bundle_id,origin_id=c.hypothesis_id or c.source)
    return c


@pytest.mark.parametrize('required,inputs,expected_result',[
    ('True',(0,0),'VERIFIED'),  # genuine inclusive-boundary regression
    ('False',(0,0),'UNCERTAIN'),  # changed behavior is the intended strict-boundary repair
    ('True',(3,3),'VERIFIED'),  # explicit bounded invocation, not sampler coverage
])
def test_generalized_boundary_expectation_and_input_scope(verification_case,required,inputs,expected_result):
    provider,snapshot=verification_case(before='def admitted(x, bound):\n    return x <= bound\n',after='def admitted(x, bound):\n    return x < bound\n')
    from core.runtime.models import Candidate
    c=Candidate(bundle_id='B1',file='app.py',symbol='admitted',start_line=2,claim='Equality may be excluded',
        invariant='Acceptance uses the specified boundary convention',violating_condition=f'admitted(x={inputs[0]}, bound={inputs[1]})',
        expected='True',actual='False',existing_code='    return x < bound',execution_path=['admitted'])
    def challenge(prompt):
        package=json.loads(prompt.split('\nPACKAGE\n')[1]);assert package['inputs']=={'x':inputs[0],'bound':inputs[1]}
        return json.dumps({'selected':next(k for k,v in package['options'].items() if v==required),'reason':'Scripted scoped boundary interpretation'})
    verifier=SourceFindingVerifier(provider,snapshot,lambda _:pytest.fail('no generic override'),ReviewBudget(),contract_complete=challenge)
    assert verifier.verify(bind_requirement(verifier,c,c.invariant),None,[])==expected_result
    verifier.records[-1].validate_current(verifier.observations)


def test_foreign_requirement_scope_does_not_qualify_or_veto(verification_case):
    provider,snapshot=verification_case(before=BEFORE,after=AFTER)
    calls=[]
    def generic(prompt):calls.append(prompt);return json.dumps(response_for(prompt))
    verifier=SourceFindingVerifier(provider,snapshot,generic,ReviewBudget(),contract_complete=lambda _:pytest.fail('foreign requirement'))
    c=bind_requirement(verifier,case_candidate(),CONTRACT,paths=('elsewhere.py',))
    assert verifier.verify(c,None,[])=='VERIFIED'  # generic source support, NOT bounded expectation qualification
    assert len(calls)==1 and verifier.records[-1].contract_check is None
    assert verifier.records[-1].behavior.expectation_authority=='unknown'


def test_repair_attempt_has_new_catalog_and_shared_admissions(verification_case):
    provider,snapshot=verification_case();catalogs=[]
    def complete(prompt):
        catalog=json.loads(prompt.split('\nPACKAGE\n')[1])['citation_catalog'];catalogs.append(catalog['catalog_id'])
        entry=next(e for e in catalog['entries'] if e['side']=='head' and e['start_line']==2)
        answer=selection(catalog,entry)
        if len(catalogs)==1:answer['supporting_refs'][0]['citation_id']='CS-invalid'
        return json.dumps(answer)
    budget=ReviewBudget();verifier=SourceFindingVerifier(provider,snapshot,complete,budget)
    assert verifier.verify(candidate(),None,[])=='VERIFIED'
    assert len(catalogs)==2 and catalogs[0]!=catalogs[1] and budget.calls==2
    verifier.records[-1].validate_current(verifier.observations)


def test_exact_historical_false_blocker_preserved_but_current_guard_prevents_it(verification_case):
    saved=json.loads((Path(__file__).parent/'fixtures/analytical_reliability/c05-saved-record.json').read_text())
    from core.domain.finding_verification import FindingVerificationRecord
    old=FindingVerificationRecord.model_validate(saved['verification'])
    observations={o['id']:SourceObservation.model_validate(o) for o in saved['observations']}
    old.validate_current(observations)  # accepted historical error is not rewritten
    assert old.verdict=='supported' and old.contract_check is None
    by_side={o.revision_side:o for o in observations.values()}
    provider,snapshot=verification_case(before=by_side['base'].text+'\n',after=by_side['head'].text+'\n')
    assert provider.read(snapshot,'app.py','head').content_sha256==by_side['head'].file_sha256
    from core.runtime.models import Candidate
    c=Candidate(bundle_id='B1',start_line=3,**old.claim.model_dump(mode='json'))
    verifier=SourceFindingVerifier(provider,snapshot,lambda _:pytest.fail('historical wrong answer is NOT reused for changed request'),ReviewBudget(),
        contract_complete=lambda _:pytest.fail('unbound expression is not a concrete invocation'))
    c=bind_requirement(verifier,c,c.invariant,rid='R1')
    assert verifier.verify(c,None,[])=='UNCERTAIN'
    assert not verifier.records[-1].attempts and verifier.records[-1].decision is None


def test_catalog_binds_request_evidence_scope_and_hints(verification_case):
    provider,snapshot=verification_case()
    from core.intent.observations import collect_observations
    from core.review.evidence_transport import EvidenceView
    observations,_=collect_observations(provider,snapshot,['app.py'])
    claim=claim_of(candidate());view=EvidenceView(provider,snapshot)
    context=view.context(('app.py',),bundle_id='B1',origin_id='origin-A')
    foreign=view.context(('app.py',),bundle_id='B1',origin_id='origin-B')
    catalog=build_catalog(claim,observations,snapshot.id,1,request_context=context,hints=('same',))
    entry=next(e for e in catalog['entries'] if e['side']=='head')
    answer=selection(catalog,entry)
    for changed_context,changed_hints in ((foreign,('same',)),(context,('different',))):
        with pytest.raises(ValueError,match='catalog'):
            materialize(answer,claim,observations,snapshot.id,1,request_context=changed_context,hints=changed_hints)


def test_current_partial_scope_cannot_drop_expectation_obligation(verification_case):
    from core.verification.pure_contract import validate_current_expectation
    from core.intent.service import ScopedRequirement
    provider,snapshot=verification_case(before=BEFORE,after=AFTER)
    verifier=SourceFindingVerifier(provider,snapshot,lambda p:json.dumps(response_for(p)),ReviewBudget())
    c=case_candidate();assert verifier.verify(c,None,[])=='VERIFIED'
    record=verifier.records[-1]
    requirement=ScopedRequirement(id='R1',description=CONTRACT,acceptance_criterion=CONTRACT,paths=('app.py',))
    with pytest.raises(ValueError,match='complete source'):
        validate_current_expectation(record,{},[requirement])
    # Omitting behavior refs cannot bypass canonical requirements supplied by ReviewResult.
    with pytest.raises(ValueError,match='qualified expectation'):
        validate_current_expectation(record,verifier.observations,[requirement])
