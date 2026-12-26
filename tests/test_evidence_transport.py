"""Evidence transport authenticates records; it does not prove model conclusions."""
import hashlib
import json
from dataclasses import replace

import pytest

from tests.test_gateway_http import ollama_server
from tests.test_requirement_investigator import requirement_case
from tests.test_input_snapshot import repository
from tests.test_source_finding_verifier import verification_case
from core.intent.observations import collect_observations


def test_transport_reauthenticates_exact_source_and_reports_foreign_refs(verification_case):
    from core.domain.finding_verification import EvidenceContext, SourceReference
    from core.review.evidence_transport import EvidenceView, resolve_evidence_context
    provider, snapshot = verification_case()
    observations, _ = collect_observations(provider, snapshot, ('app.py',))
    # Use the fixture's actual captured path, including explicit absence.
    view = EvidenceView(provider, snapshot, observations=observations)
    context = view.context(('app.py',), bundle_id='bundle', origin_id='lead', observations=observations)
    result = resolve_evidence_context(context, view, paths=('app.py',))
    assert result.complete
    assert len(result.observations) == len(observations)
    forged = context.model_copy(update={'snapshot_id': '0' * 64})
    assert not resolve_evidence_context(forged, view, paths=('app.py',)).complete


def test_context_is_immutable_and_rejects_cross_snapshot_children():
    from core.domain.finding_verification import EvidenceContext, OriginReference
    origin = OriginReference(snapshot_id='a'*64, bundle_id='bundle', origin_id='H-001', kind='hypothesis')
    with pytest.raises(ValueError):
        EvidenceContext(snapshot_id='b'*64, origins=(origin,))
    context = EvidenceContext(snapshot_id='a'*64, origins=(origin,))
    with pytest.raises(ValueError):
        context.origins = ()
    assert json.loads(context.model_dump_json())['origins'][0]['origin_id'] == 'H-001'


@pytest.mark.parametrize('tamper', ['hash', 'id', 'side', 'range', 'scope', 'text'])
def test_source_authentication_rejects_forged_metadata(verification_case, tamper):
    from core.review.evidence_transport import EvidenceView
    provider, snapshot = verification_case()
    observations, _ = collect_observations(provider, snapshot, ('app.py',))
    obs = next(o for o in observations if o.revision_side == 'head')
    updates = {
        'hash': {'file_sha256': '0'*64}, 'id': {'id': 'OBS-forged'},
        'side': {'revision_side': 'base'}, 'range': {'start_line': 2},
        'scope': {'scope': 'python_function', 'scope_symbol': 'unrelated'},
        'text': {'text': 'invented', 'excerpt_sha256': hashlib.sha256(b'invented').hexdigest()},
    }
    assert EvidenceView(provider, snapshot).authenticate(obs, ('app.py',))
    assert not EvidenceView(provider, snapshot).authenticate(obs.model_copy(update=updates[tamper]), ('app.py',))


def intent_for(tmp_path, *, paths=('app.py',), context_paths=()):
    from core.intent.service import load_intent
    path = tmp_path / 'requirements.json'
    path.write_text(json.dumps({'requirements': [dict(id='contract', description='Call remains usable',
        acceptance_criterion='A valid invocation preserves its documented return contract.',
        paths=list(paths), context_paths=list(context_paths))]}))
    return load_intent(path)


@pytest.mark.parametrize('tamper', ['foreign_hash', 'contextual', 'membership', 'context_only', 'foreign_id'])
def test_requirement_authority_is_separate_from_applicability(verification_case, tmp_path, tamper):
    from core.review.evidence_transport import EvidenceView, resolve_evidence_context
    provider, snapshot = verification_case()
    intent = intent_for(tmp_path)
    view = EvidenceView(provider, snapshot, intent=intent, observations=collect_observations(provider, snapshot, ('app.py',))[0])
    context = view.context(('app.py',), bundle_id='bundle', origin_id='lead')
    assert resolve_evidence_context(context, view, paths=('app.py',), candidate_path='app.py').complete
    source = intent.source
    if tamper == 'contextual': source = source.model_copy(update={'authority_level':'contextual'})
    if tamper == 'membership': source = source.model_copy(update={'trusted_for':()})
    if tamper == 'foreign_hash': source = source.model_copy(update={'content_hash':'0'*64})
    if tamper == 'foreign_id': source = source.model_copy(update={'id':'foreign'})
    if tamper == 'context_only':
        intent = intent.model_copy(update={'items':(intent.items[0].model_copy(update={'paths':('other.py',), 'context_paths':('app.py',)}),)})
    view.intent = intent.model_copy(update={'source':source})
    result = resolve_evidence_context(context, view, paths=('app.py','other.py'), candidate_path='app.py')
    assert not result.complete
    assert not result.packet()['original_requirements']


