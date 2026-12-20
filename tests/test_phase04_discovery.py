import pytest
from tests.test_input_snapshot import repository
from tests.test_source_finding_verifier import verification_case
from tests.test_requirement_investigator import requirement_case, decision_for
from core.intent.investigator import RequirementDecision,RequirementRun,validate_decision
from core.intent.observations import collect_observations


def test_missing_base_is_not_a_conclusive_assessment(requirement_case):
    provider,snapshot,intent=requirement_case
    observations,_=collect_observations(provider,snapshot,['app.py'])
    head=next(o for o in observations if o.revision_side=='head')
    run=RequirementRun(id='R',requirement=intent.items[0],observations=(head,))
    import json
    package={'observations':[o.model_dump(mode='json') for o in observations]}
    decision=RequirementDecision.model_validate(decision_for('\nPACKAGE\n'+json.dumps(package),'satisfied'))
    decision=decision.model_copy(update={'citations':tuple(c for c in decision.citations if c.observation_id==head.id)})
    with pytest.raises(ValueError,match='BASE|base'):
        validate_decision(decision,run)


def test_static_binding_fact_for_unchanged_caller(verification_case):
    provider,snapshot=verification_case(before='def label(item):\n    return item\ndef show():\n    return label("Ada")\n',after='def label(item, prefix):\n    return item\ndef show():\n    return label("Ada")\n')
    observations,_=collect_observations(provider,snapshot,['app.py'])
    from core.intelligence.call_binding import binding_facts
    from core.review.evidence_transport import EvidenceView
    facts=binding_facts(observations,snapshot.id,view=EvidenceView(provider,snapshot))
    assert any(f['side']=='head' and f.get('binding')=='incompatible' and f.get('missing')==['prefix'] for f in facts)
    assert any(f['side']=='base' and f.get('binding')=='compatible' for f in facts)


@pytest.mark.parametrize('before,after,base_result,head_result',[
 ('def target(x):\n    return x\ndef caller():\n    return target(1)\n','def target(x,y):\n    return x\ndef caller():\n    return target(1)\n','compatible','incompatible'),
 ('def target(x,y):\n    return x\ndef caller():\n    return target(1)\n','def target(x,y=0):\n    return x\ndef caller():\n    return target(1)\n','incompatible','compatible'),
 ('def target(x,*,flag):\n    return x\ndef caller():\n    return target(1,flag=False)\n','def target(x,*,flag):\n    return x\ndef caller():\n    return target(1,flag=False)\n','compatible','compatible'),
 ('def target(x,/):\n    return x\ndef caller():\n    return target(x=1)\n','def target(x):\n    return x\ndef caller():\n    return target(x=1)\n','incompatible','compatible'),
])
def test_static_binding_inverse_and_clean_controls(verification_case,before,after,base_result,head_result):
    from core.intelligence.call_binding import binding_facts
    from core.review.evidence_transport import EvidenceView
    provider,snapshot=verification_case(before=before,after=after)
    observations,_=collect_observations(provider,snapshot,['app.py'])
    facts=binding_facts(observations,snapshot.id,view=EvidenceView(provider,snapshot))
    assert next(f for f in facts if f['side']=='base')['binding']==base_result
    assert next(f for f in facts if f['side']=='head')['binding']==head_result
    assert all(f['revision_sha']==snapshot.revision(f['side']) for f in facts)


@pytest.mark.parametrize('body',[
 'def target(x):\n    return x\nfrom other import target\ndef caller():\n    return target(1)\n',
 'from other import target\ndef target(x):\n    return x\ndef caller():\n    return target(1)\n',
 '@decorate\ndef target(x):\n    return x\ndef caller():\n    return target(1)\n',
 'def target(x):\n    return x\ndef caller(target):\n    return target(1)\n',
 'def target(x):\n    return x\ndef caller():\n    return target(*items)\n',
 'def target(x):\n    return x\ndef caller():\n    return target(**items)\n',
 'def caller(obj):\n    return obj.target(1)\n',
])
def test_uncertain_targets_and_arguments_are_explicit(verification_case,body):
    from core.intelligence.call_binding import binding_facts
    from core.review.evidence_transport import EvidenceView
    provider,snapshot=verification_case(before=body,after=body)
    observations,_=collect_observations(provider,snapshot,['app.py'])
    facts=binding_facts(observations,snapshot.id,view=EvidenceView(provider,snapshot))
    assert facts and all(f.get('status')!='resolved' or f.get('binding')=='unsupported' for f in facts)


