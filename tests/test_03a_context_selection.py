"""Source-only mechanism probes. Desired invariants intentionally fail before03A.

Target modules are committed inert text, never imported/executed. Scripted
assessment answers capture application packing; they do not measure reasoning.
"""
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
import pytest

from core.agent.bundle_agent import BundleAgent
from core.change_units import build_change_units
from core.input.snapshot import GitSnapshotProvider
from core.input.impact import SnapshotImpactIndex
from core.input.tools import SnapshotBundleTools
from core.intelligence.changes import build_change_context
from core.repository_knowledge.snapshot_graph import SnapshotLeadRetrieval, LeadResult
from core.runtime.models import Bundle
from core.verification.diff_index import build_diff_index
from tests.test_input_snapshot import git


def observed(name, **data):
    path=Path('/artifacts/observations.json')
    values=json.loads(path.read_text()) if path.exists() else {}
    values[name]=data
    path.write_text(json.dumps(values,indent=2))


class TrackingImpact:
    def __init__(self,provider,snapshot):
        self.calls=[];self.observations={}
        self.index=SnapshotImpactIndex(provider,snapshot,['app.py'])
    def query(self,symbol,*,kind='callers',side='head',path=''):
        self.calls.append(dict(symbol=symbol,kind=kind,side=side,path=path))
        return self.index.search(symbol,tests_only=kind=='tests')


def case(tmp_path,before,after,extras=None):
    git(tmp_path,'init');git(tmp_path,'config','user.name','Source probe');git(tmp_path,'config','user.email','probe@invalid')
    for name,text in {'app.py':before,**(extras or {})}.items():(tmp_path/name).write_text(text)
    git(tmp_path,'add','.');git(tmp_path,'commit','-m','synthetic BASE')
    base=git(tmp_path,'rev-parse','HEAD')
    (tmp_path/'app.py').write_text(after)
    git(tmp_path,'commit','--allow-empty','-am','synthetic HEAD')
    provider=GitSnapshotProvider(tmp_path);snapshot=provider.resolve(base)
    # Retain exact synthetic Git objects/source for post-run source binding.
    export=Path('/artifacts/fixture-sources')/tmp_path.name
    export.mkdir(parents=True,exist_ok=False)
    manifest=[]
    for side in ('base','head'):
        for name in provider.paths(snapshot,side):
            source=provider.read(snapshot,name,side)
            dest=export/side/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(source.content)
            manifest.append(dict(side=side,path=name,revision=source.revision_sha,sha256=source.content_sha256))
    (export/'source-manifest.json').write_text(json.dumps(manifest,indent=2))
    (export/'snapshot.json').write_text(json.dumps(snapshot.model_dump(mode='json'),indent=2))
    git(tmp_path,'bundle','create',str(export/'source.bundle'),'--all')
    diff=provider.diff(snapshot);units=build_change_units(diff,['app.py'])
    changes=build_change_context(provider,snapshot,['app.py'])
    bundle=Bundle(id='B-PROBE',paths=['app.py'],units=units,
        change_context={'snapshot_id':snapshot.id,'changes':[x.model_dump() for x in changes.changes],
                        'limitations':list(changes.limitations),'unresolved_context':list(changes.unresolved_context)})
    impact=TrackingImpact(provider,snapshot)
    tools=SnapshotBundleTools(bundle,index=build_diff_index(diff),provider=provider,snapshot=snapshot,impact=impact)
    return provider,snapshot,bundle,tools,impact


def capture(bundle,tools):
    requests=[]
    def respond(prompt):
        requests.append(prompt)
        package=json.loads(prompt.split('\nPACKAGE\n',1)[1])
        return json.dumps({'assessments':[dict(unit_id=u['unit_id'],behavioral_delta='synthetic source changed',
            contract='Separate source-level assessment',contract_basis='source_inference',contract_reference='pinned source',
            outcome='fix_consistent',evidence_refs=[u['unit_id']],missing_evidence=[],hypothesis=None) for u in package['units']]})
    result=BundleAgent(llm=respond,discovery_protocol='semantic',max_steps=1).run_result(bundle,tools)
    assert len(requests)==1 and result.status=='VALID_EMPTY'
    return requests[0],json.loads(requests[0].split('\nPACKAGE\n',1)[1])


