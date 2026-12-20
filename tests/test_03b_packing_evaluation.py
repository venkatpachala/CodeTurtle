"""Fixed-capture03B packing counterfactual; only a fake SDK endpoint executes.

The dedicated restricted supervisor mounts frozen03A captures and separate gold.
No retrieval/source import occurs: the test provider only authenticates pinned text.
"""
import os
from pathlib import Path
import sys
import pytest

ARM=os.environ.get('CODETURTLE_03B_PACK_ARM','')
if ARM not in {'accepted03a','new03b'} or not Path('/packing-gold.json').is_file():
    pytest.skip('dedicated03B frozen-capture mounts required',allow_module_level=True)
if ARM=='accepted03a':
    assert not any(n.startswith('core.') for n in sys.modules)
    sys.path.insert(0,'/accepted03a')

import copy
import hashlib
import json
import resource
import time
from types import SimpleNamespace
from core.agent.bundle_agent import BundleAgent
from core.domain.observations import SourceObservation
from core.input.snapshot import ReviewSnapshot,SourceRead
from core.review.context_selection import packet_for_request,mark_request_delivery
from core.review.evidence_transport import EvidenceView
from tests.test_gateway_http import ollama_server

GOLD=json.loads(Path('/packing-gold.json').read_text())
EXPECTED_ROOT='/accepted03a/' if ARM=='accepted03a' else '/workspace/'
assert str(Path(sys.modules[BundleAgent.__module__].__file__)).startswith(EXPECTED_ROOT)


def digest(value):return hashlib.sha256(value).hexdigest()


class CapturedSource:
    """Read-only authentication adapter; no search, graph or capture API exists."""
    def __init__(self,case):self.case=case;self.reads=0
    def read(self,snapshot,path,side='head'):
        assert side in {'base','head'}
        base=Path('/packing-fixtures')/self.case/side
        assert not Path(path).is_absolute() and '..' not in Path(path).parts
        content=(base/path).read_bytes();self.reads+=1
        return SourceRead(snapshot_id=snapshot.id,revision_sha=snapshot.revision(side),side=side,
            path=path,content=content,content_sha256=digest(content))


class FrozenSchema:
    value={}
    @classmethod
    def model_json_schema(cls):return copy.deepcopy(cls.value)


def covers(span,witness,snapshot):
    return (span.get('snapshot_id')==snapshot.id and span.get('revision_side')==witness['side']
        and span.get('path')==witness['path'] and span.get('file_sha256')==witness['file_sha256']
        and span.get('start_line',0)<=witness['start_line']<=witness['end_line']<=span.get('end_line',0)
        and witness['required_text'] in span.get('text',''))


def question_matches(actual,expected):
    return (actual.get('path')==expected['unit_path'] and actual.get('symbol')==expected['owner']
        and actual.get('side')==expected['side'] and actual.get('relation')==expected['relation']
        and actual.get('role')==expected['role']
        and (not expected.get('call_span') or list(actual.get('call_span',[]))==[expected['call_span']['start_line'],expected['call_span']['end_line']]))


def score(case,snapshot,requests,input_rows):
    spans=[];packets=[]
    for request in requests:
        package=json.loads(request['messages'][-1]['content'].split('\nPACKAGE\n',1)[1])
        groups=[*package.get('impact_context',[]),*package.get('contract_context',[])]
        packets.extend(groups)
        spans.extend(o for p in groups for o in p.get('observations',[]))
    roles=[]
    for expected in case['questions']:
        rows=[r for r in input_rows if question_matches(r['question'],expected)]
        refs={ref for p in packets if question_matches(p.get('question',{}),expected) for ref in p.get('observation_refs',[])}
        roles.append({'id':expected['id'],'supported':expected['supported'],
            'capture_available':[any(covers(o,w,snapshot) for r in rows for o in r.get('observations',[])) for w in expected['witnesses']],
            'sdk_retained':[any(covers(o,w,snapshot) for o in spans) for w in expected['witnesses']],
            'role_sdk_retained':[any(o.get('id') in refs and covers(o,w,snapshot) for o in spans) for w in expected['witnesses']],
            'input_role_outcomes':[r['role_status'] for r in rows],
            'input_reasons':[r['reason'] for r in rows],
            'wrong_side_role_observations':sum(o.get('revision_side')!=expected['side'] for p in packets if question_matches(p.get('question',{}),expected) for o in p.get('observations',[])),
            'wrong_role_observations':sum(not any(covers(o,w,snapshot) for w in expected['witnesses']) for p in packets if question_matches(p.get('question',{}),expected) for o in p.get('observations',[]))})
    seen=set();duplicate_ids=0
    for o in spans:
        identity=tuple(o.get(k) for k in ('snapshot_id','revision_side','path','start_line','end_line','file_sha256'))
        duplicate_ids+=identity in seen;seen.add(identity)
    return {'roles':roles,'witness_denominator':sum(len(q['witnesses']) for q in case['questions']),
        'role_denominator':len(case['questions']),'capture_available':sum(sum(r['capture_available']) for r in roles),
        'sdk_retained':sum(sum(r['sdk_retained']) for r in roles),'role_sdk_retained':sum(sum(r['role_sdk_retained']) for r in roles),
        'wrong_side_role_observations':sum(r['wrong_side_role_observations'] for r in roles),
        'wrong_role_observations':sum(r['wrong_role_observations'] for r in roles),
        'duplicate_side_bound_span_instances':duplicate_ids,'actual_tokens':'unknown'}


