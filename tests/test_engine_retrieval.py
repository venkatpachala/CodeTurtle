import ast
from concurrent.futures import ThreadPoolExecutor
import pytest
from tests.test_repository_exploration import fixture, request, ask
from tests.test_context_questions import setup_case
from core.review.context_selection import retrieve_context_questions
from core.review.evidence_transport import EvidenceView


def test_combined_and_development_budget():
    from config import Settings
    from core.repository_knowledge.retrieval_profile import retrieval_mode, development_budget
    config = Settings(retrieval_profile='combined')
    assert retrieval_mode(config) == 'graph_assisted'
    b = development_budget(config)
    assert (b.max_queries, b.max_spans, b.max_chars) == (16,80,100000)
    for i in range(16):
        assert b.reserve()
    assert not b.expand('empty')
    assert b.admit(('new',),200)
    assert b.expand('missing_caller') and b.max_queries == 32
    assert not b.expand('duplicate')
    assert b.admit(('new',),200) and not b.expand('still_duplicate')


def test_concurrent_cached_literal_work(tmp_path):
    _, t = fixture(tmp_path)
    with ThreadPoolExecutor(4) as pool:
        rows=list(pool.map(lambda _:t.impact.search_literal('normal'),range(12)))
    assert all(r['matches'] for r in rows)
    assert t.impact.budget.queries==1


@pytest.mark.parametrize('override',[False,True])
def test_single_inheritance_is_a_lead_only(tmp_path,override):
    before='class Channel:\n    def send(self, value): return value\n'
    body='    def send(self, value): return None' if override else '    pass'
    client=f'from app import Channel as Base\nclass Local(Base):\n{body}\ndef run(x):\n    channel = Local()\n    return channel.send(x)\n'
    _,_,_,t,qs=setup_case(tmp_path,before,before.replace('value):','value, mode):'),{'client.py':client})
    rows=retrieve_context_questions(t,qs)
    assert all(bool(r['observation_refs']) != override for r in rows if r['question']['symbol']=='Channel.send')
    assert any(r['question']['symbol']=='Channel.send' for r in rows)


@pytest.mark.parametrize('tool,path,query,line',[
 ('find_symbol','app.py','accept',1),('compare_signatures','app.py','accept',1),
 ('find_callers','app.py','accept',1),('find_callees','client.py','submit',3),
 ('resolve_import','client.py','checked',1),('find_related_tests','app.py','accept',1),
 ('resolve_receiver','consumer.py','s.check',4)])
def test_structural_navigation(tmp_path,tool,path,query,line):
    _,s,_,t,_=setup_case(tmp_path,extras={'client.py':'from app import accept as checked\ndef submit(x):\n    return checked(x)\n',
       'test_app.py':'from app import accept\ndef test_value(): assert accept(1)\n',
       'other.py':'class Service:\n    def check(self,x): return x\n',
       'consumer.py':'from other import Service\ndef submit(x):\n    s=Service()\n    return s.check(x)\n'})
    t.evidence_view=EvidenceView(t.provider,s)
    r=ask(t,request(tool,path,query,line=line))
    assert r['status']=='captured',r
    o=r['observation']
    assert t.evidence_view.authenticate(t.source_observations[o['id']],(o['path'],))
    assert r['revision_sha']==s.head_sha and r['authority']=='context_only'
    if tool=='compare_signatures':
        assert r['comparison']['added']==['strict']
    if tool=='resolve_receiver':assert o['path']=='other.py'
    if tool=='find_callees':assert o['path']=='app.py'
    if tool=='find_callers':assert o['path']=='client.py'


def test_conflicting_sibling_does_not_hide_operation(tmp_path):
    from core.intelligence.changes import build_change_context
    from tests.test_repository_delivery import OVERLOAD
    other='class Options:\n    @property\n    def name(self): return self._v\n    @name.setter\n    def name(self,v): self._v=v\n'
    p,s,b,t,q=setup_case(tmp_path,OVERLOAD+other,OVERLOAD.replace('default=None','strict=False, default=None')+other)
    context=build_change_context(p,s,['app.py'])
    assert any(c.symbol=='Parser.parse' and c.signature_changed for c in context.changes)
    assert any('Options.name' in reason for reason in context.unresolved_context)
