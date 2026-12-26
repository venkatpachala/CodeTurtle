"""Optional Graphify contextual leads cannot become semantic proof."""
import importlib
import pytest


def api():
    try:
        return importlib.import_module('core.repository_knowledge.snapshot_graph')
    except ModuleNotFoundError:
        pytest.fail('snapshot-bound optional Graphify provider is not implemented')


def test_snapshot_artifact_api_is_separate_from_legacy_provider():
    mod = api()
    assert hasattr(mod, 'SnapshotGraphProvider')


def test_optional_retrieval_has_shared_budget():
    mod = api()
    assert hasattr(mod, 'RetrievalBudget')


def test_artifact_store_has_explicit_load_build_boundary():
    try:
        mod = importlib.import_module('core.repository_knowledge.graph_artifacts')
    except ModuleNotFoundError:
        pytest.fail('snapshot-bound graph artifact store is not implemented')
    assert hasattr(mod.SnapshotGraphStore, 'load') and hasattr(mod.SnapshotGraphStore, 'build')

import copy
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

from core.input.snapshot import GitSnapshotProvider
from core.input.tools import SnapshotBundleTools
from core.repository_knowledge.graph_artifacts import (
    SnapshotGraphStore, GraphUnavailable, GraphLimits, PINS, VERSION, UPSTREAM, digest, encode,
)
from core.repository_knowledge.snapshot_graph import SnapshotGraphProvider, SnapshotLeadRetrieval, RetrievalBudget
from core.runtime.models import Bundle
from core.verification.diff_index import build_diff_index
from tests.test_input_snapshot import git

FIXTURES = Path(__file__).parent / 'fixtures'
IDENTITY = {'version': VERSION, 'upstream': UPSTREAM, 'source_hash': digest(PINS), 'dependencies_hash': 'fixture-only'}


class RecordedExtractor:
    """Replay sealed Graphify extraction output; never run target or Graphify here."""
    def __init__(self, raw):
        self.raw = raw
        self.calls = 0
    def extract(self, source, identity):
        self.calls += 1
        return copy.deepcopy(self.raw)


def recorded(case, side):
    return json.loads((FIXTURES / 'graphify_qualification_raw' / (case + '-' + side + '.json')).read_text())


@pytest.fixture
def make_graph(tmp_path):
    def make(case='01_direct', *, limits=None):
        root = tmp_path / case
        root.mkdir()
        git(root, 'init')
        git(root, 'config', 'user.name', 'graph fixture')
        git(root, 'config', 'user.email', 'fixture@invalid')
        for side in ['base','head']:
            if side == 'head':
                # Only disposable test repository source created by this fixture.
                for p in root.rglob('*.py'):
                    p.unlink()
            src = FIXTURES / 'graphify_qualification' / case / side
            for path in src.rglob('*.py'):
                dest = root / path.relative_to(src)
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(path.read_bytes())
            git(root, 'add', '.')
            git(root, 'commit', '--allow-empty', '-m', side)
            if side == 'base':
                base = git(root, 'rev-parse', 'HEAD')
        provider = GitSnapshotProvider(root)
        snapshot = provider.resolve(base)
        store = SnapshotGraphStore(tmp_path / (case + '-cache'), limits=limits, identity=IDENTITY)
        for side in ['base','head']:
            store.build(provider, snapshot, side, extractor=RecordedExtractor(recorded(case, side)))
        return provider, snapshot, store, SnapshotGraphProvider(store, provider, snapshot)
    return make


def test_snapshot_separation_and_direction(make_graph):
    provider, snap, store, graph = make_graph('10_sides')
    assert store.path(provider,snap,'base') != store.path(provider,snap,'head')
    base = graph.query('second',path='pkg/nested/links.py',side='base')
    head = graph.query('first',path='pkg/nested/links.py',side='head')
    assert base.leads[0]['source_symbol'] == 'first' and base.leads[0]['target_symbol'] == 'second'
    assert head.leads[0]['source_symbol'] == 'second' and head.leads[0]['target_symbol'] == 'first'
    assert not graph.query('first',path='pkg/nested/links.py',side='base').leads
    assert graph.query('first',path='pkg/nested/links.py',side='base',kind='callees').leads
    # Actual upstream omits the second call site on each side; adapter does not invent it.
    assert len(base.leads) == len(head.leads) == 1
    assert base.leads[0]['provenance']['source_location'] == 'L2'
    assert head.leads[0]['provenance']['source_location'] == 'L5'