def test_context_budget_includes_exact_serialized_provenance(verification_case, tmp_path):
    from core.review.evidence_transport import EvidenceView, resolve_evidence_context
    provider, snapshot = verification_case()
    view = EvidenceView(provider, snapshot, intent=intent_for(tmp_path), observations=collect_observations(provider, snapshot, ('app.py',))[0])
    context = view.context(('app.py',), bundle_id='bundle', origin_id='lead')
    packet = resolve_evidence_context(context, view, paths=('app.py',))
    size = len(packet.packet_json)
    assert resolve_evidence_context(context, view, paths=('app.py',), max_chars=size).complete
    overflow = resolve_evidence_context(context, view, paths=('app.py',), max_chars=size-1)
    assert not overflow.complete
    assert 'omitted_packet_sha256' in overflow.packet()
    assert 'original_requirements' not in overflow.packet()


@pytest.mark.parametrize('name,args,before,after', [
    ('width', 'value', 'len(value)', 'len(value.encode())'),
    ('permit', 'years, limit', 'years >= limit', 'years > limit'),
    ('slice_it', 'items, count', 'items[:count]', 'items[:count-1]'),
])
def test_generalized_facts_recompute_and_do_not_authorize_expectations(verification_case, name, args, before, after):
    from core.intelligence.behavior import build_behavior_context
    from core.review.evidence_transport import EvidenceView, resolve_evidence_context
    provider, snapshot = verification_case(before=f'def {name}({args}):\n    return {before}\n',
        after=f'def {name}({args}):\n    return {after}\n')
    groups = build_behavior_context(provider, snapshot, ['app.py'])
    assert groups
    view = EvidenceView(provider, snapshot, observations=collect_observations(provider, snapshot, ('app.py',))[0])
    context = view.context(('app.py',), bundle_id='bundle', origin_id='lead', facts=groups)
    result = resolve_evidence_context(context, view, paths=('app.py',))
    assert result.complete and result.packet()['bounded_calculations']
    assert not result.packet()['original_requirements']
    ref = context.facts[0].model_copy(update={'fact_sha256':'0'*64})
    assert not resolve_evidence_context(context.model_copy(update={'facts':(ref,)}), view, paths=('app.py',)).complete


def test_multiple_origins_survive_serialization_without_collisions():
    from core.domain.finding_verification import EvidenceContext, OriginReference
    from core.review.evidence_transport import merge_contexts
    from core.runtime.models import Candidate
    a = EvidenceContext(snapshot_id='a'*64, origins=(OriginReference(snapshot_id='a'*64,
        bundle_id='one', origin_id='H-001', kind='hypothesis'),))
    b = EvidenceContext(snapshot_id='a'*64, origins=(OriginReference(snapshot_id='a'*64,
        bundle_id='two', origin_id='H-001', kind='hypothesis'),))
    combined = merge_contexts(a, b, a)
    assert len(combined.origins) == 2
    c = Candidate(bundle_id='one', file='app.py', evidence_context=combined)
    assert Candidate(**json.loads(json.dumps(c.to_dict()))).evidence_context == combined


def test_cold_view_reauthenticates_persisted_observations(verification_case):
    from core.review.evidence_transport import EvidenceView, resolve_evidence_context
    provider, snapshot = verification_case()
    observations, _ = collect_observations(provider, snapshot, ('app.py',))
    view = EvidenceView(provider, snapshot, observations=observations)
    context = view.context(('app.py',), bundle_id='bundle', origin_id='lead', observations=observations)
    first = resolve_evidence_context(context, view, paths=('app.py',))
    persisted = json.loads(json.dumps([o.model_dump(mode='json') for o in observations]))
    del view, observations
    cold = EvidenceView(provider, snapshot, observations=persisted)
    cold.origins.update(context.origins)
    assert resolve_evidence_context(context, cold, paths=('app.py',)).packet_json == first.packet_json
    cold.observations.clear()
    assert not resolve_evidence_context(context, cold, paths=('app.py',)).complete


