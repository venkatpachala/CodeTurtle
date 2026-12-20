"""Inspection-only required03B invariants; no target modules execute."""
import ast
import json
from pathlib import Path
from core.agent.semantic import evidence_spans
from core.agent.bundle_agent import BundleAgent
from core.repository_knowledge.snapshot_graph import SnapshotLeadRetrieval
from tests.artifact_root import artifact_root
from tests.test_03a_context_selection import case
from tests.test_gateway_http import ollama_server


def observe(name,**data):
    path=artifact_root()/'03b-observations.json';rows=json.loads(path.read_text()) if path.exists() else {}
    rows[name]=data;path.write_text(json.dumps(rows,indent=2))


def test_should_offer_complete_long_expression_as_proof_span(tmp_path):
    text="def convert(value):\n    return '"+'x'*450+"' + 'REQUIRED_EXPRESSION_TAIL'\n"
    p,s,b,t,_=case(tmp_path,'def convert(value):\n    return value\n',text)
    result=t.read_source('app.py',symbol='convert',side='head')
    expression=text.splitlines()[1]
    assert expression in p.read(s,'app.py').content.decode() and expression in result['text']
    spans=evidence_spans({'id':'EV-LONG','result':result},2,'convert')
    observe('long_expression',captured=True,expression_chars=len(expression),selectable_spans=spans,
        source_snapshot=result['snapshot_id'],source_revision=result['revision_sha'])
    assert any(expression in span['text'] for span in spans)


def test_should_offer_complete_multiline_expression_as_proof_span(tmp_path):
    text="def convert(value):\n    return (\n"+''.join("        '"+'y'*150+"' +\n" for _ in range(3))+"        str(value)\n    )\n"
    p,s,b,t,_=case(tmp_path,'def convert(value):\n    return value\n',text)
    result=t.read_source('app.py',symbol='convert',side='head')
    node=next(n for n in ast.walk(ast.parse(text)) if isinstance(n,ast.Return))
    required='\n'.join(text.splitlines()[node.lineno-1:node.end_lineno])
    spans=evidence_spans({'id':'EV-MULTI','result':result},node.lineno,'convert')
    assert 'str(value)' in result['text']
    observe('multiline_expression',captured=True,required_lines=[node.lineno,node.end_lineno],
        required_chars=len(required),span_ranges=[[v['start_line'],v['end_line']] for v in spans])
    assert any(span['start_line']<=node.lineno and span['end_line']>=node.end_lineno and required in span['text'] for span in spans)


def test_should_pack_available_required_source_before_optional_context(tmp_path,ollama_server):
    p,s,b,t,_=case(tmp_path,'def convert(value):\n    return value\n',
        'def convert(value, flag=False):\n    return value\n',
        {'client.py':'from app import convert\ndef use(value):\n    return convert(value)\n'})
    t.impact=SnapshotLeadRetrieval(p,s,graph=None,changed_paths=b.paths)
    b.change_context['behavioral_examples']=[{'optional_probe_payload':'z'*18000}]
    requests,state=ollama_server
    state['content']=json.dumps({'assessments':[dict(unit_id=u.id,behavioral_delta='Synthetic signature change',
        contract='Source-only probe',contract_basis='source_inference',contract_reference='pinned source',
        outcome='fix_consistent',evidence_refs=[u.id],missing_evidence=[],hypothesis=None) for u in b.units]})
    result=BundleAgent(discovery_protocol='semantic',max_steps=1).run_result(b,t)
    assert len(requests)==1
    body=requests[0]['body'];(artifact_root()/'03b-priority-sdk-request.json').write_text(json.dumps(body,indent=2))
    prompt='\n'.join(m['content'] for m in body['messages'])
    rows=list(t.context_questions.values())
    observe('mandatory_priority',prompt_characters=len(prompt),role_outcomes=[{k:v for k,v in row.items() if k!='observations'} for row in rows],
        optional_payload_retained='z'*100 in prompt,actual_token_consumption='unknown; fake server counters ignored')
    assert len(rows)==2 and all(row['observation_refs'] for row in rows),rows
    assert all(row['role_status']=='fulfilled' for row in rows)


import copy
import pytest
from core.review.context_selection import pack_request_context
from core.review.budget import BudgetExceeded
from core.input.excerpts import source_fragments,operation_ranges


def packed_length(package,instruction='TEST'):
    return len(instruction+'\nPACKAGE\n'+json.dumps(package))


def test_exact_fit_one_character_overflow_unicode_and_escaping():
    package={'units':[{'path':'p.py','excerpt':'é "quote" \\ path\nnext'}]}
    packed=pack_request_context(package,instruction='TEST')
    exact=packed_length(packed)
    assert pack_request_context(package,instruction='TEST',limit=exact)==packed
    with pytest.raises(BudgetExceeded):pack_request_context(package,instruction='TEST',limit=exact-1)
    assert '\\u00e9' in json.dumps(packed) and packed['units']==package['units']