@pytest.mark.parametrize('field,value', [
    ('snapshot_id','foreign'),('repository','foreign'),('revision','stale'),('side','base'),
    ('source_manifest_hash','forged'),('provider',{}),('config',{}),('schema','foreign')])
def test_artifact_identity_tamper_rejected(make_graph, field, value):
    provider,snap,store,_ = make_graph()
    path = store.path(provider,snap)
    doc = json.loads(path.read_text());doc['identity'][field]=value
    path.write_bytes(encode(doc))
    with pytest.raises(GraphUnavailable):store.load(provider,snap)


def test_missing_corrupt_and_body_tamper_fall_back(make_graph):
    provider,snap,store,_ = make_graph()
    path = store.path(provider,snap)
    original = path.read_bytes()
    for body in [b'{', b'null', b'{}', encode(json.loads(original) | {'output_hash':'forged'})]:
        path.write_bytes(body)
        retrieval = SnapshotLeadRetrieval(provider,snap,graph=SnapshotGraphProvider(store,provider,snap),changed_paths=['ops.py'])
        result = retrieval.search('leaf')
        assert result['graph_status'] == 'unavailable' and result['matches']
        assert result['retrieval_budget']['queries'] == 2
    path.unlink()
    assert SnapshotLeadRetrieval(provider,snap,graph=SnapshotGraphProvider(store,provider,snap)).search('leaf')['matches']


@pytest.mark.parametrize('path',['../escape.py','/etc/passwd','foreign.py','a/../ops.py','a\\b.py'])
def test_graph_paths_rejected_even_when_rehashed(make_graph,path):
    provider,snap,store,_ = make_graph()
    dest = store.path(provider,snap);body=json.loads(dest.read_text())
    body['raw']['nodes'][0]['source_file']=path;body['output_hash']=digest(body['raw']);dest.write_bytes(encode(body))
    with pytest.raises(GraphUnavailable):store.load(provider,snap)


@pytest.mark.parametrize('loc',['L0','L999999','not-a-line',None,3])
def test_invalid_call_sites_cannot_be_source_observations(make_graph,loc):
    provider,snap,store,_=make_graph()
    raw=recorded('01_direct','head')
    for edge in raw['edges']:
        if edge['relation']=='calls':edge['source_location']=loc
    if not isinstance(loc,str):
        with pytest.raises(GraphUnavailable):store.build(provider,snap,extractor=RecordedExtractor(raw))
        return
    store.build(provider,snap,extractor=RecordedExtractor(raw))
    result=SnapshotGraphProvider(store,provider,snap).query('leaf')
    assert not result.leads and result.status=='partial'
    assert result.reason=='invalid_graph_entries'


def test_conflicting_definition_ids_quarantined_from_contains_anchors(make_graph):
    _,_,_,graph=make_graph('09_identity')
    result=graph.query('Run',path='pkg/casefold.py')
    assert result.status=='ambiguous' and not result.leads
    assert not graph.query('entry',path='pkg/casefold.py',kind='callees').leads
    assert graph.query('leaf').status=='ambiguous'  # Same leaf in two modules, no first-match choice.
    assert graph.query('leaf',path='pkg/a.py').leads[0]['source_symbol']=='left'


def test_raw_relationship_multiplicity_preserved_without_reconstruction(make_graph):
    provider,snap,store,_=make_graph()
    raw=recorded('01_direct','head')
    edge=next(e for e in raw['edges'] if e['relation']=='calls')
    second=copy.deepcopy(edge);second['source_location']='L6';raw['edges'].append(second)
    store.build(provider,snap,extractor=RecordedExtractor(raw))
    graph=SnapshotGraphProvider(store,provider,snap)
    assert [r['line'] for r in graph.query('leaf').leads]==[5,6]
    assert len(graph.query('caller',kind='callees').leads)==2