@pytest.mark.parametrize('drop', ['one', 'all'])
def test_applicable_original_criteria_cannot_disappear(verification_case, tmp_path, drop):
    from core.review.evidence_transport import EvidenceView, resolve_evidence_context
    provider, snapshot = verification_case()
    intent = intent_for(tmp_path)
    other = intent.items[0].model_copy(update={'id':'opposing', 'acceptance_criterion':'An alternative original criterion must remain available.'})
    intent = intent.model_copy(update={'items':(*intent.items, other), 'source':intent.source.model_copy(update={'trusted_for':('contract','opposing')})})
    view = EvidenceView(provider, snapshot, intent=intent, observations=collect_observations(provider,snapshot,('app.py',))[0])
    context = view.context(('app.py',), bundle_id='bundle', origin_id='lead')
    assert len(resolve_evidence_context(context,view,paths=('app.py',)).packet()['original_requirements']) == 2
    context = context.model_copy(update={'requirements':context.requirements[:1] if drop == 'one' else ()})
    assert not resolve_evidence_context(context,view,paths=('app.py',)).complete


def test_omitted_required_path_is_an_explicit_gap(verification_case):
    from core.review.evidence_transport import EvidenceView, resolve_evidence_context
    provider, snapshot = verification_case()
    view = EvidenceView(provider,snapshot,observations=collect_observations(provider,snapshot,('app.py',))[0])
    context = view.context(('app.py','uncollected.py'),bundle_id='bundle',origin_id='lead')
    result = resolve_evidence_context(context,view,paths=('app.py','uncollected.py'))
    assert not result.complete
    assert any(g.reference == 'head:uncollected.py' for g in result.gaps)


@pytest.mark.parametrize('tamper', [None, 'missing', 'forged'])
def test_actual_cold_checkpoint_reconstruction_uses_persisted_producers(verification_case,tmp_path,tamper):
    from core.review.evidence_transport import EvidenceView, resolve_evidence_context
    from core.review.checkpoints import BundleCheckpoints
    from core.runtime.models import Candidate, Bundle
    provider,snapshot=verification_case()
    observations,_=collect_observations(provider,snapshot,('app.py',))
    view=EvidenceView(provider,snapshot,observations=observations)
    context=view.context(('app.py',),bundle_id='bundle',origin_id='H-001',observations=observations)
    c=Candidate(bundle_id='bundle',file='app.py',hypothesis_id='H-001',evidence_context=context)
    record={'status':'VALID_CANDIDATES','source_observations':[o.model_dump(mode='json') for o in observations],
        'hypotheses':[{'id':'H-001','file':'app.py','evidence_context':context.model_dump(mode='json')}]}
    store=BundleCheckpoints(tmp_path/'checkpoints',{'snapshot':snapshot.model_dump(mode='json')})
    bundle=Bundle(id='bundle',paths=['app.py'])
    before=resolve_evidence_context(context,view,paths=('app.py',)).packet_json
    if tamper=='missing':record['source_observations']=[]
    if tamper=='forged':record['source_observations'][0]['file_sha256']='0'*64
    store.save(bundle,[c],record)
    del c,context,view,observations,record,store
    loaded=BundleCheckpoints(tmp_path/'checkpoints',{'snapshot':snapshot.model_dump(mode='json')}).load(bundle)
    assert loaded is not None  # The checksum is valid even for the malicious envelope.
    cold=EvidenceView(provider,snapshot)
    if tamper:
        with pytest.raises(ValueError):cold.restore_record(loaded[1],bundle_id=bundle.id,paths=('app.py',))
    else:
        cold.restore_record(loaded[1],bundle_id=bundle.id,paths=('app.py',))
        assert resolve_evidence_context(loaded[0][0].evidence_context,cold,paths=('app.py',)).packet_json == before


@pytest.mark.parametrize('before,after,status', [
    ('def adjust(value):\n    return value + 1\n','def adjust(value):\n    return value + 1\n','no_sampled_difference'),
    ('def adjust(value=1):\n    return value\n','def adjust(value=2):\n    return value\n','unsupported'),
    ('from external import call\ndef adjust(value):\n    return call(value)\n','def adjust(*values):\n    return values\n','unsupported'),
    ('def adjust(value):\n    return unknown(value)\n','def adjust(value):\n    return other(value)\n','unsupported'),
])
def test_supported_controls_and_dynamic_behavior_have_truthful_status(verification_case,before,after,status):
    from core.intelligence.behavior import analyze_behavior_context
    provider,snapshot=verification_case(before=before,after=after)
    assert analyze_behavior_context(provider,snapshot,['app.py'])[0]['status']==status
    assert analyze_behavior_context(provider,snapshot,['missing.py'])[0]['status']=='unavailable'


