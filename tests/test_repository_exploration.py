"""Bounded semantic source navigation with scripted responses and inert Git blobs."""
import json
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from core.agent.bundle_agent import BundleAgent
from core.agent.semantic import _assessment_schema
from core.gateway.providers.openai_provider import build_body
from core.intelligence.changes import compare_python
from core.repository_knowledge.snapshot_graph import LeadResult
from core.review.budget import ReviewBudget
from core.review.evidence_transport import EvidenceView
from core.review.source_tools import SourceRequest, explore
from tests.test_context_questions import setup_case
from tests.test_repository_delivery import OVERLOAD
from tests.test_semantic_review import assessment


def request(tool="read_source", path="policy.py", query="", side="head", **kwargs):
    return dict(tool=tool, path=path, query=query, line=1, side=side, direction="callers") | kwargs


def fixture(tmp_path):
    _, _, b, t, _ = setup_case(tmp_path, extras={
        "policy.py": "def normal(value):\n    return value or 17\n",
        "secret.py": "DO_NOT_RETURN = True\n",
    })
    t.evidence_view = EvidenceView(t.provider, t.snapshot)
    return b, t


def ask(t, payload):
    return explore(t, SourceRequest.model_validate(payload), calls=[], review_budget=ReviewBudget(),
                   origin="CU-001", question="What is the contract?", capacity=True)["result"]


@pytest.mark.parametrize("payload", [
    request(path="../app.py"), request(path="/etc/passwd"), request(path="secret.py"),
    request(path="vendor/lib.py"), request(line=True), request(side="HEAD~1"),
    request(tool="execute"), request(command="anything"), request("search_code", "", "invalid\nquery"),
])
def test_closed_request_schema(payload):
    with pytest.raises(ValidationError):
        SourceRequest.model_validate(payload)


@pytest.mark.parametrize("payload", [request("read_source"), request("resolve_symbol", "policy.py", "normal"),
                                     request("search_code", "", "normal")])
def test_unchanged_source_is_pinned(tmp_path, payload):
    _, t = fixture(tmp_path)
    (tmp_path / "policy.py").write_text("uncommitted content")
    answer = ask(t, payload)
    o = answer["observation"]
    assert o["revision_sha"] == t.snapshot.head_sha and "return value or 17" in o["text"]
    assert t.evidence_view.authenticate(t.source_observations[o["id"]], ("policy.py",))
    assert answer["authority"] == "context_only"


def test_diff_side_and_implementation_identity(tmp_path):
    _, s, _, t, qs = setup_case(tmp_path, OVERLOAD, OVERLOAD.replace("default=None", "mode=None, default=None"))
    t.evidence_view = EvidenceView(t.provider, s)
    assert {q.symbol for q in qs} == {"Parser.parse"}
    response = ask(t, request("resolve_symbol", "app.py", "Parser.parse", side="base"))
    assert response["declarations"] == [(3, 4), (5, 6)]
    o = response["observation"]
    assert (o["start_line"], o["end_line"], o["revision_sha"]) == (7, 8, s.revision("base"))
    assert "mode=" not in o["text"]
    diff = ask(t, request("read_diff", "app.py", side="head"))
    assert diff["diff_sha256"] == s.diff_sha256 and "+    def parse" in diff["diff"]


@pytest.mark.parametrize("prefix", ["", "from unrelated import overload\n",
                                    "from typing import overload\noverload = unknown\n"])
def test_unknown_or_shadowed_decorators_are_not_typing_stubs(prefix):
    with pytest.raises(ValueError, match="duplicate"):
        compare_python("f.py", None, (prefix + "@overload\ndef f(x): ...\ndef f(x): return x\n").encode())


def test_declaration_only_edit_selects_unchanged_runtime_method(tmp_path):
    _, _, _, _, qs = setup_case(tmp_path, OVERLOAD, OVERLOAD.replace("item: str", "item: object"))
    assert {(q.side, q.symbol) for q in qs} == {("base", "Parser.parse"), ("head", "Parser.parse")}