def test_unchanged_aliased_caller_uses_pinned_source_and_evidence(make_graph):
    provider,snap,store,graph=make_graph('05_unchanged_caller')
    caller=provider.root/'src/lib/client.py';caller.write_text('mutated = 999\n')
    retrieval=SnapshotLeadRetrieval(provider,snap,graph=graph,changed_paths=['src/lib/api.py'])
    result=retrieval.search('check')
    assert any(h['path']=='src/lib/client.py' and h['relationships'] for h in result['matches'])
    assert 'mutated' not in json.dumps(result)
    from core.review.evidence_transport import EvidenceView
    view=EvidenceView(provider,snap)
    for obs in retrieval.observations.values():
        assert view.authenticate(obs,[obs.path])
        assert obs.scope=='window' and obs.status=='truncated'
    tools=SnapshotBundleTools(Bundle(id='B1',paths=['src/lib/api.py']),index=build_diff_index(provider.diff(snap)),provider=provider,snapshot=snap,impact=retrieval)
    tools.evidence_view=view
    assert tools.graph_callers('check')['matches']==result['matches']
    assert tools.source_observations and view.observations
    assert tools.read_source('client.py')['status']=='denied'  # No implicit new source-reading permission.


def test_missing_tests_and_dynamic_dispatch_stay_uncertain(make_graph):
    _,_,_,tests=make_graph('08_tests')
    answer=tests.query('leaf',path='src/lib/api.py',kind='tests')
    assert answer.status=='partial' and not answer.leads
    assert any('test irrelevance' in text for text in answer.limitations)
    _,_,_,dynamic=make_graph('11_dynamic')
    result=dynamic.query('leaf')
    assert result.status=='partial' and not result.leads
    assert result.reason=='graph_coverage_unknown'


def test_shared_budget_and_cache_across_bundle_tools(make_graph):
    provider,snap,_,graph=make_graph()
    budget=RetrievalBudget(max_queries=2,max_spans=1,max_chars=2000)
    retrieval=SnapshotLeadRetrieval(provider,snap,graph=graph,budget=budget)
    one=SnapshotBundleTools(Bundle(id='B1',paths=['ops.py']),index=None,provider=provider,snapshot=snap,impact=retrieval)
    two=SnapshotBundleTools(Bundle(id='B2',paths=['ops.py']),index=None,provider=provider,snapshot=snap,impact=retrieval)
    first=one.graph_callers('leaf');assert budget.queries==2 and budget.spans<=1 and budget.chars<=2000
    repeated=two.graph_callers('leaf');assert repeated==first and budget.queries==2
    repeated['matches'].clear();assert one.graph_callers('leaf')['matches']
    assert two.graph_callees('caller')['truncated'] and budget.queries==2


def test_base_and_head_source_captures_cannot_mix(make_graph):
    provider,snap,_,graph=make_graph('10_sides')
    retrieval=SnapshotLeadRetrieval(provider,snap,graph=graph,budget=RetrievalBudget(max_queries=4))
    base=retrieval.query('second',side='base',path='pkg/nested/links.py')
    head=retrieval.query('first',side='head',path='pkg/nested/links.py')
    assert base['revision_sha']==snap.revision('base') and head['revision_sha']==snap.revision('head')
    assert {o.revision_side for o in retrieval.observations.values()}=={'base','head'}


def test_build_failure_never_publishes_partial_cache(make_graph):
    provider,snap,store,_=make_graph()
    destination=store.path(provider,snap);before=destination.read_bytes()
    class Broken:
        def extract(self,*args):raise GraphUnavailable('cancelled')
    with pytest.raises(GraphUnavailable):store.build(provider,snap,extractor=Broken())
    assert destination.read_bytes()==before
    assert not list(store.root.glob('*.tmp'))


def test_source_projection_limits_and_profile_identity(make_graph):
    provider,snap,store,_=make_graph()
    limited=SnapshotGraphStore(store.root,limits=GraphLimits(max_source_bytes=1),identity=IDENTITY)
    with pytest.raises(GraphUnavailable):limited.load(provider,snap)
    with pytest.raises(GraphUnavailable):limited.build(provider,snap,extractor=RecordedExtractor({}))
    with pytest.raises(GraphUnavailable):SnapshotGraphStore(store.root,identity=IDENTITY|{'version':'other'})