@pytest.mark.parametrize('source_mode',['planned_lexical','planned_manual_leads'])
@pytest.mark.parametrize('profile',['natural','optional_pressure'])
@pytest.mark.parametrize('case',GOLD['cases'],ids=[c['id'] for c in GOLD['cases']])
def test_fixed_capture_packing(case,profile,source_mode,ollama_server):
    requests,state=ollama_server;state['content']='{}'
    frozen=json.loads((Path('/packing-captures')/source_mode/'evaluation'/(case['id']+'.json')).read_text())
    snapshot=ReviewSnapshot.model_validate(frozen['snapshot']);assert snapshot.id==frozen['snapshot_id']
    provider=CapturedSource(case['id'])
    observations={o['id']:SourceObservation.model_validate(o) for o in frozen['observations']}
    view=EvidenceView(provider,snapshot,observations=observations.values())
    for observation in observations.values():assert view.authenticate(observation,tuple({o.path for o in observations.values()}))
    rows=copy.deepcopy(frozen['questions'])
    for row in rows:
        if row.get('observations'):
            assert all(observations[o['id']].model_dump(mode='json')==o for o in row['observations'])
            row.update(role_status='retrieved',delivered_to=[])
    tools=SimpleNamespace(snapshot=snapshot,provider=provider,source_observations=observations,
        evidence_view=view,context_questions={r['question']['id']:r for r in rows})
    input_identity=digest(json.dumps({'snapshot':frozen['snapshot'],'questions':rows,'observations':frozen['observations']},sort_keys=True).encode())
    request_packages=[];errors=[];calls=[];started=time.perf_counter()
    for original in frozen['sdk_requests']:
        old_prompt=original['messages'][-1]['content'];instruction,serialized=old_prompt.split('\nPACKAGE\n',1)
        package=json.loads(serialized);selected={u['unit_id'] for u in package['units']}
        selected_rows=[r for r in rows if r['question']['unit_id'] in selected]
        package['impact_context']=selected_rows
        if profile=='optional_pressure':
            package['behavioral_examples']=[{'optional_pressure_payload':''}]
            package['impact_context']=[]
            padding=max(0,20000-len(instruction+'\nPACKAGE\n'+json.dumps(package)))
            package['behavioral_examples'][0]['optional_pressure_payload']='x'*padding
            package['impact_context']=selected_rows
        before=copy.deepcopy(package)
        try:
            if ARM=='accepted03a':
                package['impact_context']=[]
                remaining=max(0,22000-len(instruction)-len(json.dumps(package))-100)
                package['impact_context']=packet_for_request(selected_rows,stage='semantic_discovery',remaining=remaining)
            else:
                from core.review.context_selection import pack_request_context
                package=pack_request_context(package,instruction=instruction,tools=tools,stage='semantic_discovery',limit=22000)
            prompt=instruction+'\nPACKAGE\n'+json.dumps(package)
            assert len(prompt)<=22000
            FrozenSchema.value=original['format']
            call_started=time.perf_counter()
            BundleAgent(discovery_protocol='semantic')._complete(prompt,FrozenSchema,stage='semantic_discovery',max_tokens=1100)
            calls.append(time.perf_counter()-call_started)
            mark_request_delivery(tools,prompt,'semantic_discovery')
            request_packages.append({'input':before,'packed':package})
        except Exception as error:
            errors.append({'type':type(error).__name__,'message':str(error),'input':before})
            # A failed attempt remains a recorded counterfactual outcome, not a silent retry.
            request_packages.append({'input':before,'failed':True})
    bodies=[r['body'] for r in requests]
    scores=score(case,snapshot,bodies,copy.deepcopy(frozen['questions']))
    from tests.artifact_root import artifact_root
    out=artifact_root()/'packing-evaluation';out.mkdir(exist_ok=True)
    payload={'arm':ARM,'source_mode':source_mode,'profile':profile,'case':case['id'],
        'snapshot_id':snapshot.id,'fixed_input_sha256':input_identity,'source_artifact_sha256':digest(json.dumps(frozen,sort_keys=True).encode()),
        'capture_retrieval_work':frozen['budget'],'original_lookup_count':len(frozen['lookups']),
        'packing_lookup_count':0,'packing_capture_count':0,'authentication_source_reads':provider.reads,
        'resulting_questions':rows,'packing_ledger':getattr(tools,'context_packing',[]),
        'sdk_requests':bodies,'request_packages':request_packages,'errors':errors,'score':scores,
        'total_seconds':time.perf_counter()-started,'sdk_call_seconds':calls,
        'process_highwater_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        'request_characters':sum(len(m['content']) for b in bodies for m in b['messages']),
        'request_utf8_bytes':sum(len(m['content'].encode()) for b in bodies for m in b['messages']),
        'schema_characters':sum(len(json.dumps(b['format'])) for b in bodies),
        'sdk_payload_characters':sum(len(json.dumps(b)) for b in bodies),'fake_token_counters_not_measurement':True}
    (out/(source_mode+'--'+profile+'--'+case['id']+'.json')).write_text(json.dumps(payload,indent=2))
    assert all(b['options']['num_ctx']==8192 and b['options']['num_predict']==1100 for b in bodies)
    if ARM=='new03b':
        assert scores['role_sdk_retained']==scores['capture_available'],scores
        assert scores['wrong_side_role_observations']==scores['wrong_role_observations']==0
    assert not errors,errors
    assert len(bodies)==len(frozen['sdk_requests'])