def test_should_seed_qualified_changed_method_and_path(tmp_path):
    p,s,b,t,i=case(tmp_path,'class Container:\n    def convert(self, value):\n        return value\n',
                  'class Container:\n    def convert(self, value, mode=False):\n        return value\n')
    assert any(c['symbol']=='Container.convert' and c['signature_changed'] for c in b.change_context['changes'])
    prompt,package=capture(b,t)
    observed('qualified_method',queries=i.calls,unit_symbols=[u.symbols for u in b.units],structural=package['structural_context'])
    assert any(q['symbol']=='Container.convert' and q['path']=='app.py' for q in i.calls)


def test_should_plan_BASE_context_for_removed_definition(tmp_path):
    p,s,b,t,i=case(tmp_path,'def retired(value):\n    return value\n','# function removed\n',
                  {'client.py':'from app import retired\ndef use(value):\n    return retired(value)\n'})
    assert any(c['symbol']=='retired' and c['status']=='removed' for c in b.change_context['changes'])
    _,package=capture(b,t)
    observed('removed_definition',queries=i.calls,unit_symbols=[u.symbols for u in b.units],impact=package['impact_context'])
    assert any(q['symbol']=='retired' and q['side']=='base' for q in i.calls)


def test_should_route_changed_call_contract_outgoing(tmp_path):
    p,s,b,t,i=case(tmp_path,'from helpers import compute\ndef dispatch(value):\n    return compute(value)\n',
                  'from helpers import compute\ndef dispatch(value):\n    return compute(value, strict=True)\n',
                  {'helpers.py':'def compute(value, strict=False):\n    return max(0, value) if strict else value\n'})
    # Hold seed identity fixed to isolate the direction decision.
    for u in b.units:u.symbols=['dispatch']
    _,package=capture(b,t)
    observed('outgoing_direction',queries=i.calls,impact=package['impact_context'])
    assert any(q['kind']=='callees' for q in i.calls)


def test_should_expose_native_BASE_and_path_selection(tmp_path):
    p,s,b,t,i=case(tmp_path,'def convert(x):\n    return x\n','def convert(x, flag=False):\n    return x\n')
    error=''
    try:t.graph_callers('convert',side='base',path='app.py')
    except TypeError as exc:error=str(exc)
    observed('native_side_path',error=error,queries=i.calls)
    assert not error


def test_should_hydrate_outgoing_target_contract_not_only_callsite(tmp_path):
    p,s,b,t,i=case(tmp_path,'from helpers import compute\ndef dispatch(v):\n    return compute(v)\n',
                  'from helpers import compute\ndef dispatch(v):\n    return compute(v, strict=True)\n',
                  {'helpers.py':'def compute(v, strict=False):\n    """REQUIRED_HELPER_CONTRACT"""\n    return max(0, v) if strict else v\n'})
    class SuppliedDirectionalLead:
        def query(self,*args,**kwargs):
            return LeadResult('partial','graph_coverage_unknown','manually-supplied-source-lead',json.dumps([
                dict(path='app.py',line=3,source_path='app.py',target_path='helpers.py',source_symbol='dispatch',
                     target_symbol='compute',relation='calls',resolution='source_anchored_lead')]))
    retrieval=SnapshotLeadRetrieval(p,s,graph=SuppliedDirectionalLead(),changed_paths=['app.py'])
    from core.review.context_selection import plan_context_questions, retrieve_context_questions
    questions=plan_context_questions(b.units,b.change_context,snapshot=s,index=t.index)
    t.impact=retrieval
    rows=retrieve_context_questions(t,[q for q in questions if q.side=='head'])
    assert any(o['path']=='helpers.py' and 'REQUIRED_HELPER_CONTRACT' in o['text'] for row in rows for o in row['observations'])