def test_graph_module_import_is_a_source_lead(tmp_path):
    _, t = fixture(tmp_path)
    def graph(symbol, **kwargs):
        assert (symbol, kwargs["kind"], kwargs["side"]) == ("<module>", "imports", "head")
        return LeadResult("partial", "inferred", "artifact", json.dumps([
            {"path": "client.py", "line": 1, "relation": "imports", "target_path": "app.py"}]))
    t.impact.graph = SimpleNamespace(query=graph)
    result = ask(t, request("graph_neighbors", "client.py", "<module>", direction="imports"))
    assert result["status"] == "denied"  # unlisted module cannot be opened
    assert "observation" not in result


def test_discovery_find_then_read_then_stop(tmp_path):
    b, t = fixture(tmp_path)
    packets = []
    def respond(prompt):
        packets.append(json.loads(prompt.split("\nPACKAGE\n")[1]))
        row = assessment(b.units[0].id)
        if len(packets) <= 2:
            row["missing_evidence"] = ["Which fallback does the policy define?"]
            row["source_request"] = request("find_file", "", "policy") if len(packets) == 1 else request()
        return json.dumps({"assessments": [row]})
    agent = BundleAgent(llm=respond, discovery_protocol="semantic", max_steps=4)
    agent.budget = ReviewBudget()
    result = agent.run_result(b, t)
    assert len(packets) == agent.budget.calls == 3
    assert packets[1]["source_results"][0]["result"]["paths"] == ["policy.py"]
    assert "return value or 17" in packets[2]["source_results"][1]["result"]["observation"]["text"]
    assert all(c["delivered"] for c in result.tool_calls)
    assert t.impact.budget.queries == 4 and not result.candidates


@pytest.mark.parametrize("mode", ["duplicate", "no_step", "unavailable", "budget"])
def test_failed_or_exhausted_navigation_retains_obligation(tmp_path, mode):
    b, t = fixture(tmp_path)
    row = assessment(b.units[0].id)
    row["missing_evidence"] = ["Which fallback does the policy define?"]
    row["source_request"] = request(path="missing.py" if mode == "unavailable" else "policy.py")
    if mode == "budget":
        t.impact.budget.max_queries = 0
    agent = BundleAgent(llm=lambda _: json.dumps({"assessments": [row]}), discovery_protocol="semantic",
                        max_steps=1 if mode == "no_step" else 4)
    result = agent.run_result(b, t)
    assert result.status == "PARTIAL" and not result.candidates
    assert result.request_attempts == (2 if mode in {"duplicate","unavailable"} else 1)
    assert result.tool_calls[-1]["result"]["error"] and not result.tool_calls[-1]["delivered"]
    assert result.contract_assessments[0]["missing_evidence"]


@pytest.mark.parametrize("when", ["discovery", "investigation"])
def test_lead_and_unresolved_proof_can_request_an_independent_contract(tmp_path, when):
    b, t = fixture(tmp_path)
    seen = []
    def respond(prompt):
        packet = json.loads(prompt.split("\nPACKAGE\n")[1])
        seen.append(packet)
        if "units" in packet:
            row = assessment(b.units[0].id, regression=True)
            row["hypothesis"]["symbol"] = "accept"
            if when == "discovery":
                row.update(source_request=request(), missing_evidence=["What does the policy require?"])
            return json.dumps({"assessments": [row]})
        return json.dumps(dict(conclusion="unresolved", reason="authority unavailable", base=None, head=None,
                               missing_evidence=["What does the policy require?"],
                               source_request=request() if "source_results" not in packet else None))
    agent = BundleAgent(llm=respond, discovery_protocol="semantic", max_steps=4)
    agent.budget = ReviewBudget()
    result = agent.run_result(b, t)
    assert len(result.hypotheses) == 1 and not result.candidates
    assert result.proof_runs[0]["evidence_admission"]["admitted"]
    assert agent.budget.calls_by_lane["investigation"] == (2 if when == "investigation" else 1)
    assert "return value or 17" in seen[-1]["source_results"][0]["result"]["observation"]["text"]
    assert result.proof_runs[0]["investigation"]["disposition"] == "unresolved"


def test_actual_provider_schema_offers_closed_navigation():
    body = build_body("offline", model="gpt-6.2-sol", max_output_tokens=1100, effort="low",
                      response_schema=_assessment_schema(["CU-001"]))
    definitions = body["text"]["format"]["schema"]["$defs"]
    tools = definitions["SourceRequest"]
    assert tools["additionalProperties"] is False
    assert set(tools["properties"]["tool"]["enum"]) == {
        "find_file", "search_code", "read_source", "read_diff", "graph_neighbors", "resolve_symbol",
        "find_symbol", "find_callers", "find_references", "find_callees", "resolve_import", "resolve_receiver",
        "compare_signatures", "find_related_tests", "find_contracts", "find_value_consumers", "trace_value_origin"}