def test_disabled_provider_preserves_exact_lexical_behavior(make_graph):
    provider,snap,_,_=make_graph()
    from core.input.impact import SnapshotImpactIndex
    original=SnapshotImpactIndex(provider,snap,['ops.py']).search('leaf')
    tools=SnapshotBundleTools(Bundle(id='B1',paths=['ops.py']),index=None,provider=provider,snapshot=snap)
    assert tools.graph_callers('leaf')==original
    assert tools.graph_node('leaf')==original
    assert tools.graph_callees('leaf')==original


def test_runtime_uses_optional_context_but_not_verification_client(make_graph,monkeypatch):
    provider,snap,store,_=make_graph('05_unchanged_caller')
    from config import settings
    from core.runtime.review_runtime import ReviewRuntime
    from core.agent.bundle_agent import AgentRunResult
    monkeypatch.setattr(settings,'graphify_enabled',True)
    monkeypatch.setattr(settings,'graphify_snapshot_artifact_dir',str(store.root))
    monkeypatch.setattr('core.repository_knowledge.graph_artifacts.installed_identity',lambda: IDENTITY)
    seen=[]
    class Inspect:
        def run_result(self,bundle,tools):
            assert tools.client is None
            seen.append(tools.graph_callers('check'))
            return AgentRunResult(status='VALID_EMPTY')
    result=ReviewRuntime(agent=Inspect()).run(SimpleNamespace(review_snapshot=snap,input_provider=provider,
        files_changed=['src/lib/api.py'],full_diff=provider.diff(snap),pr_head_sha=snap.head_sha,pr_base_sha=snap.base_sha))
    assert seen and seen[0]['artifact_id'] and seen[0]['matches']
    assert not result.findings and not result.finding_verifications


def test_generalized_nonfixture_alias_source_and_distinct_named_symbols(tmp_path):
    root=tmp_path/'different';root.mkdir();git(root,'init');git(root,'config','user.name','unit');git(root,'config','user.email','unit@invalid')
    (root/'service.py').write_text('def accept(item):\n    return item\n')
    (root/'handler.py').write_text('from service import accept as dispatch\n\ndef route(item):\n    return dispatch(item)\n')
    git(root,'add','.');git(root,'commit','-m','before');base=git(root,'rev-parse','HEAD')
    (root/'service.py').write_text('def accept(item, strict=True):\n    return item\n')
    git(root,'add','.');git(root,'commit','-m','after')
    p=GitSnapshotProvider(root);s=p.resolve(base);store=SnapshotGraphStore(tmp_path/'generalized-cache',identity=IDENTITY)
    raw={'nodes':[{'id':'svc_accept','label':'accept()','source_file':'service.py','source_location':'L1'},
                  {'id':'h_route','label':'route()','source_file':'handler.py','source_location':'L3'}],
         'edges':[{'source':'h_route','target':'svc_accept','relation':'calls','confidence':'INFERRED',
                   'source_file':'handler.py','source_location':'L4','_origin':'ast'}]}
    store.build(p,s,extractor=RecordedExtractor(raw));result=SnapshotGraphProvider(store,p,s).query('accept',path='service.py')
    assert result.leads[0]['source_symbol']=='route' and result.leads[0]['resolution']=='inferred'
    assert result.leads[0]['target_id']=='svc_accept'


def test_failed_graph_work_consumes_shared_query_budget(make_graph):
    p,s,_,_=make_graph()
    class Down:
        def query(self,*args,**kwargs):raise RuntimeError('unavailable provider')
    budget=RetrievalBudget(max_queries=2)
    result=SnapshotLeadRetrieval(p,s,graph=Down(),budget=budget).search('leaf')
    assert result['matches'] and result['graph_reason']=='provider_failed' and budget.queries==2


def test_budget_exhaustion_and_character_saturation_are_explicit(make_graph):
    p,s,_,g=make_graph()
    budget=RetrievalBudget(max_queries=2,max_chars=1)
    result=SnapshotLeadRetrieval(p,s,graph=g,budget=budget).search('leaf')
    assert not result['matches'] and result['truncated'] and budget.chars==0
    budget=RetrievalBudget(max_queries=0)
    result=SnapshotLeadRetrieval(p,s,graph=g,budget=budget).search('leaf')
    assert result['truncated'] and result['lexical_status']=='budget_exhausted'


