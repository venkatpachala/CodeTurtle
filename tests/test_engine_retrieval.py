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


def test_unstarted_lookup_can_run_after_budget_expansion(tmp_path):
    _, tools = fixture(tmp_path)
    budget = tools.impact.budget
    budget.max_queries = 1
    budget.ceilings = (2, budget.max_spans, budget.max_chars, budget.graph_depth)
    assert budget.reserve()
    assert tools.impact.query('normal', providers='lexical')['lexical_status'] == 'budget_exhausted'
    assert budget.admit(('different-source',), 10)
    assert budget.expand('new evidence')
    actual = tools.impact.query('normal', providers='lexical')
    assert actual['matches'] and budget.queries == 2
    assert tools.impact.query('normal', providers='lexical') == actual
    assert budget.queries == 2


def test_automatic_exploration_ranks_under_shared_retrieval_lock(tmp_path, monkeypatch):
    from core.review import context_selection

    _, _, _, tools, questions = setup_case(tmp_path)
    checked = []
    rank = context_selection.rank_candidates

    def check_lock(*args):
        # A competing thread cannot enter a cache mutation while automatic
        # follow-up is reading the shared observations for a source window.
        from threading import Thread
        acquired = []
        lock = tools.impact._lock

        def try_lock():
            owns = lock.acquire(blocking=False)
            acquired.append(owns)
            if owns:
                lock.release()

        thread = Thread(target=try_lock)
        thread.start()
        thread.join(timeout=2)
        assert acquired == [False]
        checked.append(True)
        return rank(*args)

    monkeypatch.setattr(context_selection, 'rank_candidates', check_lock)
    attempt = context_selection.explore_missing_context(tools, questions, questions[0].unit_id)
    assert checked and attempt['status'] == 'captured'


def test_equivalent_directed_request_reuses_source_in_another_bundle(tmp_path):
    from dataclasses import replace
    from core.input.tools import SnapshotBundleTools
    from core.review.budget import ReviewBudget
    from core.review.source_tools import SourceRequest, explore

    bundle, first = fixture(tmp_path)
    second = SnapshotBundleTools(replace(bundle, id='second'), index=first.index,
                                 provider=first.provider, snapshot=first.snapshot, impact=first.impact)
    second.evidence_view = EvidenceView(second.provider, second.snapshot)
    calls = []
    budget = ReviewBudget()

    def run(tools, line, direction):
        req = SourceRequest.model_validate(request('find_symbol', 'policy.py', 'normal', line=line, direction=direction))
        return explore(tools, req, calls=calls, review_budget=budget, origin='CU-001',
                       question='Which operation handles the value?', capacity=True)

    original = run(first, 1, 'callers')
    repeated = run(first, 2, 'tests')
    reused = run(second, 3, 'callees')
    assert original['result']['status'] == 'captured' and original['attempted']
    assert repeated['result']['error'] == 'duplicate_request'
    assert reused['result'] == original['result'] and reused['reused'] and not reused['attempted']
    assert second.impact.budget.queries == 1
    observation = second.source_observations[reused['result']['observation']['id']]
    assert second.evidence_view.authenticate(observation, ('policy.py',))