def test_literal_search_and_document_read_are_bounded(tmp_path):
    b,t=fixture(tmp_path)
    result=ask(t,request('search_code','','return value or'))
    assert result['status']=='captured' and 'return value or 17' in result['observation']['text']
    assert t.impact.budget.queries==1


def test_graph_definition_identity_excludes_only_typing_stubs():
    from core.repository_knowledge.snapshot_graph import definitions
    spans=definitions(OVERLOAD)
    assert ('Parser.parse',7,8) in spans
    assert not any(name=='Parser.parse' and first<7 for name,first,last in spans)
    assert len([r for r in definitions('def f(): pass\ndef f(): pass\n') if r[0]=='f'])==2


def test_source_result_does_not_displace_fitting_required_roles(tmp_path):
    from core.review.context_selection import retrieve_context_questions,pack_request_context
    _,_,_,t,qs=setup_case(tmp_path,extras={'client.py':'from app import accept\ndef use(x):\n    return accept(x)\n'})
    t.evidence_view=EvidenceView(t.provider,t.snapshot)
    rows=retrieve_context_questions(t,qs)
    base={'units':[],'impact_context':rows}
    first=pack_request_context(base,instruction='TEST',tools=t)
    limit=len('TEST\nPACKAGE\n'+json.dumps(first))+60
    nav={'id':'NAV-test','question':'material contract','result':{'text':'x'*4000}}
    t.navigation_packets={nav['id']:json.dumps(nav,sort_keys=True)}
    second=pack_request_context(dict(base,source_results=[nav]),instruction='TEST',tools=t,limit=limit)
    retained=lambda p:{o['id'] for r in p['impact_context'] for o in r.get('observations',[])}
    assert retained(first) and retained(first)==retained(second)
    assert not second.get('source_results') and second['context_omissions']['present']
    assert any(o['reason']=='navigation_request_omission' for o in t.context_packing[-1]['omissions'])


def test_failed_read_is_delivered_and_corrected_without_budget_reset(tmp_path):
    b,t=fixture(tmp_path);packets=[]
    def respond(prompt):
        packet=json.loads(prompt.split('\nPACKAGE\n')[1]);packets.append(packet)
        row=assessment(b.units[0].id)
        if len(packets)<3:
            row['missing_evidence']=['Read the applicable source contract.']
            row['source_request']=request(path='missing.py' if len(packets)==1 else 'policy.py')
        return json.dumps({'assessments':[row]})
    result=BundleAgent(llm=respond,discovery_protocol='semantic',max_steps=4).run_result(b,t)
    assert len(packets)==3
    assert packets[1]['source_results'][0]['result']['status']=='denied'
    assert packets[2]['source_results'][1]['result']['status']=='captured'
    assert all(c['delivered'] for c in result.tool_calls)
    assert t.impact.budget.queries==4


def test_documentation_is_read_only_context_not_requirement_authority(tmp_path):
    p,s,b,t,_=setup_case(tmp_path,extras={'contract.md':'Public operations preserve the supplied fallback.\n'})
    t.evidence_view=EvidenceView(p,s)
    result=ask(t,request('read_source','contract.md'))
    assert result['authority']=='context_only' and result['status']=='captured'
    assert 'supplied fallback' in result['observation']['text']


def test_real_runtime_model_request_reaches_repository_tool(tmp_path,monkeypatch):
    from core.runtime.review_runtime import ReviewRuntime
    from config import settings
    p,s,*_=setup_case(tmp_path,extras={'policy.py':'def contract(x):\n    return x or 17\n'})
    monkeypatch.setattr(settings,'retrieval_profile','lexical')
    seen=[]
    agent=BundleAgent(discovery_protocol='semantic')
    def respond(prompt,schema,*,stage,max_tokens):
        package=json.loads(prompt.split('\nPACKAGE\n',1)[1]);seen.append(package)
        rows=[assessment(u['unit_id']) for u in package['units']]
        if len(seen)==1:
            rows[0].update(missing_evidence=['Read the applicable policy.'],source_request=request())
        return json.dumps({'assessments':rows})
    monkeypatch.setattr(agent,'_complete',respond)
    context=SimpleNamespace(review_snapshot=s,input_provider=p,files_changed=['app.py'],full_diff=p.diff(s),
                            pr_base_sha=s.base_sha,pr_head_sha=s.head_sha)
    result=ReviewRuntime(agent=agent).run(context)
    assert len(seen)==2 and 'return x or 17' in seen[1]['source_results'][0]['result']['observation']['text']
    assert result.agent_runs[0]['tool_calls'][-1]['delivered']
    assert not result.findings