@pytest.mark.parametrize('layout,alias', [('pkg/client.py','invoke'),('nested/ui/entry.py','delegate')])
def test_cross_file_import_aliases_are_transported_as_source_not_call_target_proof(repository,tmp_path,layout,alias):
    from tests.test_input_snapshot import git
    from core.input.snapshot import GitSnapshotProvider
    from core.review.evidence_transport import EvidenceView, resolve_evidence_context
    root,_=repository
    source=root/layout;source.parent.mkdir(parents=True,exist_ok=True)
    source.write_text(f'from api import greet as {alias}\ndef entry():\n    return {alias}("Ada")\n')
    (root/'api.py').write_text('def greet(name):\n    return name\n')
    git(root,'add',layout,'api.py');git(root,'commit','-m','base')
    base=git(root,'rev-parse','HEAD')
    (root/'api.py').write_text('def greet(name, mode):\n    return name\n')
    git(root,'add','api.py');git(root,'commit','-m','head')
    provider=GitSnapshotProvider(root);snapshot=provider.resolve(base)
    intent=intent_for(tmp_path,paths=('api.py',),context_paths=(layout,))
    observations,gaps=collect_observations(provider,snapshot,('api.py',layout))
    assert not gaps
    view=EvidenceView(provider,snapshot,intent=intent,observations=observations)
    context=view.context(('api.py',layout),requirement_paths=('api.py',),bundle_id='bundle',origin_id='lead',observations=observations)
    result=resolve_evidence_context(context,view,paths=('api.py',layout),candidate_path='api.py')
    assert result.complete
    assert any(f'import greet as {alias}' in o.text for o in result.observations)
    assert result.packet()['original_requirements'][0]['requirement']['context_paths']==[layout]
    assert 'call_target' not in result.packet()


@pytest.mark.parametrize('tamper',['missing_context','missing_requirement','foreign_snapshot','unknown_origin','forged_origin_id','forged_origin_kind','foreign_source','missing_required_path'])
def test_schema26_promotion_rejects_missing_or_forged_transport(requirement_case,tamper):
    from tests.test_requirement_first_runtime import run_case
    from core.runtime.models import ReviewResult
    raw=run_case(requirement_case).to_dict()
    context=raw['finding_verifications'][0]['evidence_context']
    if tamper=='missing_context':raw['finding_verifications'][0]['evidence_context']=None
    if tamper=='missing_requirement':context['requirements']=[]
    if tamper=='foreign_snapshot':context['snapshot_id']='0'*64
    if tamper=='unknown_origin':context['origins']=[]
    if tamper=='forged_origin_id':context['origins'][0]['origin_id']='forged'
    if tamper=='forged_origin_kind':context['origins'][0]['kind']='hypothesis'
    if tamper=='foreign_source':context['sources'][0]['observation_id']='OBS-foreign'
    if tamper=='missing_required_path':context['required_paths'].append('uncaptured.py')
    with pytest.raises(ValueError):ReviewResult.from_dict(raw)


def test_replacement_decoding_does_not_register_canonical_source(repository):
    from tests.test_input_snapshot import git
    from core.input.snapshot import GitSnapshotProvider
    from core.input.tools import SnapshotBundleTools
    from core.runtime.models import Bundle
    root,base=repository
    (root/'invalid.py').write_bytes(b'bad = "\xff"\n')
    git(root,'add','invalid.py');git(root,'commit','-m','invalid UTF8 data')
    provider=GitSnapshotProvider(root);snapshot=provider.resolve(base)
    tools=SnapshotBundleTools(Bundle(id='bundle',paths=['invalid.py']),index=None,provider=provider,snapshot=snapshot)
    result=tools.read_source('invalid.py')
    assert '\ufffd' in result['text']
    assert not tools.source_observations