def test_proof_packing_keeps_both_operations_when_additional_context_cannot_fit(tmp_path):
    import json
    from core.intent.observations import collect_observations
    from core.review.context_selection import pack_request_context
    from core.agent.semantic import PROVE

    _, _, _, tools, _ = setup_case(tmp_path, extras={'helper.py': '# ' + 'a' * 2000 + '\n'})
    tools.impact.budget.ceilings = (64, 256, 500000, 4)
    observations, _ = collect_observations(tools.provider, tools.snapshot, ('app.py', 'helper.py'))
    primary = [obs for obs in observations if obs.path == 'app.py']
    assert {obs.revision_side for obs in primary} == {'base', 'head'}
    original = {'requirement': {'id': 'R1', 'acceptance_criterion': 'Preserve the default result'}}
    package = {'investigation': {'evidence_admission': {'admitted': True, 'operations': [
        {'observation_id': obs.id, 'side': obs.revision_side} for obs in primary]},
        'obligations': [{'role': 'expectation_authority', 'status': 'available_uninspected'}]},
        'evidence_context': {'original_requirements': [original]},
        'context_observations': [obs.model_dump(mode='json') for obs in observations]}
    packed = pack_request_context(package, instruction=PROVE, tools=tools, stage='semantic_proof', limit=3000)
    assert {obs['id'] for obs in packed['context_observations']} == {obs.id for obs in primary}
    assert len(PROVE + '\nPACKAGE\n' + json.dumps(packed)) <= 3000
    assert packed['evidence_context']['original_requirements'] == [original]
    assert packed['context_omissions']['present']
    assert all(row['required'] for row in tools.context_packing[-1]['omissions'])
    assert {row['path'] for row in tools.context_packing[-1]['omissions']} == {'helper.py'}


def test_decorated_member_keeps_consumer_source_with_unresolved_dispatch(tmp_path):
    from core.review.context_selection import explore_missing_context, mark_request_delivery, pack_request_context
    import json

    body = 'class Adapter(object):\n    @wrapper\n    def send(self, item):\n        return item\n'
    extras = {
        'client.py': 'from app import Adapter as Target\ndef consume(item):\n    sender = Target()\n    return sender.send(item)\n',
        'outer.py': 'from client import consume\ndef upstream(item):\n    return consume(item)\n',
    }
    _, _, _, tools, questions = setup_case(tmp_path, body, body.replace('self, item', 'self, item, option'), extras)
    tools.impact.budget.max_queries = 8
    rows = retrieve_context_questions(tools, questions)
    callers = [row for row in rows if row['question']['role'] == 'caller_contract']
    assert len(callers) == 2
    assert all(row['role_status'] == 'ambiguous' and row['observation_refs'] for row in callers)
    assert all(row['reason'] == 'decorated_member_dispatch_unresolved' for row in callers)
    assert all('return sender.send(item)' in row['observations'][0]['text'] for row in callers)
    assert all(row['source_navigation'][0]['binding_uncertainty'] == 'decorated_member' for row in callers)
    packed = pack_request_context({'impact_context': callers}, instruction='prompt', tools=tools, limit=500)
    assert packed['impact_context'] == [] and packed['context_omissions']['present']
    assert all(row['role_status'] == 'ambiguous' and not row['delivered_to'] for row in callers)
    attempt = explore_missing_context(tools, questions, questions[0].unit_id)
    assert attempt['status'] == 'captured'
    assert tools.source_observations[attempt['new_observation_refs'][0]].path == 'outer.py'
    delivered = pack_request_context({'impact_context': callers}, instruction='prompt', tools=tools)
    mark_request_delivery(tools, 'prompt\nPACKAGE\n' + json.dumps(delivered), 'semantic_discovery')
    assert all(row['delivered_to'] and row['role_status'] == 'ambiguous' for row in callers)


def test_candidate_cap_shares_space_across_providers_and_keeps_overlap(tmp_path):
    import json
    from types import SimpleNamespace
    from core.repository_knowledge.snapshot_graph import LeadResult

    _, tools = fixture(tmp_path)
    graph_rows = [{"path": "other.py", "line": n, "artifact_id": "graph", "relation": "calls"}
                  for n in range(1, 46)]
    graph_rows.insert(0, {"path": "policy.py", "line": 1, "artifact_id": "graph", "relation": "defines"})
    tools.impact.graph = SimpleNamespace(query=lambda *a, **k: LeadResult(
        "partial", "missing endpoints", "graph", json.dumps(graph_rows)))
    tools.impact._lexical["head"] = SimpleNamespace(search=lambda *a, **k: {
        "status": "success", "matches": [{"path": "client.py", "line": 1}, {"path": "policy.py", "line": 1}],
    })
    result = tools.impact.query("normal", capture_previews=False)
    rows = {(row["path"], row["line"]): row for row in result["matches"]}
    assert len(rows) == 40
    assert rows[("client.py", 1)]["origins"] == ["lexical"]
    assert rows[("policy.py", 1)]["origins"] == ["graph", "lexical"]
    assert rows[("policy.py", 1)]["relationships"] == [graph_rows[0]]
    assert result["truncated"]