def test_omission_summary_saturation_is_bounded():
    package={'units':[],'related_tests':[{'path':f'test_{n}.py','excerpt':'x'*500} for n in range(1000)]}
    packed=pack_request_context(package,instruction='TEST',limit=400)
    assert packed_length(packed)<=400 and packed['context_omissions']['present']
    assert not packed['related_tests']


def test_structural_and_test_omissions_are_recorded(tmp_path):
    _,_,_,t,_=case(tmp_path,'x=1\n','x=2\n')
    package={'units':[{'path':'app.py'}],'related_tests':[{'path':f'test_{i}.py','excerpt':'x'*150} for i in range(4)],
        'structural_context':{'changes':[{'path':f'other{i}.py','data':'z'*100} for i in range(10)]}}
    packed=pack_request_context(package,instruction='TEST',tools=t,limit=500)
    assert packed_length(packed)<=500
    omissions=t.context_packing[-1]['omissions']
    assert any(o['field']=='related_tests' for o in omissions)
    assert any(o['field']=='structural_context.changes' for o in omissions)


def test_fragments_share_aggregate_character_and_line_limits():
    text='def large(x):\n'+''.join(f'    value_{i} = "'+('x'*100)+'"\n' for i in range(110))+'    return x\n'
    fragments=source_fragments(text,anchor=110)
    assert fragments and sum(len(f[2]) for f in fragments)+len(fragments)-1<=4000
    assert sum(f[1]-f[0]+1 for f in fragments)<=100
    lines=text.splitlines()
    for first,last,body in fragments:assert body=='\n'.join(lines[first-1:last])
    assert all(b<c for (_,b,_),(c,_,_) in zip(fragments,fragments[1:]))
    short='\n'.join(f'x{i}=1' for i in range(110))
    assert sum(b-a+1 for a,b,_ in source_fragments(short))<=100


def test_oversized_indivisible_operation_is_not_sliced():
    text='def big():\n    return "'+('x'*5000)+'"\n'
    assert not source_fragments(text,anchor=2)
    assert (2,2) in operation_ranges(text)


def test_native_split_fragments_are_authenticated_without_invented_continuity(tmp_path):
    text='def large(x):\n'+''.join(f'    value_{i} = "'+('x'*100)+'"\n' for i in range(70))+'    return x\n'
    p,s,b,t,_=case(tmp_path,'def large(x):\n    return x\n',text)
    t.impact=SnapshotLeadRetrieval(t.provider,t.snapshot,changed_paths=t.bundle.paths)
    result=t.read_source('app.py',symbol='large',side='head',anchor=72)
    assert result['truncated'] and result['scope']=='window'
    assert t.impact.budget.spans<=20 and t.impact.budget.chars<=16000
    fragments=result['fragments'];assert fragments
    assert sum(len(o['text']) for o in fragments)+len(fragments)-1<=4000
    assert len(result['text'])<=5000
    from core.review.evidence_transport import EvidenceView
    view=EvidenceView(p,s)
    assert all(view.authenticate(o,('app.py',)) for o in t.source_observations.values())
    assert all(o['revision_sha']==s.head_sha for o in fragments)


@pytest.mark.parametrize('tamper',['text','revision_sha','revision_side'])
def test_forged_or_stale_required_source_cannot_be_packed(tmp_path,tamper):
    from tests.test_context_questions import setup_case
    from core.review.context_selection import retrieve_context_questions
    _,_,_,t,qs=setup_case(tmp_path)
    row=copy.deepcopy(retrieve_context_questions(t,qs[:1])[0])
    row['observations'][0][tamper]='forged'
    package=pack_request_context({'units':[],'impact_context':[row]},instruction='TEST',tools=t)
    assert not package['impact_context'][0]['observations']
    assert package['impact_context'][0]['role_status']=='unavailable'
    assert t.context_packing[-1]['omissions'][0]['required']


def test_valid_canonical_wrong_side_cannot_fulfill_head_question(tmp_path):
    from tests.test_context_questions import setup_case
    from core.review.context_selection import retrieve_context_questions
    _,_,_,t,qs=setup_case(tmp_path)
    rows=retrieve_context_questions(t,qs)
    head=copy.deepcopy(next(r for r in rows if r['question']['side']=='head'))
    base=next(r for r in rows if r['question']['side']=='base')
    head['observations']=copy.deepcopy(base['observations']);head['observation_refs']=base['observation_refs'][:]
    packed=pack_request_context({'units':[],'impact_context':[head]},instruction='TEST',tools=t)
    assert packed['impact_context'][0]['role_status']=='unavailable'
    assert not packed['impact_context'][0]['observations']


def test_disjoint_native_ranges_have_no_fictitious_contiguous_envelope(tmp_path):
    text='def large(x):\n'+''.join(f'    value_{i} = "'+('x'*100)+'"\n' for i in range(70))+'    return x\n'
    _,_,_,t,_=case(tmp_path,'def large(x):\n    return x\n',text)
    t.impact=SnapshotLeadRetrieval(t.provider,t.snapshot,changed_paths=t.bundle.paths)
    result=t.read_source('app.py',symbol='large',side='head',anchor=72)
    assert result['start_line'] is None and result['end_line'] is None
    assert result['source_ranges']==[{'start_line':o['start_line'],'end_line':o['end_line']} for o in result['fragments']]
    spans=evidence_spans({'id':'FRAG','result':result},72,'large')
    assert spans and all(s['end_line']-s['start_line']<6 for s in spans)
    assert any(s['start_line']==72 for s in spans)