def test_artifact_no_follow_regular_only_and_bounded_reads(make_graph):
    import os
    p,s,store,_=make_graph();path=store.path(p,s)
    original=path.read_bytes();other=path.with_suffix('.other');other.write_bytes(original)
    path.unlink();path.symlink_to(other)
    with pytest.raises(GraphUnavailable):store.load(p,s)
    path.unlink();os.mkfifo(path)
    with pytest.raises(GraphUnavailable):store.load(p,s)
    path.unlink();path.write_bytes(b'x'*8_000_001)
    with pytest.raises(GraphUnavailable):store.load(p,s)


def test_cache_immutability_and_build_lock(make_graph):
    import fcntl
    p,s,store,_=make_graph();artifact=store.load(p,s)
    view=artifact.raw;view['nodes'].clear();assert artifact.raw['nodes']
    manifest=artifact.manifest;manifest['revision']='forged';assert artifact.manifest['revision']==s.head_sha
    lockpath=store.path(p,s).with_suffix('.lock')
    with lockpath.open('a+b') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with pytest.raises(GraphUnavailable,match='busy'):store.build(p,s,extractor=RecordedExtractor(recorded('01_direct','head')))


def test_rehashed_artifact_with_invalid_field_shape_not_admitted(make_graph):
    p,s,store,_=make_graph();path=store.path(p,s);body=json.loads(path.read_text())
    body['raw']['edges'][0]['source']=['unhashable'];body['output_hash']=digest(body['raw']);path.write_bytes(encode(body))
    with pytest.raises(GraphUnavailable):store.load(p,s)


def test_disabled_runtime_does_not_probe_optional_graph(make_graph,monkeypatch):
    p,s,store,_=make_graph()
    from config import settings
    from core.runtime.review_runtime import ReviewRuntime
    from core.agent.bundle_agent import AgentRunResult
    monkeypatch.setattr(settings,'retrieval_profile','auto')
    monkeypatch.setattr(settings,'graphify_enabled',False)
    monkeypatch.setattr(settings,'graphify_snapshot_artifact_dir',str(store.root))
    def forbidden(*args,**kwargs):raise AssertionError('disabled mode touched graph')
    monkeypatch.setattr('core.repository_knowledge.graph_artifacts.installed_identity',forbidden)
    class Inspect:
        def run_result(self,bundle,tools):
            assert tools.graph_callers('leaf')['source']=='snapshot_lexical_search'
            return AgentRunResult(status='VALID_EMPTY')
    result=ReviewRuntime(agent=Inspect()).run(SimpleNamespace(review_snapshot=s,input_provider=p,files_changed=['ops.py'],
        full_diff=p.diff(s),pr_head_sha=s.head_sha,pr_base_sha=s.base_sha))
    assert 'optional_graph_context' not in result.provenance


def test_graph_presence_never_improves_legacy_health_proxy(make_graph,monkeypatch):
    p,s,store,_=make_graph('05_unchanged_caller')
    from config import settings
    from core.runtime.review_runtime import ReviewRuntime
    from core.agent.bundle_agent import AgentRunResult
    class Inspect:
        def run_result(self,bundle,tools):
            tools.graph_callers('check')
            return AgentRunResult(status='VALID_EMPTY')
    context=SimpleNamespace(review_snapshot=s,input_provider=p,files_changed=['src/lib/api.py','src/lib/client.py'],
        full_diff=p.diff(s),pr_head_sha=s.head_sha,pr_base_sha=s.base_sha)
    monkeypatch.setattr(settings,'retrieval_profile','auto')
    monkeypatch.setattr(settings,'graphify_enabled',False)
    before=ReviewRuntime(agent=Inspect()).run(context)
    monkeypatch.setattr(settings,'graphify_enabled',True)
    monkeypatch.setattr(settings,'graphify_snapshot_artifact_dir',str(store.root))
    monkeypatch.setattr('core.repository_knowledge.graph_artifacts.installed_identity',lambda:IDENTITY)
    after=ReviewRuntime(agent=Inspect()).run(context)
    assert after.health.status==before.health.status
    assert after.approval_eligible==before.approval_eligible
    assert after.provenance['optional_graph_context']['treatment']=='contextual_leads_only'


