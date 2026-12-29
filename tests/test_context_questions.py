"""Generalized role, provenance, admission and replay contracts for original03A."""
from dataclasses import FrozenInstanceError, replace
import json
import pytest
from tests.test_03a_context_selection import case
from tests.test_gateway_http import ollama_server
from core.review.context_selection import (ContextQuestion, plan_context_questions,
    retrieve_context_questions, packet_for_request, mark_request_delivery,
    initialize_questions, question_records, validate_question_records)
from core.repository_knowledge.snapshot_graph import SnapshotLeadRetrieval
from core.review.context_health import replay_context_work


def setup_case(tmp_path, before=None, after=None, extras=None):
    if extras is None:
        extras = {'client.py':'from app import accept as checked\ndef submit(x):\n    return checked(x)\n'}
    p,s,b,t,_=case(tmp_path,before or 'def accept(x):\n    return x\n',
        after or 'def accept(x, strict=False):\n    return x\n', extras)
    t.impact=SnapshotLeadRetrieval(p,s,changed_paths=b.paths)
    qs=plan_context_questions(b.units,b.change_context,snapshot=s,index=t.index)
    initialize_questions(t,qs)
    return p,s,b,t,qs


def test_question_identity_is_immutable_and_side_bound(tmp_path):
    _,s,b,t,qs=setup_case(tmp_path)
    q=qs[0]
    with pytest.raises(FrozenInstanceError):q.side='base'
    assert q.id!=replace(q,side='base',revision_sha=s.base_sha).id
    assert q.record()['unit_id']==b.units[0].id
    with pytest.raises(ValueError):replace(q,call_span=(5,2))
    with pytest.raises(ValueError):plan_context_questions(b.units,dict(b.change_context,snapshot_id='foreign'),snapshot=s,index=t.index)


def test_alias_unchanged_caller_is_captured_but_not_semantic_proof(tmp_path):
    _,s,b,t,qs=setup_case(tmp_path)
    rows=retrieve_context_questions(t,qs)
    assert {r['question']['side'] for r in rows}=={'base','head'}
    assert all(r['role_status']=='retrieved' for r in rows)
    assert all(r['observations'][0]['path']=='client.py' for r in rows)
    assert all(r['analytical_context']=='unestablished' and r['semantic_correctness']=='not_verified' for r in rows)
    packets=packet_for_request(rows,stage='semantic_discovery',remaining=20000)
    assert all(not r['delivered_to'] for r in rows)
    mark_request_delivery(t,'prefix\nPACKAGE\n'+json.dumps({'impact_context':packets}),'semantic_discovery')
    assert all(r['role_status']=='fulfilled' for r in rows)
    assert all(r['observations'][0]['revision_sha']==s.revision(r['question']['side']) for r in rows)


def test_definition_only_lookup_never_fulfills_caller_role(tmp_path):
    _,_,_,t,qs=setup_case(tmp_path,extras={'other.py':'def unrelated(x):\n    return x\n'})
    rows=retrieve_context_questions(t,qs)
    assert any(r['lookup_status']!='unavailable' for r in rows)
    assert all(r['role_status']=='unresolved' and not r['observation_refs'] for r in rows)


def test_changed_outgoing_question_rejects_unchanged_helper(tmp_path):
    _,_,_,t,qs=setup_case(tmp_path,
        'from helpers import audit, normalize\ndef process(x):\n    audit(x)\n    return normalize(x)\n',
        'from helpers import audit, normalize\ndef process(x):\n    audit(x)\n    return normalize(x, strict=True)\n',
        {'helpers.py':'def audit(x):\n    return "UNRELATED_HELPER"\ndef normalize(x, strict=False):\n    return "REQUIRED_HELPER"\n'})
    assert any(q.callee=='normalize' and q.call_span==(4,4) for q in qs)
    assert all(q.callee in {'', 'normalize'} for q in qs)
    rows=retrieve_context_questions(t,qs)
    text=json.dumps([r['observations'] for r in rows])
    assert 'REQUIRED_HELPER' in text and 'UNRELATED_HELPER' not in text


@pytest.mark.parametrize('invocation',['handler(x)','getattr(service, name)(x)'])
def test_unknown_receiver_and_dynamic_call_remain_unresolved(tmp_path,invocation):
    _,_,_,t,qs=setup_case(tmp_path,
        'def route(handler, service, name, x):\n    return x\n',
        f'def route(handler, service, name, x):\n    return {invocation}\n')
    rows=retrieve_context_questions(t,qs)
    assert rows and all(r['role_status'] in {'unresolved','ambiguous'} for r in rows)
    assert all(not r['observation_refs'] for r in rows)