def test_fragment_metadata_uses_global_span_admission(tmp_path):
    text='def large(x):\n'+''.join(f'    x{i}=1\n' for i in range(120))+'    return x\n'
    p,s,b,t,_=case(tmp_path,'def large(x):\n    return x\n',text)
    t.impact=SnapshotLeadRetrieval(p,s,changed_paths=b.paths)
    result=t.read_source('app.py',symbol='large',side='head',anchor=122)
    assert len(result['fragments'])<=20 and result['fragment_omitted']
    assert t.impact.budget.spans<=20 and t.impact.budget.chars<=16000
    assert t.impact.budget.queries==0  # partitioned existing read, no new query reservation


def test_unrelated_same_file_structural_rows_cannot_starve_required_roles(tmp_path):
    from tests.test_context_questions import setup_case
    from core.review.context_selection import retrieve_context_questions
    _,_,_,t,qs=setup_case(tmp_path)
    rows=retrieve_context_questions(t,qs)
    package={'units':[{'path':'app.py'}],'impact_context':rows,
        'structural_context':{'changes':[{'path':'app.py','symbol':'unrelated'+str(i),'data':'z'*1000} for i in range(30)]}}
    packed=pack_request_context(package,instruction='TEST',tools=t,limit=6000)
    assert all(r['observations'] for r in packed['impact_context'])
    assert any(o['field']=='structural_context.changes' for o in t.context_packing[-1]['omissions'])


def test_erased_required_refs_and_body_cannot_claim_fulfillment(tmp_path):
    from tests.test_context_questions import setup_case
    from core.review.context_selection import retrieve_context_questions
    _,_,_,t,qs=setup_case(tmp_path)
    row=copy.deepcopy(retrieve_context_questions(t,qs[:1])[0])
    row.update(observations=[],observation_refs=[],role_status='fulfilled')
    packed=pack_request_context({'impact_context':[row]},instruction='TEST',tools=t)
    assert packed['impact_context'][0]['role_status']=='unavailable'


def test_repair_repacking_preserves_previous_omission_summary():
    packet=pack_request_context({'behavioral_examples':['x'*1000]},instruction='TEST',limit=300)
    assert packet['context_omissions']['present']
    packet['validation_feedback']='repair'
    repaired=pack_request_context(packet,instruction='TEST',limit=300)
    assert repaired['context_omissions']['present'] and packed_length(repaired)<=300


def test_mandatory_overflow_is_budget_failure_without_sdk_call(tmp_path,ollama_server):
    _,_,b,t,_=case(tmp_path,'def f(x):\n    return x\n','def f(x):\n    return x+1\n')
    b.requirements=[{'id':'R1','criterion':'x'*25000}]
    requests,_=ollama_server
    result=BundleAgent(discovery_protocol='semantic').run_result(b,t)
    assert not requests and result.status=='BUDGET_EXHAUSTED'
    assert result.context_packing[-1]['status']=='unavailable'


def test_packing_diagnostic_off_on_and_failed_recorder_do_not_change_sdk(tmp_path,ollama_server):
    from core.input.tools import SnapshotBundleTools
    from core.review.diagnostics import ReviewDiagnostics,capture
    p,s,b,initial,_=case(tmp_path,'def convert(x):\n    return x\n','def convert(x,flag=False):\n    return x\n',
        {'client.py':'from app import convert\ndef submit(x):\n    return convert(x)\n'})
    requests,state=ollama_server
    state['content']=json.dumps({'assessments':[dict(unit_id=u.id,behavioral_delta='Source changed',contract='Independent context',
        contract_basis='source_inference',contract_reference='source',outcome='fix_consistent',evidence_refs=[u.id],missing_evidence=[],hypothesis=None) for u in b.units]})
    bodies=[];ledgers=[]
    for mode in ('off','record','failed'):
        t=SnapshotBundleTools(b,index=initial.index,provider=p,snapshot=s,impact=SnapshotLeadRetrieval(p,s,changed_paths=b.paths))
        diag=None if mode=='off' else ReviewDiagnostics('03b-packing',mode,capture_responses=True)
        if mode=='failed':
            def fail(*args,**kwargs):raise RuntimeError('inert diagnostic failure')
            diag.record=fail
        with capture(diag):result=BundleAgent(discovery_protocol='semantic',max_steps=1).run_result(b,t)
        assert result.status=='VALID_EMPTY'
        bodies.append(requests[-1]['body']);ledgers.append(result.context_questions)
    assert bodies[0]==bodies[1]==bodies[2]
    assert ledgers[0]==ledgers[1]==ledgers[2]