def test_retrieval_cannot_mint_verification_or_refute_empty_graph(make_graph):
    p,s,_,g=make_graph('11_dynamic')
    retrieval=SnapshotLeadRetrieval(p,s,graph=g)
    result=retrieval.search('leaf')
    assert result['status']=='partial' and 'verification' not in result
    assert 'refuted' not in result.values() and 'complete' not in result.values()
    assert all(o.status=='truncated' for o in retrieval.observations.values())


@pytest.mark.parametrize('field,value',[('_origin','x'*129),('context',{'nested':'x'*10000}),('context','x'*129)])
def test_untrusted_provenance_cannot_bypass_context_budget(make_graph,field,value):
    p,s,store,_=make_graph();raw=recorded('01_direct','head')
    next(e for e in raw['edges'] if e['relation']=='calls')[field]=value
    with pytest.raises(GraphUnavailable):store.build(p,s,extractor=RecordedExtractor(raw))


def test_serialized_relationships_are_charged_to_shared_char_budget(make_graph):
    p,s,store,_=make_graph();raw=recorded('01_direct','head')
    edge=next(e for e in raw['edges'] if e['relation']=='calls')
    raw['edges'].extend(copy.deepcopy(edge) for _ in range(35))
    store.build(p,s,extractor=RecordedExtractor(raw))
    budget=RetrievalBudget(max_chars=2000)
    result=SnapshotLeadRetrieval(p,s,graph=SnapshotGraphProvider(store,p,s),budget=budget).search('leaf')
    assert result['truncated'] and budget.chars<=2000
    assert len(json.dumps(result['matches']))<=2000
    assert sum(len(h['relationships']) for h in result['matches'])<36


@pytest.mark.parametrize('symbol',['py','app.py','../escape','a/b'])
def test_disabled_invalid_symbol_guards_are_unchanged(make_graph,symbol):
    p,s,_,_=make_graph();tools=SnapshotBundleTools(Bundle(id='B1',paths=['ops.py']),index=None,provider=p,snapshot=s)
    for method in [tools.graph_callers,tools.graph_callees,tools.graph_tests]:
        assert method(symbol)=={'error':'invalid_symbol'}


def test_expired_query_does_not_load_or_validate_whole_corpus(make_graph,monkeypatch):
    p,s,store,g=make_graph();calls=[]
    monkeypatch.setattr(p,'read',lambda *args: calls.append(args) or pytest.fail('expired read'))
    answer=g.query('leaf',deadline=0)
    assert answer.status=='unavailable' and not calls


def test_load_reuses_authenticated_projection_bytes_without_second_git_pass(make_graph,monkeypatch):
    p,s,store,g=make_graph();real=p.read;calls=[]
    def counted(*args):calls.append(args);return real(*args)
    monkeypatch.setattr(p,'read',counted)
    assert g.query('leaf').leads
    assert len(calls)==1  # Single-file projection; identity validation doesn't reread all Git blobs.


def test_worker_configuration_binds_enabled_profile_only(monkeypatch,tmp_path):
    from config import settings
    from core.review.worker import review_config
    monkeypatch.setattr(settings,'retrieval_profile','auto')
    monkeypatch.setattr(settings,'graphify_enabled',False)
    monkeypatch.setattr(settings,'graphify_snapshot_artifact_dir',str(tmp_path/'one'))
    disabled=review_config();assert 'snapshot_graph' not in disabled
    monkeypatch.setattr(settings,'graphify_enabled',True)
    enabled=review_config();assert enabled!=disabled
    assert str(tmp_path) not in json.dumps(enabled)
    monkeypatch.setattr(settings,'graphify_snapshot_artifact_dir',str(tmp_path/'two'))
    assert review_config()!=enabled


def test_snapshot_runtime_never_initializes_mutable_graph_client(make_graph,monkeypatch):
    p,s,_,_=make_graph()
    from core.runtime.review_runtime import ReviewRuntime
    from core.agent.bundle_agent import AgentRunResult
    monkeypatch.setattr(ReviewRuntime,'_client',lambda *a:pytest.fail('mutable graph client'))
    class Inspect:
        def run_result(self,bundle,tools):return AgentRunResult(status='VALID_EMPTY')
    ReviewRuntime(agent=Inspect()).run(SimpleNamespace(review_snapshot=s,input_provider=p,files_changed=['ops.py'],
        full_diff=p.diff(s),pr_head_sha=s.head_sha,pr_base_sha=s.base_sha))


