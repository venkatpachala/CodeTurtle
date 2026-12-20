import json
import pytest
from core.review.budget import ReviewBudget
from core.runtime.models import Bundle
from core.verification.source_verifier import SourceFindingVerifier
from tests.test_input_snapshot import repository
from tests.test_source_finding_verifier import verification_case, candidate
from tests.test_analytical_reliability import selection, bind_requirement


def test_backend_identity_needs_no_redundant_side(verification_case):
    provider,snapshot=verification_case()
    def complete(prompt):
        cat=json.loads(prompt.split('\nPACKAGE\n')[1])['citation_catalog']
        entry=next(e for e in cat['entries'] if e['side']=='head' and e['start_line']==2)
        answer=selection(cat,entry);answer['supporting_refs'][0].pop('side',None)
        return json.dumps(answer)
    verifier=SourceFindingVerifier(provider,snapshot,complete,ReviewBudget())
    assert verifier.verify(candidate(),None,[])=='VERIFIED'
    verifier.records[-1].validate_current(verifier.observations)


@pytest.mark.parametrize('bound',[18,37,-9])
def test_explicit_positional_boundary_invocation_not_limited_to_samples(verification_case,bound):
    from core.runtime.models import Candidate
    base=f'def allowed(age):\n    return age >= {bound}\n'
    head=f'def allowed(age):\n    return age > {bound}\n'
    provider,snapshot=verification_case(before=base,after=head)
    c=Candidate(bundle_id='B',file='app.py',symbol='allowed',start_line=2,claim='Equality excluded',
        invariant='Equality at the lower boundary is accepted',violating_condition=f'allowed({bound})',
        expected='True',actual='False',existing_code=f'return age > {bound}',execution_path=['allowed'])
    def challenge(prompt):
        p=json.loads(prompt.split('\nPACKAGE\n')[1]);return json.dumps({'selected':next(k for k,v in p['options'].items() if v=='True'),'reason':'Inclusive requirement'})
    verifier=SourceFindingVerifier(provider,snapshot,lambda _:pytest.fail('no generic bypass'),ReviewBudget(),contract_complete=challenge)
    assert verifier.verify(bind_requirement(verifier,c,c.invariant),None,[])=='VERIFIED'
    verifier.records[-1].validate_current(verifier.observations)


@pytest.mark.parametrize('trigger',['allowed(*[18])','allowed(age=18,other=0)','allowed(18,age=18)','allowed(value)','allowed((1,2))'])
def test_unsupported_invocations_cannot_bypass_qualification(verification_case,trigger):
    from core.runtime.models import Candidate
    provider,snapshot=verification_case(before='def allowed(age):\n    return age >= 18\n',after='def allowed(age):\n    return age > 18\n')
    c=Candidate(bundle_id='B',file='app.py',symbol='allowed',start_line=2,claim='boundary',invariant='inclusive',
        violating_condition=trigger,expected='True',actual='False',existing_code='return age > 18',execution_path=['allowed'])
    verifier=SourceFindingVerifier(provider,snapshot,lambda _:pytest.fail('no generic bypass'),ReviewBudget(),contract_complete=lambda _:pytest.fail('no invented inputs'))
    assert verifier.verify(bind_requirement(verifier,c,c.invariant),None,[])=='UNCERTAIN'


def test_materialized_identity_still_rejects_incompatible_refutation(verification_case):
    provider,snapshot=verification_case()
    def complete(prompt):
        cat=json.loads(prompt.split('\nPACKAGE\n')[1])['citation_catalog']
        entry=next(e for e in cat['entries'] if e['side']=='base')
        return json.dumps(selection(cat,entry,verdict='refuted',basis='head_guard'))
    verifier=SourceFindingVerifier(provider,snapshot,complete,ReviewBudget())
    assert verifier.verify(candidate(),None,[])=='UNCERTAIN'
    assert verifier.records[-1].decision is None


def test_current_replay_requires_applicable_base_support(verification_case):
    from core.domain.finding_verification import VerificationAttempt
    provider,snapshot=verification_case()
    def complete(prompt):
        cat=json.loads(prompt.split('\nPACKAGE\n')[1])['citation_catalog']
        entry=next(e for e in cat['entries'] if e['side']=='head' and e['start_line']==2)
        return json.dumps(selection(cat,entry))
    verifier=SourceFindingVerifier(provider,snapshot,complete,ReviewBudget())
    assert verifier.verify(candidate(),None,[])=='VERIFIED'
    record=verifier.records[-1];doc=json.loads(record.attempts[-1].response)
    doc['supporting_refs']=doc['supporting_refs'][:1]
    attempt=VerificationAttempt.capture('same request',json.dumps(doc),1,'verification:final',record.attempts[-1].assessment)
    decision=record.decision.model_copy(update={'supporting_citations':record.decision.supporting_citations[:1]})
    with pytest.raises(ValueError,match='base operation evidence'):
        record.model_copy(update={'decision':decision,'attempts':(attempt,)}).validate_current(verifier.observations)