def test_nav_omission_at_exact_packet_limit_has_no_empty_field_overflow(tmp_path):
    from core.review.context_selection import pack_request_context
    _,t=fixture(tmp_path)
    base={'units':[],'impact_context':[]}
    packed=pack_request_context(base,instruction='TEST',tools=t)
    limit=len('TEST\nPACKAGE\n'+json.dumps(packed))
    nav={'id':'NAV-cap','question':'lookup','result':{'text':'x'*4000}}
    t.navigation_packets={nav['id']:json.dumps(nav,sort_keys=True)}
    result=pack_request_context(dict(base,source_results=[nav]),instruction='TEST',tools=t,limit=limit)
    assert len('TEST\nPACKAGE\n'+json.dumps(result))<=limit
    assert not result.get('source_results') and result['context_omissions']['present']


def test_search_omissions_survive_complete_first_source_capture(tmp_path,monkeypatch):
    _,t=fixture(tmp_path)
    from core.review.context_selection import ensure_retrieval
    retrieval=ensure_retrieval(t)
    def search(query,*,side):
        assert retrieval.budget.reserve()
        return {'matches':[{'path':'policy.py','line':1} for _ in range(9)],'truncated':True}
    monkeypatch.setattr(retrieval,'search_literal',search)
    result=ask(t,request('search_code','','normal'))
    assert result['status']=='captured' and result['omitted']
    assert len(result['locations'])==6


def test_cancelled_lookup_does_not_start_source_work(tmp_path):
    _,t=fixture(tmp_path);budget=ReviewBudget();budget.cancel()
    result=explore(t,SourceRequest.model_validate(request()),calls=[],review_budget=budget,
                   origin='CU-001',question='Read the policy.',capacity=True)
    assert result['result']['status']=='deferred' and not result['attempted']
    assert t.impact.budget.queries==0


@pytest.mark.parametrize("tool", ["read_source", "find_callers"])
def test_repeated_discovery_feedback_leaves_turn_for_unseen_unit(tmp_path, tool):
    from tests.test_semantic_review import unit

    _, snapshot, bundle, tools, _ = setup_case(tmp_path, extras={
        "policy.py": "def normal(value):\n    return value or 17\n",
        "client.py": "from app import accept\ndef submit():\n    return accept(1)\n",
    })
    tools.evidence_view = EvidenceView(tools.provider, snapshot)
    lookup = request() if tool == "read_source" else request("find_callers", "app.py", "accept")
    bundle.units = [unit(f"CU-{i:03d}") for i in range(1, 6)]
    bundle.change_context = {}
    wire = []

    def respond(prompt):
        packet = json.loads(prompt.split("\nPACKAGE\n")[1])
        ids = [item["unit_id"] for item in packet["units"]]
        wire.append(ids)
        rows = []
        for uid in ids:
            row = assessment(uid)
            if uid in {"CU-001", "CU-003"} and not packet.get("source_results"):
                row.update(source_request=lookup, missing_evidence=["What supports this behavior?"])
            rows.append(row)
        return json.dumps({"assessments": rows})

    agent = BundleAgent(llm=respond, discovery_protocol="semantic", max_steps=4)
    agent.budget = ReviewBudget()
    result = agent.run_result(bundle, tools)
    assert wire == [["CU-001", "CU-002"], ["CU-001"], ["CU-003", "CU-004"], ["CU-005"]]
    original, duplicate = result.tool_calls
    assert original["delivered"] and not duplicate["delivered"]
    assert duplicate["lifecycle"]["delivery_reason"] == "identical_feedback_already_delivered"
    assert duplicate["lifecycle"]["queries"] == 0
    assert next(row for row in result.contract_assessments if row["unit_id"] == "CU-003")["missing_evidence"]