def test_full_final_prompt_exact_fit_and_overflow_preserve_call_budget(verification_case):
    from core.verification.source_verifier import SourceFindingVerifier
    from core.review.budget import ReviewBudget
    from tests.test_source_finding_verifier import candidate, response_for
    provider,snapshot=verification_case()
    captured=[]
    def complete(prompt):
        captured.append(prompt)
        return json.dumps(response_for(prompt))
    verifier=SourceFindingVerifier(provider,snapshot,complete,ReviewBudget())
    assert verifier.verify(candidate(),None,[])=='VERIFIED'
    baseline=len(captured[-1])
    # Replacing [] with ["..."] adds two quote characters in the serialized package.
    filler='x'*(24000-baseline-2)
    exact=SourceFindingVerifier(provider,snapshot,complete,ReviewBudget())
    assert exact.verify(candidate(),None,[filler])=='VERIFIED'
    assert len(captured[-1])==24000
    calls=len(captured)
    overflow=SourceFindingVerifier(provider,snapshot,complete,ReviewBudget())
    assert overflow.verify(candidate(),None,[filler+'x'])=='UNCERTAIN'
    assert len(captured)==calls and overflow.budget.calls==0
    assert overflow.records[0].status=='context_unavailable'


def test_unallowed_required_paths_do_not_trigger_provider_reads(verification_case):
    from core.review.evidence_transport import EvidenceView, resolve_evidence_context
    provider,snapshot=verification_case()
    view=EvidenceView(provider,snapshot)
    context=view.context(('private.py',),bundle_id='bundle',origin_id='lead')
    class Denied:
        def read(self,*args,**kwargs):pytest.fail('unallowed path was read')
    view.provider=Denied()
    assert not resolve_evidence_context(context,view,paths=('app.py',)).complete


def test_large_file_function_scope_authenticates_independent_of_capture_cap(verification_case):
    from core.input.tools import SnapshotBundleTools
    from core.runtime.models import Bundle
    from core.review.evidence_transport import EvidenceView
    content='def size(items):\n    return len(items)\n' + ('# padding\n'*500)
    provider,snapshot=verification_case(before=content,after=content.replace('len(items)','len(items)+1'))
    tools=SnapshotBundleTools(Bundle(id='bundle',paths=['app.py']),index=None,provider=provider,snapshot=snapshot)
    tools.read_source('app.py',symbol='size')
    obs=next(iter(tools.source_observations.values()))
    assert obs.scope=='python_function' and obs.status=='success'
    assert EvidenceView(provider,snapshot).authenticate(obs,('app.py',))


@pytest.mark.parametrize('field',['id','file','evidence_context'])
def test_malformed_persisted_hypothesis_is_a_bounded_failure(verification_case,field):
    from core.review.evidence_transport import EvidenceView
    provider,snapshot=verification_case()
    record={'hypotheses':[{'id':'H-001','file':'app.py','evidence_context':None}]}
    record['hypotheses'][0].pop(field)
    with pytest.raises(ValueError):EvidenceView(provider,snapshot).restore_record(record,bundle_id='bundle',paths=('app.py',))


def test_forged_bundle_criterion_cannot_use_authenticated_unrelated_requirement(verification_case):
    from tests.test_pure_contract_verifier import BEFORE,AFTER,case_candidate,bind_authenticated_requirement
    from core.verification.source_verifier import SourceFindingVerifier
    from core.review.budget import ReviewBudget
    from core.runtime.models import Bundle
    provider,snapshot=verification_case(before=BEFORE,after=AFTER)
    verifier=SourceFindingVerifier(provider,snapshot,lambda _: 'invalid JSON',ReviewBudget(),
        contract_complete=lambda _:pytest.fail('forged bundle criterion reached neutral challenge'))
    c=bind_authenticated_requirement(verifier,case_candidate())
    c.invariant='An invented criterion copied into the bundle'
    bundle=Bundle(id='B1',requirements=[{'id':'forged','paths':['app.py'],'acceptance_criterion':c.invariant}])
    assert verifier.verify(c,bundle,[])=='UNCERTAIN'
    assert verifier.records[0].contract_check is None