def test_head_only_available_source_is_not_complete_comparison(verification_case):
    from core.intent.observations import collect_observations
    from core.domain.finding_verification import FindingDecision
    from core.domain.observations import SourceCitation
    from core.verification.source_verifier import validate_finding_decision
    provider,snapshot=verification_case();observations,_=collect_observations(provider,snapshot,['app.py'])
    head=next(o for o in observations if o.revision_side=='head')
    decision=FindingDecision(verdict='supported',checked_trigger='items is None',rationale='scope',path_analysis='scope',
        supporting_citations=(SourceCitation(observation_id=head.id,start_line=1,end_line=2,quote=head.text),),counter_citations=(),missing_evidence=())
    with pytest.raises(ValueError,match='base'):
        validate_finding_decision(decision,candidate(),{head.id:head},(),require_comparison=True)


def test_cached_snapshot_authentication_does_not_repeat_source_reads(verification_case):
    from core.review.evidence_transport import EvidenceView
    from core.intent.observations import collect_observations
    provider,snapshot=verification_case();observations,_=collect_observations(provider,snapshot,['app.py'])
    view=EvidenceView(provider,snapshot);obs=observations[0];calls=[];read=provider.read
    def counted(*a,**k):calls.append(a);return read(*a,**k)
    provider.read=counted
    assert view.authenticate(obs,['app.py']);first=len(calls)
    assert first==1 and view.authenticate(obs,['app.py']) and len(calls)==first
    assert not view.authenticate(obs,[])
    assert not view.authenticate(obs.model_copy(update={'revision_sha':'0'*40}),['app.py'])


def test_legacy_v7_catalog_retains_side_checks(verification_case):
    from core.intent.observations import collect_observations
    from core.verification.citation_catalog import build_catalog,materialize,LEGACY_PROTOCOL
    from tests.test_analytical_reliability import claim_of
    provider,snapshot=verification_case();observations,_=collect_observations(provider,snapshot,['app.py']);claim=claim_of(candidate())
    cat=build_catalog(claim,observations,snapshot.id,1,protocol=LEGACY_PROTOCOL)
    entry=next(e for e in cat['entries'] if e['side']=='head');doc=selection(cat,entry)
    for ref in doc['supporting_refs']:ref['side']=next(e['side'] for e in cat['entries'] if e['citation_id']==ref['citation_id'])
    materialize(doc,claim,observations,snapshot.id,1,protocol=LEGACY_PROTOCOL)
    doc['supporting_refs'][0]['side']='base'
    with pytest.raises(ValueError,match='side'):
        materialize(doc,claim,observations,snapshot.id,1,protocol=LEGACY_PROTOCOL)


def test_forged_excerpt_cannot_enter_authentication_cache(verification_case):
    from core.intent.observations import collect_observations
    from core.review.evidence_transport import EvidenceView
    provider,snapshot=verification_case();observations,_=collect_observations(provider,snapshot,['app.py'])
    view=EvidenceView(provider,snapshot);obs=observations[0]
    assert not view.authenticate(obs.model_copy(update={'excerpt_sha256':'0'*64}),['app.py'])
    assert not view.complete_capture(obs.model_copy(update={'excerpt_sha256':'0'*64}),['app.py'])
    assert view.authenticate(obs,['app.py'])


def test_header_alone_does_not_cover_removed_behavior(verification_case):
    from core.domain.finding_verification import FindingDecision
    from core.domain.observations import SourceCitation
    from core.intent.observations import collect_observations
    from core.verification.source_verifier import validate_finding_decision
    provider,snapshot=verification_case();observations,_=collect_observations(provider,snapshot,['app.py'])
    pair={o.revision_side:o for o in observations}
    decision=FindingDecision(verdict='supported',checked_trigger='items is None',rationale='scope',path_analysis='scope',
        supporting_citations=(SourceCitation(observation_id=pair['head'].id,start_line=2,end_line=2,quote='    return len(items)'),
                              SourceCitation(observation_id=pair['base'].id,start_line=1,end_line=1,quote='def size(items):')),
        counter_citations=(),missing_evidence=())
    with pytest.raises(ValueError,match='base operation'):
        validate_finding_decision(decision,candidate(),{o.id:o for o in observations},(),require_comparison=True)