def test_cached_questions_preserve_roles_without_resetting_budget(tmp_path):
    _,_,_,t,qs=setup_case(tmp_path)
    first=retrieve_context_questions(t,qs)
    used=t.impact.budget.queries
    again=retrieve_context_questions(t,qs)
    assert again==first and t.impact.budget.queries==used==4
    extra=replace(qs[0],unit_id='another-unit')
    rows=retrieve_context_questions(t,[extra])
    assert rows[0]['role_status']=='retrieved' and rows[0]['capture_status']=='reused'
    assert rows[0]['observation_refs']==first[0]['observation_refs']
    assert len(question_records(t))==3 and t.impact.budget.queries==used


def test_packet_clipping_and_forgery_never_mark_delivery(tmp_path):
    _,_,_,t,qs=setup_case(tmp_path)
    rows=retrieve_context_questions(t,qs[:1])
    packets=packet_for_request(rows,stage='semantic_discovery',remaining=0)
    assert packets==[] and rows[0]['role_status']=='clipped'
    mark_request_delivery(t,'x\nPACKAGE\n'+json.dumps({'impact_context':packets}),'semantic_discovery')
    assert not rows[0]['delivered_to']
    packet=dict(rows[0],observations=[dict(rows[0]['observations'][0],text='forged')])
    mark_request_delivery(t,'x\nPACKAGE\n'+json.dumps({'impact_context':[packet]}),'semantic_discovery')
    assert not rows[0]['delivered_to']


def test_full_question_checkpoint_recaptures_and_tamper_is_rejected(tmp_path):
    _,_,b,t,qs=setup_case(tmp_path)
    retrieve_context_questions(t,qs)
    record={'admission':[{'unit_id':u.id,'selected':True} for u in b.units],
            'context_questions':question_records(t)}
    assert validate_question_records(t,record)
    used=t.impact.budget.queries
    with pytest.raises(ValueError,match='recapture'):replay_context_work(t,record)
    assert t.impact.budget.queries==used
    record['context_questions'][0]['question']['side']='wrong'
    assert not validate_question_records(t,record)
    with pytest.raises(ValueError,match='identity'):replay_context_work(t,record)


def test_nested_owner_is_innermost_qualified_method(tmp_path):
    _,_,_,_,qs=setup_case(tmp_path,
        'class Packet:\n    class Codec:\n        def encode(self, x):\n            return x\n',
        'class Packet:\n    class Codec:\n        def encode(self, x, strict=False):\n            return x\n')
    assert {q.symbol for q in qs}=={'Packet.Codec.encode'}


def test_module_definition_rebinding_cannot_supply_imported_caller_role(tmp_path):
    _,_,_,t,qs=setup_case(tmp_path,extras={'client.py':
        'from app import accept\ndef accept(x):\n    return x\ndef submit(x):\n    return accept(x)\n'})
    rows=retrieve_context_questions(t,qs)
    assert all(not r['observation_refs'] and r['role_status']=='unresolved' for r in rows)


def test_omission_metadata_cannot_overflow_or_evict_admitted_witness(tmp_path):
    _,_,_,t,qs=setup_case(tmp_path)
    rows=retrieve_context_questions(t,qs)
    repeated=[dict(rows[1],question=dict(rows[1]['question'],id='extra-'+str(n))) for n in range(100)]
    cap=len(json.dumps(rows[0]))+200
    packets=packet_for_request([rows[0],*repeated],stage='semantic_discovery',remaining=cap)
    assert len(json.dumps(packets))<=cap
    assert packets[0]['observations'] and all(r['role_status']=='clipped' for r in repeated)