@pytest.mark.xfail(strict=True, reason="Original03B plain lexical line projection is preserved; not a03A role delivery test")
def test_should_retain_required_behavior_suffix_or_report_projection_clip(tmp_path):
    sentinel='EXPECTED_BEHAVIOR_SUFFIX'
    p,s,b,t,i=case(tmp_path,'def dispatch(value):\n    return value\n',
        'def dispatch(value):\n    return str(value)\n',
        {'test_contract.py':"def test_behavior():\n    assert dispatch('"+'x'*270+"') == '"+sentinel+"'\n"})
    for u in b.units:u.symbols=['dispatch']
    raw=i.index.search('dispatch');assert sentinel in p.read(s,'test_contract.py').content.decode()
    prompt,package=capture(b,t)
    observed('line_projection',sentinel_in_pinned_source=True,sentinel_in_final_discovery_prompt=sentinel in prompt,
             retrieval_truncated=raw['truncated'],packaged=package['impact_context'])
    assert sentinel in prompt or raw['truncated']


def test_control_side_specific_retrieval_exists_below_native_wrapper(tmp_path):
    p,s,b,t,i=case(tmp_path,'def convert(x):\n    return x\n','def convert(x):\n    return x+1\n')
    retrieval=SnapshotLeadRetrieval(p,s,graph=None,changed_paths=['app.py'])
    before=retrieval.query('convert',side='base',path='app.py')
    after=retrieval.query('convert',side='head',path='app.py')
    assert before['revision_sha']==s.base_sha and after['revision_sha']==s.head_sha
    assert all(o.revision_sha==s.revision(o.revision_side) for o in retrieval.observations.values())
    observed('side_control',BASE_revision=before['revision_sha'],HEAD_revision=after['revision_sha'],
             queries=after['retrieval_budget']['queries'])


def test_control_source_identity_is_not_relational_relevance(tmp_path):
    p,s,b,t,i=case(tmp_path,'def convert(x):\n    return x\n','def convert(x):\n    return x+1\n')
    retrieval=SnapshotLeadRetrieval(p,s,graph=None,changed_paths=['app.py'])
    result=retrieval.query('convert',kind='callers')
    assert result['matches'] and result['matches'][0]['path']=='app.py'
    assert all(o.file_sha256==hashlib.sha256(p.read(s,o.path,o.revision_side).content).hexdigest() for o in retrieval.observations.values())
    assert 'not runtime or semantic proof' in ' '.join(result['limitations'])
    observed('authenticity_control',matched_definition_only=True,canonical_hashes_valid=True,proof_claim=False)

from tests.test_gateway_http import ollama_server


@pytest.mark.xfail(strict=True, reason="Original03B plain lexical projection loss remains outside03A")
def test_should_deliver_behavior_suffix_or_omission_in_actual_SDK_request(tmp_path,ollama_server):
    requests,state=ollama_server
    sentinel='EXPECTED_BEHAVIOR_SUFFIX'
    p,s,b,t,i=case(tmp_path,'def dispatch(v):\n    return v\n','def dispatch(v):\n    return str(v)\n',
        {'test_contract.py':"def test_behavior():\n    assert dispatch('"+'y'*270+"') == '"+sentinel+"'\n"})
    for unit in b.units:unit.symbols=['dispatch']
    state['content']=json.dumps({'assessments':[dict(unit_id=unit.id,behavioral_delta='synthetic source changed',
        contract='Separate source-level assessment',contract_basis='source_inference',contract_reference='pinned source',
        outcome='fix_consistent',evidence_refs=[unit.id],missing_evidence=[],hypothesis=None) for unit in b.units]})
    result=BundleAgent(discovery_protocol='semantic',max_steps=1).run_result(b,t)
    assert result.status=='VALID_EMPTY' and len(requests)==1
    body=requests[0]['body'];Path('/artifacts/final-sdk-request.json').write_text(json.dumps(body,indent=2))
    message='\n'.join(m['content'] for m in body['messages'])
    package=json.loads(message.split('\nPACKAGE\n',1)[1])
    assert body['format']['properties']['assessments']
    observed('actual_sdk_line_projection',sentinel_in_messages=sentinel in message,
             character_count=len(message),schema_serialized_characters=len(json.dumps(body['format'])),
             configured_context=body['options']['num_ctx'],output_cap=body['options']['num_predict'],
             fake_server_token_usage_is_not_measurement=True,provider_requests=len(requests))
    assert sentinel in message or any(c.get('truncated') for c in package['impact_context'])