def test_cross_file_alias_and_unchanged_caller_uses_no_source_reads(repository):
    from core.intelligence.call_binding import binding_facts
    from core.review.evidence_transport import EvidenceView
    from core.input.snapshot import GitSnapshotProvider
    from tests.test_input_snapshot import git
    root,_=repository
    (root/'api.py').write_text('def target(x):\n    return x\n')
    (root/'client.py').write_text('from api import target as chosen\ndef caller():\n    return chosen(1)\n')
    git(root,'add','.');git(root,'commit','-m','before');base=git(root,'rev-parse','HEAD')
    (root/'api.py').write_text('def target(x,flag):\n    return x\n');git(root,'commit','-am','after')
    provider=GitSnapshotProvider(root);snapshot=provider.resolve(base)
    observations,_=collect_observations(provider,snapshot,['api.py','client.py'])
    view=EvidenceView(provider,snapshot)
    facts=binding_facts(observations,snapshot.id,view=view)
    head=next(f for f in facts if f['side']=='head' and f.get('status')=='resolved')
    assert head['callee_path']=='api.py' and head['missing']==['flag']
    # Facts use only supplied bodies. Reauthentication performs existing pinned Git reads.
    assert head['caller_sha256']==next(o.file_sha256 for o in observations if o.path=='client.py' and o.revision_side=='head')
    denied=binding_facts(observations,'0'*64,view=view)
    assert denied[0]['status']=='unavailable'
    limited=binding_facts(observations,snapshot.id,view=view,max_facts=0)
    assert limited[-1]['status']=='deferred'


def test_binding_facts_are_delivered_in_existing_discovery_packet(verification_case):
    from core.agent.bundle_agent import BundleAgent
    from core.agent.semantic import run_semantic
    from core.runtime.models import Bundle
    from core.review.evidence_transport import EvidenceView
    from types import SimpleNamespace
    import json
    provider,snapshot=verification_case(before='def target(x):\n    return x\ndef caller():\n    return target(1)\n',after='def target(x,y):\n    return x\ndef caller():\n    return target(1)\n')
    observations,_=collect_observations(provider,snapshot,['app.py']);view=EvidenceView(provider,snapshot)
    bundle=Bundle(id='B',paths=['app.py'],units=[{'id':'U','path':'app.py','kind':'source','excerpt':'signature changed','symbols':['target']}])
    tools=SimpleNamespace(source_observations={o.id:o for o in observations},snapshot=snapshot,evidence_view=view,supports_scoped_source=False)
    seen=[]
    def reply(prompt):
        p=json.loads(prompt.split('\nPACKAGE\n')[1]);seen.append(p)
        assert any(f.get('binding')=='incompatible' and f.get('missing')==['y'] for f in p['call_binding_facts'])
        return json.dumps({'assessments':[{'unit_id':'U','behavioral_delta':'required parameter added','contract':'caller compatibility',
            'contract_basis':'unknown','contract_reference':'unknown','outcome':'unassessed','evidence_refs':['U'],
            'missing_evidence':['caller reachability and expectation'],'hypothesis':None}]})
    result=run_semantic(BundleAgent(llm=reply,discovery_protocol='semantic'),bundle,tools)
    assert seen and not result.candidates