def test_structural_test_beats_generic_graph_neighbor(tmp_path):
    import json
    from types import SimpleNamespace
    from core.repository_knowledge.snapshot_graph import LeadResult

    _, snapshot, _, tools, _ = setup_case(tmp_path, extras={
        "test_generic.py": "def test_accept_label():\n    assert 'accept'\n",
        "test_contract.py": "from app import accept as invoke\ndef test_result():\n    assert invoke(2) == 2\n",
    })
    tools.evidence_view = EvidenceView(tools.provider, snapshot)
    tools.impact.graph = SimpleNamespace(query=lambda *a, **k: LeadResult(
        "partial", "navigation", "graph", json.dumps([
            {"path": "test_generic.py", "line": 2, "artifact_id": "graph", "relation": "calls"},
        ])))
    result = ask(tools, request("find_related_tests", "app.py", "accept"))
    assert result["observation"]["path"] == "test_contract.py"
    assert result["provenance"]["origin"] == "native_python"
    assert result["applicability"] == "unestablished"
    assert any(item["path"] == "test_generic.py" for item in result["locations"])


def test_contract_search_preserves_selected_side_and_no_automatic_authority(tmp_path):
    from tests.test_input_snapshot import git
    from core.input.snapshot import GitSnapshotProvider

    _, _, _, tools, _ = setup_case(tmp_path, extras={
        "CHANGES.rst": "Compatibility\n=============\nThe previous fallback remains stable.\n",
    })
    base = tools.snapshot.base_sha
    (tmp_path / "CHANGES.rst").write_text("Compatibility\n=============\nThe new fallback is intentional.\n")
    git(tmp_path, "commit", "-am", "document behavior")
    provider = GitSnapshotProvider(tmp_path)
    snapshot = provider.resolve(base)
    from core.input.tools import SnapshotBundleTools
    from core.repository_knowledge.snapshot_graph import SnapshotLeadRetrieval
    from core.verification.diff_index import build_diff_index

    fresh = SnapshotBundleTools(tools.bundle, index=build_diff_index(provider.diff(snapshot)),
                                provider=provider, snapshot=snapshot, impact=SnapshotLeadRetrieval(provider, snapshot))
    fresh.evidence_view = EvidenceView(provider, snapshot)
    result = ask(fresh, request("find_contracts", "", "fallback is intentional"))
    assert result["observation"]["path"] == "CHANGES.rst"
    assert result["observation"]["revision_sha"] == snapshot.head_sha
    assert result["file_changed"] and result["authority"] == "context_only"
    missing = ask(fresh, request("find_contracts", "", "fallback is intentional", side="base"))
    assert missing["status"] == "unavailable"


def test_overlapping_graph_metadata_cannot_exhaust_lexical_source_budget(tmp_path):
    import json
    from types import SimpleNamespace
    from core.repository_knowledge.snapshot_graph import LeadResult

    _, tools = fixture(tmp_path)
    edge = {"path": "policy.py", "line": 1, "artifact_id": "graph", "relation": "calls",
            "source_symbol": "x" * 2000}
    tools.impact.graph = SimpleNamespace(query=lambda *a, **k: LeadResult(
        "partial", "graph lead", "graph", json.dumps([edge])))
    tools.impact.budget.max_chars = 1000
    result = tools.impact.query("normal")
    witness, = result["matches"]
    assert witness["path"] == "policy.py"
    assert witness["origins"] == ["lexical"] and not witness["relationships"]
    assert witness["observation_id"] in tools.impact.observations
    assert result["truncated"] and tools.impact.budget.spans == 1