def test_planned_role_reaches_proof_without_widening_verification_requirements(tmp_path,ollama_server):
    from core.agent.bundle_agent import BundleAgent
    from core.intent.observations import collect_observations
    from core.review.evidence_transport import EvidenceView
    from tests.test_semantic_review import assessment, proof_for
    p,s,b,t,qs=setup_case(tmp_path,
        'def request():\n    method = "GET"\n    return method\n',
        'def request(strict=False):\n    method = "POST"\n    return method\n',
        {'client.py':'from app import request\ndef submit():\n    return request()\n'})
    t.evidence_view=EvidenceView(p,s)
    captures,_=collect_observations(p,s,('app.py',))
    t.evidence_view.register(captures)
    t.source_observations.update({o.id:o for o in captures})
    calls=[]
    def respond(prompt):
        package=json.loads(prompt.split('\nPACKAGE\n',1)[1]);calls.append(package)
        if 'units' in package:
            row=assessment(b.units[0].id,regression=True)
            return json.dumps({'assessments':[row]})
        from pathlib import Path
        from tests.artifact_root import artifact_root
        (artifact_root()/'proof-package.json').write_text(json.dumps(package,indent=2))
        assert any(o['path']=='client.py' for r in package['contract_context'] for o in r['observations'])
        assert b.units[0].path=='app.py'
        assert all(ref['path']=='app.py' for ref in package['evidence_context']['source_observation_refs'])
        return json.dumps(proof_for(prompt))
    requests,state=ollama_server
    state['respond']=respond
    result=BundleAgent(discovery_protocol='semantic',max_steps=2).run_result(b,t)
    assert len(requests)==2
    from pathlib import Path
    from tests.artifact_root import artifact_root
    (artifact_root()/'proof-sdk-requests.json').write_text(json.dumps(requests,indent=2))
    assert len(calls)==2 and result.candidates, result.to_dict()
    assert any('semantic_proof' in r['delivered_to'] for r in result.context_questions)


def test_unsupported_rule_preserves_bounded_generic_context_without_role_discharge(tmp_path):
    # A body edit asks for callers. With no caller file, that question stays open.
    _,_,_,t,qs=setup_case(tmp_path,'def accept(x):\n    return x\n','def accept(x):\n    return x + 1\n',extras={})
    rows=retrieve_context_questions(t,qs)
    assert rows and all(row['question']['relation']=='callers' for row in rows)
    assert all(row['question']['reason']=='body_change_caller_contract' for row in rows)
    assert all(row['role_status'] in {'unresolved','ambiguous'} and not row['observation_refs'] for row in rows)
    assert all(row['semantic_correctness']=='not_verified' for row in rows)
    assert t.impact.budget.queries<=4


@pytest.mark.parametrize('binding',['def accept(x):\n        return x','import other as accept'])
def test_local_binding_cannot_discharge_global_caller_role(tmp_path,binding):
    _,_,_,t,qs=setup_case(tmp_path,extras={'client.py':
        'from app import accept\ndef submit(x):\n    '+binding+'\n    return accept(x)\n'})
    assert all(not r['observation_refs'] for r in retrieve_context_questions(t,qs))


def test_enclosing_parameter_shadow_remains_unresolved(tmp_path):
    _,_,_,t,qs=setup_case(tmp_path,extras={'client.py':
        'from app import accept\ndef factory(accept):\n    def submit(x):\n        return accept(x)\n    return submit\n'})
    assert all(not r['observation_refs'] for r in retrieve_context_questions(t,qs))


def test_provider_diagnostics_yield_to_authenticated_role_source(tmp_path):
    from core.review.context_selection import pack_request_context

    _, _, _, tools, questions = setup_case(tmp_path)
    rows = retrieve_context_questions(tools, questions[:1])
    row, = rows
    row["lookup"]["relationships"] = [{"artifact_id": "fixture", "note": "x" * 2500}]
    package = {"impact_context": rows}
    packed = pack_request_context(package, instruction="review", tools=tools, limit=2200)
    sent, = packed["impact_context"]
    assert sent["observations"] == row["observations"]
    assert "lookup" not in sent and row["lookup"]["relationships"]
    assert tools.context_packing[-1]["omissions"][0]["reason"] == "provider_diagnostics_omitted_for_source"
    mark_request_delivery(tools, "review\nPACKAGE\n" + json.dumps(packed), "semantic_discovery")
    assert row["role_status"] == "fulfilled"


def test_earlier_provider_metadata_cannot_displace_later_role_source(tmp_path):
    from core.review.context_selection import pack_request_context

    _, _, _, tools, questions = setup_case(tmp_path)
    rows = retrieve_context_questions(tools, questions[:2])
    rows[0]["lookup"]["relationships"] = [{"artifact_id": "fixture", "note": "x" * 1750}]
    packed = pack_request_context({"impact_context": rows}, instruction="review", tools=tools, limit=3600)
    assert [row["observation_refs"] for row in packed["impact_context"]] == [
        row["observation_refs"] for row in rows
    ]
    assert all(row["observations"] for row in packed["impact_context"])
    assert "lookup" not in packed["impact_context"][0]
    assert rows[0]["lookup"]["relationships"]