def test_complete_authenticated_window_reuses_bytes_without_changing_its_role(verification_case):
    from core.intelligence.call_binding import binding_facts
    from core.review.evidence_transport import EvidenceView
    from core.domain.observations import observation_id
    provider,snapshot=verification_case(before='def target(x):\n    return x\ndef caller():\n    return target(1)\n',after='def target(x,y):\n    return x\ndef caller():\n    return target(1)\n')
    observations,_=collect_observations(provider,snapshot,['app.py']);windows=[]
    for obs in observations:
        windows.append(obs.model_copy(update={'status':'truncated','scope':'window','id':observation_id(snapshot.id,obs.revision_side,obs.path,obs.text,'truncated',start_line=1,scope='window')}))
    view=EvidenceView(provider,snapshot)
    assert all(view.authenticate(o,['app.py']) for o in windows)
    read=provider.read
    def forbidden(*a,**k):raise AssertionError('already authenticated captures must be reused')
    provider.read=forbidden
    facts=binding_facts(windows,snapshot.id,view=view)
    assert any(f.get('binding')=='incompatible' for f in facts)
    assert all(o.status=='truncated' for o in windows)  # no proof-role upgrade
    provider.read=read


@pytest.mark.parametrize('definition',['def initialize(value=patch()):\n    return value\n','def initialize(value: patch()):\n    return value\n','def initialize()->patch():\n    return 1\n'])
def test_dynamic_definition_initialization_never_claims_static_identity(verification_case,definition):
    from core.intelligence.call_binding import binding_facts
    from core.review.evidence_transport import EvidenceView
    body='def target(x):\n    return x\n'+definition+'def caller():\n    return target(1)\n'
    provider,snapshot=verification_case(before=body,after=body);observations,_=collect_observations(provider,snapshot,['app.py'])
    assert not any(f.get('status')=='resolved' for f in binding_facts(observations,snapshot.id,view=EvidenceView(provider,snapshot)))


def test_requirement_investigation_receives_authenticated_binding_facts(verification_case):
    from core.intent.service import ReviewIntent,ScopedRequirement
    from core.intent.investigator import RequirementInvestigator
    from core.domain.review_contracts import IntentSource
    from core.review.budget import ReviewBudget
    from datetime import datetime,timezone
    import json,hashlib
    provider,snapshot=verification_case(before='def target(x):\n    return x\ndef caller():\n    return target(1)\n',after='def target(x,y):\n    return x\ndef caller():\n    return target(1)\n')
    req=ScopedRequirement(id='R1',description='Call compatibility',acceptance_criterion='Existing caller remains callable',paths=('app.py',))
    intent=ReviewIntent(source=IntentSource(id='task',kind='task',source_ref='selected',content_hash=hashlib.sha256(b'contract').hexdigest(),captured_at=datetime.now(timezone.utc),authority_level='authoritative',trusted_for=('R1',)),items=(req,))
    seen=[]
    def reply(stage,prompt):
        p=json.loads(prompt.split('\nPACKAGE\n')[1]);seen.append(p)
        assert any(f.get('binding')=='incompatible' for f in p['call_binding_facts'])
        return json.dumps({'requirement_id':'R1','outcome':'unresolved','rationale':'binding fact needs reachability/expectation analysis','checked_scope':'app.py','citations':[],'counterevidence':[],'missing_evidence':['input authority']})
    result=RequirementInvestigator(reply,ReviewBudget()).run(intent,provider,snapshot,['app.py'])
    assert seen and result[0].status=='unresolved' and result[0].candidate is None


@pytest.mark.parametrize('annotation',['*args: patch()','**kwargs: patch()'])
def test_variadic_annotation_effect_is_unsupported(verification_case,annotation):
    from core.intelligence.call_binding import binding_facts
    from core.review.evidence_transport import EvidenceView
    text='def target(x):\n    return x\ndef initialize('+annotation+'):\n    return None\ndef caller():\n    return target(1)\n'
    provider,snapshot=verification_case(before=text,after=text);observations,_=collect_observations(provider,snapshot,['app.py'])
    assert not any(f.get('status')=='resolved' for f in binding_facts(observations,snapshot.id,view=EvidenceView(provider,snapshot)))