def test_remote_cli_optional_profile_never_implicitly_indexes_checkout(monkeypatch,tmp_path):
    from cli.commands import review as command
    from config import settings
    from contextlib import nullcontext
    monkeypatch.setattr(settings,'graphify_enabled',True)
    monkeypatch.setattr(settings,'graphify_snapshot_artifact_dir',str(tmp_path/'cache'))
    monkeypatch.setattr(command,'_warn_if_ollama_model_missing',lambda *args:None)
    monkeypatch.setattr(command,'get_current_session',lambda:'fixture-session')
    monkeypatch.setattr('core.ci.resolve_github_token',lambda **kwargs:'')
    monkeypatch.setattr('core.ci.github_authentication',lambda *a:nullcontext())
    monkeypatch.setattr('core.review.lease.repository_lease',lambda *a:nullcontext())
    monkeypatch.setattr('core.workspace.ensure_checkout',lambda *a,**k:tmp_path)
    monkeypatch.setattr('core.workspace.ensure_index',lambda *a,**k:pytest.fail('host extraction'))
    monkeypatch.setattr('core.repository_knowledge.paths.resolve_repo_dir',lambda *a:tmp_path)
    pipeline=command.ReviewPipeline()
    monkeypatch.setattr(pipeline,'_fetch_pr',lambda:None)
    monkeypatch.setattr(pipeline,'_build_full_diff',lambda:None)
    def stop():raise SystemExit(0)
    monkeypatch.setattr(pipeline,'_prepare_source_snapshot',stop)
    with pytest.raises(SystemExit) as stopped:pipeline.run('owner/repository',1,True,False)
    assert stopped.value.code==0


def test_existing_context_inventory_restriction_is_preserved(make_graph,monkeypatch):
    p,s,store,_=make_graph('05_unchanged_caller')
    monkeypatch.setattr(p,'context_paths',lambda snapshot:('src/lib/api.py',),raising=False)
    expected,bodies=store._projection(p,s,'head')
    assert set(bodies)=={'src/lib/api.py'}
    with pytest.raises(GraphUnavailable):store._projection(p,s,'base')


def test_restricted_extractor_launch_failure_is_explicit_and_no_cache_written(make_graph,monkeypatch):
    p,s,store,_=make_graph();path=store.path(p,s);original=path.read_bytes()
    from core.repository_knowledge.graph_extract import RestrictedGraphifyExtractor
    monkeypatch.setattr('core.repository_knowledge.graph_extract.installed_identity',lambda:IDENTITY)
    def fail(*a,**k):raise OSError('setup unavailable')
    # Use prepared projection so mocked process failure cannot affect authoritative Git reads.
    root=path.parent/'prepared';root.mkdir();(root/'ops.py').write_bytes(p.read(s,'ops.py').content)
    identity,_=store._projection(p,s,'head')
    monkeypatch.setattr('core.repository_knowledge.graph_extract.subprocess.Popen',fail)
    with pytest.raises(GraphUnavailable,match='launch_failed'):RestrictedGraphifyExtractor().extract(root,identity)
    assert path.read_bytes()==original


def test_partial_source_inventory_round_trips_with_explicit_omissions(make_graph):
    p,s,store,_=make_graph('05_unchanged_caller')
    store=SnapshotGraphStore(store.root/'limited',limits=GraphLimits(max_files=1),identity=IDENTITY)
    raw=recorded('05_unchanged_caller','head')
    raw={'nodes':[n for n in raw['nodes'] if n['source_file']=='src/lib/__init__.py'],'edges':[]}
    artifact=store.build(p,s,extractor=RecordedExtractor(raw))
    assert len(artifact.manifest['files'])==1 and len(artifact.manifest['omissions'])==2
    assert store.load(p,s).id==artifact.id