@pytest.mark.parametrize('profile',['lexical','graph_assisted'])
def test_actual_contrast_cold_resume_reauthenticates_and_repeats_neutral_challenge(verification_case,tmp_path,ollama_server,monkeypatch,profile):
    from config import settings
    monkeypatch.setattr(settings,'retrieval_profile',profile)
    from tests.test_pure_contract_verifier import BEFORE,AFTER,CONTRACT
    from core.intent.service import load_intent
    from core.runtime.review_runtime import ReviewRuntime
    from types import SimpleNamespace
    provider,snapshot=verification_case(before=BEFORE,after=AFTER)
    path=tmp_path/'selected.json'
    path.write_text(json.dumps({'requirements':[dict(id='R1',description='Byte limit',acceptance_criterion=CONTRACT,paths=['app.py'])]}))
    intent=load_intent(path)
    requests,state=ollama_server
    def respond(prompt):
        package=json.loads(prompt.split('\nPACKAGE\n',1)[1])
        selected=next(k for k,v in package['options'].items() if v=='False')
        result={'selected':selected,'reason':'The specified bound is measured in UTF-8 bytes'}
        if prompt.startswith('Interpret the explicit function'):result['requirement_id']='R1'
        return json.dumps(result)
    state['respond']=respond
    context=SimpleNamespace(review_snapshot=snapshot,input_provider=provider,repo_dir=str(provider.root),
        pr_base_sha=snapshot.base_sha,pr_head_sha=snapshot.head_sha,files_changed=['app.py'],full_diff=provider.diff(snapshot),
        review_intent=intent,requirement_strategy='investigate',max_requirements=0,checkpoint_dir=tmp_path/'checkpoints')
    first=ReviewRuntime(rule_engine=lambda *a,**k:[]).run(context)
    second=ReviewRuntime(rule_engine=lambda *a,**k:[]).run(context)
    assert len(requests)==(3 if profile=='lexical' else 4)
    assert bool(second.agent_runs[0].get('checkpoint_reused'))==(profile=='lexical')
    assert first.finding_verifications[0].contract_check and second.finding_verifications[0].contract_check
    assert first.finding_verifications[0].evidence_context == second.finding_verifications[0].evidence_context
    from core.runtime.models import ReviewResult
    for field in ('fact_sha256','base_sha256','head_sha256','path'):
        raw=first.to_dict()
        ref=raw['finding_verifications'][0]['evidence_context']['facts'][0]
        ref[field]='foreign.py' if field=='path' else '0'*64
        with pytest.raises(ValueError):ReviewResult.from_dict(raw)
    assert requests[1]['body']['messages']==requests[-1]['body']['messages']


def test_multi_path_requirement_preserves_authenticated_peer_source(requirement_case):
    from tests.test_input_snapshot import git
    from tests.test_requirement_first_runtime import run_case
    from core.intent.service import load_intent
    provider,snapshot,intent=requirement_case
    (provider.root/'helper.py').write_text('DEFAULT_SIZE = 0\n')
    git(provider.root,'add','helper.py');git(provider.root,'commit','-m','peer source')
    snapshot=provider.resolve(snapshot.base_sha)
    selected=provider.root/'requirements.json'
    selected.write_text(json.dumps({'requirements':[dict(id='R1',description='Shared contract',
        acceptance_criterion=intent.items[0].acceptance_criterion,paths=['app.py','helper.py'])]}))
    result=run_case((provider,snapshot,load_intent(selected)))
    assert len(result.product_findings)==1
    record=result.finding_verifications[0]
    assert 'helper.py' in record.evidence_context.required_paths
    assert not any(g.required for g in record.evidence_gaps)


def test_many_invalid_references_remain_typed_unresolved_work(verification_case):
    from core.domain.finding_verification import SourceReference
    from core.review.evidence_transport import EvidenceView
    from core.verification.source_verifier import SourceFindingVerifier
    from core.review.budget import ReviewBudget
    from tests.test_source_finding_verifier import candidate
    provider,snapshot=verification_case()
    view=EvidenceView(provider,snapshot)
    c=candidate()
    context=view.context(('app.py',),bundle_id=c.bundle_id,origin_id='lead')
    c.evidence_context=context.model_copy(update={
        'sources':tuple(SourceReference(snapshot_id=snapshot.id,observation_id=f'missing-{i}') for i in range(96)),
        'required_paths':tuple(f'unallowed-{i}.py' for i in range(32))})
    verifier=SourceFindingVerifier(provider,snapshot,lambda _:pytest.fail('no inference for invalid refs'),ReviewBudget(),evidence_view=view)
    assert verifier.verify(c,None,[])=='UNCERTAIN'
    assert verifier.records[0].status=='context_unavailable'
    assert len(verifier.records[0].evidence_gaps)>128
