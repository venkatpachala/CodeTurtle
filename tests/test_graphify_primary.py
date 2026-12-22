"""Generalized source-only regression fixtures; target text is never imported."""
import copy
import json
from dataclasses import replace
from core.repository_knowledge.graph_artifacts import SnapshotGraphStore, GraphLimits
from core.repository_knowledge.snapshot_graph import LeadResult
from core.review.context_selection import retrieve_context_questions, pack_request_context
from tests.test_context_questions import setup_case
from tests.test_snapshot_graphify import make_graph, RecordedExtractor, recorded, IDENTITY


def test_projection_prioritizes_changed_and_imported_source(tmp_path):
    p,s,_,_,_=setup_case(tmp_path,before='from zdep import work\ndef accept(x):\n    return x\n',
        after='from zdep import work\ndef accept(x):\n    return work(x)\n',
        extras={'aaa.py':'# noise\n'*60,'zdep.py':'def work(x):\n    return x\n','secret_key.py':'KEY = "inert test"\n'})
    store=SnapshotGraphStore(tmp_path/'cache',identity=IDENTITY,limits=GraphLimits(max_files=2))
    for side in ('base','head'):
        identity,bodies=store._projection(p,s,side)
        assert set(bodies)=={'app.py','zdep.py'}
        assert sum(f['bytes'] for f in identity['files'])<=store.limits.max_source_bytes
        assert {'path':'secret_key.py','reason':'source_policy'} in identity['omissions']
        assert {'path':'aaa.py','reason':'file_limit'} in identity['omissions']


def test_unanchored_node_and_incident_edges_are_explicitly_quarantined(make_graph):
    p,s,store,_=make_graph();raw=recorded('01_direct','head')
    node=copy.deepcopy(raw['nodes'][0]);node.update(id='external-only',source_file='')
    raw['nodes'].append(node)
    edge=copy.deepcopy(raw['edges'][0]);edge['target']='external-only';raw['edges'].append(edge)
    store.build(p,s,extractor=RecordedExtractor(raw))
    data=json.loads(store.path(p,s).read_text())['raw']
    assert not any(n['id']=='external-only' for n in data['nodes'])
    assert not any(e['target']=='external-only' for e in data['edges'])
    assert {q['reason'] for q in data['quarantine']['records']} >= {'unanchored_source','quarantined_or_unknown_endpoint'}
    assert store.load(p,s).id


def test_irrelevant_graph_collisions_do_not_starve_complete_caller(tmp_path):
    extras={f'noise{i}.py':'def accept(x):\n    return x\n' for i in range(8)}
    extras['client.py']='from app import accept\ndef invoke(x):\n    value = accept(x)\n    return value\n'
    _,_,_,t,qs=setup_case(tmp_path,extras=extras)
    class Graph:
        def query(self,*a,**kw):
            leads=[{'path':path,'line':1} for path in extras if path!='client.py']
            leads.append({'path':'client.py','line':3,'source_path':'client.py','source_symbol':'invoke',
                'target_path':'app.py','target_symbol':'accept','relation':'calls'})
            return LeadResult('partial','unknown','fixture',json.dumps(leads))
    t.impact.graph=Graph()
    t.impact.budget.max_spans=1
    row=retrieve_context_questions(t,qs[:1])[0]
    assert row['observations'][0]['path']=='client.py'
    assert 'return value' in row['observations'][0]['text']
    assert all(e['path']=='client.py' for e in row['lookup']['relationships'])
    assert t.impact.budget.spans==1


def test_missing_graph_edges_fall_back_without_claiming_absence(tmp_path):
    _,_,_,t,qs=setup_case(tmp_path)
    class Graph:
        def query(self,*a,**kw):return LeadResult('partial','missing_edge','fixture','[]')
    t.impact.graph=Graph()
    row=retrieve_context_questions(t,qs[:1])[0]
    assert row['role_status']=='retrieved' and row['observations'][0]['path']=='client.py'
    assert row['lookup']['lexical_status']!='not_requested'
    assert row['analytical_context']=='unestablished'
    assert t.impact.budget.queries<=4


def test_available_material_precedes_unresolved_metadata(tmp_path):
    _,_,_,t,qs=setup_case(tmp_path)
    rows=retrieve_context_questions(t,qs[:1])
    empty=[dict(question=replace(qs[0],unit_id=f'other-{i}').record(),role_status='unresolved',
        reason='missing '+('verbose '*100),observations=[],observation_refs=[]) for i in range(20)]
    for row in empty:t.context_questions[row['question']['id']]=row
    packed=pack_request_context({'units':[],'impact_context':empty+rows},instruction='TEST',tools=t,limit=5000)
    assert packed['impact_context'][0]['observations']==rows[0]['observations']
    assert len('TEST\nPACKAGE\n'+json.dumps(packed))<=5000
    assert packed['context_omissions']['present']


def test_graphify_method_label_uses_exact_source_scope(make_graph):
    p,s,store,_=make_graph('09_identity')
    raw=recorded('09_identity','head')
    # Use actual upstream-shaped method labels; ambiguity must remain explicit.
    for node in raw['nodes']:
        if node.get('label','').endswith('()'):
            node['label']='.'+node['label'].lstrip('.')
    store.build(p,s,extractor=RecordedExtractor(raw))
    from core.repository_knowledge.snapshot_graph import SnapshotGraphProvider
    graph=SnapshotGraphProvider(store,p,s)
    assert graph.query('Run',path='pkg/casefold.py').status=='ambiguous'
    assert graph.query('leaf',path='pkg/a.py').leads


def test_production_roles_precede_test_fanout(tmp_path):
    from core.review.context_selection import schedule_questions
    _,_,_,_,qs=setup_case(tmp_path)
    test=replace(qs[0],unit_id='test-change',path='tests/test_app.py')
    ordered=schedule_questions([test,*qs])
    assert [q.side for q in ordered[:2]]==['head','base']
    assert ordered[-1]==test


def test_graph_selection_preserves_ambiguous_import_targets(tmp_path):
    (tmp_path/'pkg').mkdir();(tmp_path/'src/pkg').mkdir(parents=True)
    _,_,_,t,qs=setup_case(tmp_path,before='from pkg.api import work\ndef run(x):\n    return work(x)\n',
        after='from pkg.api import work\ndef run(x):\n    return work(x, strict=True)\n',
        extras={'pkg/api.py':'def work(x, strict=False):\n    return x\n',
                'src/pkg/api.py':'def work(x, strict=False):\n    return x + 1\n'})
    class Graph:
        def query(self,*a,**kw):
            return LeadResult('partial','unknown','fixture',json.dumps([
                dict(path='app.py',line=3,source_path='app.py',source_symbol='run',target_path=path,
                     target_symbol='work',relation='calls') for path in ['pkg/api.py','src/pkg/api.py']]))
    t.impact.graph=Graph()
    q=next(q for q in qs if q.relation=='callees' and q.side=='head')
    row=retrieve_context_questions(t,[q])[0]
    assert row['role_status']=='ambiguous' and row['reason']=='target_identity_ambiguous'
    assert not row['observation_refs']