def test_source_policy_omissions_do_not_prevent_other_graph_leads(make_graph):
    p,s,store,_=make_graph()
    (p.root/'secret_support.py').write_text('password = "synthetic-only"\n')
    git(p.root,'add','.');git(p.root,'commit','-m','excluded synthetic source')
    newer=p.resolve(s.base_sha)
    artifact=store.build(p,newer,extractor=RecordedExtractor(recorded('01_direct','head')))
    assert artifact.manifest['omissions']==[{'path':'secret_support.py','reason':'source_policy'}]
    result=SnapshotGraphProvider(store,p,newer).query('leaf')
    assert result.leads and result.reason=='graph_source_omissions'


def test_optional_setup_failure_falls_back_without_initializing_legacy_client(make_graph,monkeypatch):
    p,s,store,_=make_graph()
    from config import settings
    from core.runtime.review_runtime import ReviewRuntime
    from core.agent.bundle_agent import AgentRunResult
    monkeypatch.setattr(settings,'graphify_enabled',True)
    monkeypatch.setattr(settings,'graphify_snapshot_artifact_dir',str(store.root))
    def unavailable():raise RuntimeError('provider metadata unavailable')
    monkeypatch.setattr('core.repository_knowledge.graph_artifacts.installed_identity',unavailable)
    monkeypatch.setattr(ReviewRuntime,'_client',lambda *a:pytest.fail('legacy graph setup'))
    class Inspect:
        def run_result(self,bundle,tools):
            assert tools.graph_callers('leaf')['matches']
            return AgentRunResult(status='VALID_EMPTY')
    result=ReviewRuntime(agent=Inspect()).run(SimpleNamespace(review_snapshot=s,input_provider=p,files_changed=['ops.py'],
        full_diff=p.diff(s),pr_head_sha=s.head_sha,pr_base_sha=s.base_sha))
    assert not result.findings and result.provenance['optional_graph_context']['queries'][0]['graph_status']=='unavailable'


def test_missing_nofollow_support_is_explicit_unavailable(tmp_path,monkeypatch):
    import os
    from core.repository_knowledge.graph_artifacts import bounded_file
    file=tmp_path/'artifact';file.write_bytes(b'data')
    monkeypatch.delattr(os,'O_NOFOLLOW')
    with pytest.raises(GraphUnavailable,match='platform_unavailable'):bounded_file(file,100)


def test_native_semantic_package_consumes_optional_graph_lead_without_inference(make_graph):
    p,s,_,g=make_graph('05_unchanged_caller')
    from core.agent.bundle_agent import BundleAgent
    retrieval=SnapshotLeadRetrieval(p,s,graph=g,changed_paths=['src/lib/api.py'])
    bundle=Bundle(id='B1',paths=['src/lib/api.py'],units=[{'id':'CU-001','path':'src/lib/api.py','kind':'source',
        'start_line':1,'symbols':['check'],'excerpt':'-def check(value):\n+def check(value, required=True):'}])
    tools=SnapshotBundleTools(bundle,index=build_diff_index(p.diff(s)),provider=p,snapshot=s,impact=retrieval)
    seen=[]
    def scripted_response(prompt):
        # Deterministic protocol fixture, not a review-model inference or semantic oracle.
        package=json.loads(prompt.split('\nPACKAGE\n',1)[1]);impact=package['impact_context'][0]
        hit=impact['matches'][0]
        assert hit['path']=='src/lib/client.py' and not hit['changed']
        assert hit['relationships'][0]['artifact_id'] and hit['relationships'][0]['relation']=='calls'
        assert impact['revision_sha']==s.head_sha and impact['source']=='snapshot_graphify_lexical'
        seen.append(hit)
        return json.dumps({'assessments':[{'unit_id':'CU-001','behavioral_delta':'Signature changed',
            'contract':'Caller needs independent assessment','contract_basis':'source_inference',
            'contract_reference':'pinned caller source','outcome':'unassessed','evidence_refs':['CU-001'],
            'missing_evidence':['Runtime dispatch and behavioral expectation remain unresolved'],'hypothesis':None}]})
    result=BundleAgent(llm=scripted_response,discovery_protocol='semantic').run_result(bundle,tools)
    assert seen and result.status=='PARTIAL' and not result.candidates
    assert retrieval.budget.queries==2 and tools.source_observations
