"""Frozen source-only03A comparison over the actual SDK transport.

Dedicated restricted supervisor supplies the source/label mounts and arm. Gold
never enters a snapshot/provider input or request; no target/model executes.
"""
import os
from pathlib import Path
import sys

import pytest

ARM = os.environ.get('CODETURTLE_03C_EVAL_ARM','')
MODE = os.environ.get('CODETURTLE_03C_EVAL_MODE','')
ARMS=('baseline','breadth','reuse','fallback','combined','combined_defer_last')
if ARM not in ARMS or MODE not in {'lexical','manual'} or not Path('/evaluation-gold.json').is_file():
    pytest.skip('dedicated frozen03C evaluation mounts required',allow_module_level=True)
if ARM=='baseline':
    assert not any(n.startswith('core.') for n in sys.modules)
    sys.path.insert(0,'/accepted03b')

import copy
import hashlib
import json
import resource
import time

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
from tests.test_gateway_http import ollama_server

GOLD = json.loads(Path('/evaluation-gold.json').read_text())
MANUAL = json.loads(Path('/evaluation-leads.json').read_text())
SOURCE_MANIFEST = json.loads(Path('/evaluation-manifest.json').read_text())
EXPECTED_CODE_ROOT = '/accepted03b/' if ARM=='baseline' else '/workspace/'
assert str(Path(sys.modules[BundleAgent.__module__].__file__)).startswith(EXPECTED_CODE_ROOT)
assert str(Path(sys.modules[build_change_context.__module__].__file__)).startswith(EXPECTED_CODE_ROOT)


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _side(result, snapshot):
    if result.get('side') in ('base', 'head'):
        return result['side']
    if result.get('revision_sha') == snapshot.head_sha:
        return 'head'
    if result.get('revision_sha') == snapshot.revision('base'):
        return 'base'
    return 'unknown'


class ManualProvider:
    """Independent controlled source leads, never an extraction-accuracy treatment."""
    def __init__(self, case):
        self.case = case
        self.calls = []
    def query(self, symbol, *, kind='callers', side='head', path='', **kwargs):
        self.calls.append(dict(symbol=symbol, kind=kind, side=side, path=path))
        rows = []
        for row in MANUAL['rows']:
            if row['case'] != self.case or row['side'] != side:
                continue
            relevant = (row['target_symbol'] == symbol and (not path or row['target_path'] == path)) if kind in ('callers','tests') else (row['source_symbol'] == symbol and (not path or row['source_path'] == path))
            if not relevant:
                continue
            if kind == 'tests' and not row['source_path'].split('/')[-1].startswith('test_'):
                continue
            rows.append({k:row[k] for k in ('source_path','source_symbol','target_path','target_symbol','line','relation','resolution')} | {
                'path':row['source_path'], 'symbol':row['source_symbol'],
                'source_id':row['source_path'] + ':' + row['source_symbol'],
                'target_id':row['target_path'] + ':' + row['target_symbol'],
                'confidence':'UNKNOWN', 'artifact_id':'independent-manual-source-control',
                'provenance':{'_origin':'independent_manual_source_control'}})
        status = 'partial'
        if not rows:
            conditions = [r for r in MANUAL['unavailable'] if r['case']==self.case and r['side']==side and (not path or r['source_path']==path)]
            if any(r['status']=='ambiguous' for r in conditions):
                status='ambiguous'
            else:
                status='unavailable'
        return LeadResult(status, 'controlled_source_only_not_extractor_accuracy', 'independent-manual-source-control', json.dumps(rows))


class ObservedTools(SnapshotBundleTools):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.lookup_results=[]
    def _graph_leads(self,*args,**kwargs):
        started=time.perf_counter()
        # Explicit experimental conservative policy, never a hidden production setting.
        if ARM=='combined_defer_last' and self.impact.budget.queries==3 and not self.impact._cache:
            result={'snapshot_id':self.snapshot.id,'revision_sha':self.snapshot.revision(kwargs.get('side','head')),
                    'side':kwargs.get('side','head'),'status':'deferred','matches':[],'lexical_status':'budget_exhausted',
                    'truncated':True,'last_admission_deferral':True}
        elif ARM=='combined_defer_last' and self.impact.budget.queries==3 and not any(
                k[:5]==(args[0],args[1],kwargs.get('side','head'),kwargs.get('path',''),kwargs.get('lexical_symbol','')) for k in self.impact._cache):
            result={'snapshot_id':self.snapshot.id,'revision_sha':self.snapshot.revision(kwargs.get('side','head')),
                    'side':kwargs.get('side','head'),'status':'deferred','matches':[],'lexical_status':'budget_exhausted',
                    'truncated':True,'last_admission_deferral':True}
        else:result=super()._graph_leads(*args,**kwargs)
        self.lookup_results.append({'args':list(args),'kwargs':kwargs,'seconds':time.perf_counter()-started,'result':copy.deepcopy(result)})
        return result


def _spans_from_lookup(result, snapshot):
    spans=[]
    for hit in result.get('matches',[]):
        context=hit.get('context',[])
        if not context:
            continue
        spans.append({'snapshot_id':snapshot.id,'revision_side':_side(result,snapshot),'path':hit['path'],
                      'start_line':context[0]['line'],'end_line':context[-1]['line'],
                      'text':'\n'.join(r['text'] for r in context),'file_sha256':hit.get('content_sha256'),
                      'origin':'lookup_projection'})
    return spans


def _packet_spans(package, snapshot):
    spans=[]
    packets=[*package.get('impact_context',[]),*package.get('contract_context',[])]
    for packet in packets:
        for obs in packet.get('observations',[]):
            spans.append(dict(obs, origin='question_observation'))
        # Accepted baseline request format: source-side identity lives on the group.
        spans.extend(_spans_from_lookup(packet,snapshot))
        generic=packet.get('generic_context')
        if isinstance(generic,dict):
            spans.extend(_spans_from_lookup(generic,snapshot))
    return spans,packets


def _covers(span,witness,snapshot):
    return (span.get('snapshot_id')==snapshot.id and span.get('revision_side')==witness['side']
        and span.get('path')==witness['path'] and span.get('file_sha256')==witness['file_sha256']
        and span.get('start_line',0)<=witness['start_line']<=witness['end_line']<=span.get('end_line',0)
        and witness['required_text'] in span.get('text',''))


def _question_matches(actual,expected):
    return (actual.get('path')==expected['unit_path'] and actual.get('symbol')==expected['owner']
        and actual.get('side')==expected['side'] and actual.get('relation')==expected['relation']
        and actual.get('role')==expected['role']
        and (not expected.get('call_span') or list(actual.get('call_span',[]))==[expected['call_span']['start_line'],expected['call_span']['end_line']]))


def _score(case,snapshot,lookups,observations,questions,sdk_bodies):
    retrieved=[*observations]
    for item in lookups:
        retrieved.extend(_spans_from_lookup(item['result'],snapshot))
    sdk_spans=[];sdk_packets=[]
    for request in sdk_bodies:
        message=request['messages'][-1]['content']
        try:
            package=json.loads(message.split('\nPACKAGE\n',1)[1])
        except (IndexError,ValueError):
            continue
        spans,packets=_packet_spans(package,snapshot);sdk_spans.extend(spans);sdk_packets.extend(packets)
    all_messages='\n'.join(m['content'] for b in sdk_bodies for m in b['messages'])
    rows=[]
    for expected in case['questions']:
        relevant=[r for r in questions if _question_matches(r.get('question',{}),expected)]
        record_spans=[o for r in relevant for o in r.get('observations',[])]
        # Actual delivered body may be deduplicated into another packet; references still bind it.
        sdk_present={s.get('id'):s for s in sdk_spans if s.get('id')}
        delivered_refs={ref for p in sdk_packets if _question_matches(p.get('question',{}),expected) for ref in p.get('observation_refs',[])}
        raw_hits=[any(_covers(s,w,snapshot) for s in retrieved) for w in expected['witnesses']]
        retained=[any(_covers(s,w,snapshot) for s in sdk_spans) for w in expected['witnesses']]
        role_retained=[any(ref in sdk_present and _covers(sdk_present[ref],w,snapshot) for ref in delivered_refs) for w in expected['witnesses']]
        wrong_side=sum(1 for r in relevant for s in r.get('observations',[]) if s.get('revision_side')!=expected['side'])
        wrong_role=sum(1 for r in relevant for s in r.get('observations',[]) if not any(_covers(s,w,snapshot) for w in expected['witnesses']))
        rows.append({'id':expected['id'],'supported':expected['supported'],'witness_count':len(expected['witnesses']),
            'retrieved':raw_hits,'sdk_retained':retained,'role_sdk_retained':role_retained,
            'required_text_anywhere_in_messages':[w['required_text'] in all_messages for w in expected['witnesses']],
            'recorded_role_outcomes':[r.get('role_status') for r in relevant],
            'recorded_reasons':[r.get('reason') for r in relevant],
            'wrong_side_role_observations':wrong_side,'wrong_role_observations':wrong_role,
            'lookup_success_is_not_role_fulfillment':True,
            'matched_question_ids':[r['question']['id'] for r in relevant]})
    annotated=[w for q in case['questions'] for w in q['witnesses']]
    lookup_spans=[s for item in lookups for s in _spans_from_lookup(item['result'],snapshot)]
    irrelevant_candidates=sum(not any(_covers(s,w,snapshot) for w in annotated) for s in lookup_spans)
    sdk_irrelevant=sum(not any(_covers(s,w,snapshot) for w in annotated) for s in sdk_spans)
    seen_ids=set();duplicate_ids=0;seen_text=set();duplicate_text_chars=0
    for span in sdk_spans:
        identity=tuple(span.get(k) for k in ('snapshot_id','revision_side','path','start_line','end_line','file_sha256'))
        duplicate_ids+=identity in seen_ids;seen_ids.add(identity)
        if span.get('text') in seen_text:duplicate_text_chars+=len(span.get('text',''))
        seen_text.add(span.get('text'))
    matched_ids={qid for r in rows for qid in r['matched_question_ids']}
    extra_questions=[{'question':r.get('question'), 'role_status':r.get('role_status'), 'reason':r.get('reason')} for r in questions if r.get('question',{}).get('id') not in matched_ids]
    return {'roles':rows,'actual_planner_question_count':len(questions),
        'unmatched_expected_role_ids':[r['id'] for r in rows if not r['matched_question_ids']],
        'unmatched_actual_questions':extra_questions,'retrieved_witnesses':sum(sum(r['retrieved']) for r in rows),
        'sdk_retained_witnesses':sum(sum(r['sdk_retained']) for r in rows),
        'role_sdk_retained_witnesses':sum(sum(r['role_sdk_retained']) for r in rows),
        'witness_denominator':sum(r['witness_count'] for r in rows),'required_role_denominator':len(rows),
        'lookup_candidate_spans':len(lookup_spans),'lookup_candidates_not_covering_gold':irrelevant_candidates,
        'sdk_context_spans':len(sdk_spans),'sdk_spans_not_covering_gold':sdk_irrelevant,
        'sdk_duplicate_side_bound_span_instances':duplicate_ids,'sdk_identical_text_duplicate_characters':duplicate_text_chars,
        'analytical_sufficiency':'not established','semantic_correctness':'not verified','actual_token_consumption':'unknown'}


@pytest.mark.parametrize('case',GOLD['cases'],ids=[c['id'] for c in GOLD['cases']])
def test_evaluation_case(case,tmp_path,monkeypatch,ollama_server):
    requests,state=ollama_server
    monkeypatch.setenv('GIT_AUTHOR_DATE','2026-12-18T00:00:00Z')
    monkeypatch.setenv('GIT_COMMITTER_DATE','2026-12-18T00:00:00Z')
    root=tmp_path/'target';root.mkdir()
    git(root,'init');git(root,'config','user.name','03A independent source fixture');git(root,'config','user.email','fixture@invalid')
    memberships=[{str(p.relative_to(Path('/evaluation-inputs')/case['id']/side)) for p in (Path('/evaluation-inputs')/case['id']/side).rglob('*.py')} for side in ('base','head')]
    assert memberships[0]==memberships[1], 'frozen fixture membership changed; explicit removal needed for changed-membership pairs'
    for side in ('base','head'):
        for source in sorted((Path('/evaluation-inputs')/case['id']/side).rglob('*.py')):
            relative=str(source.relative_to(Path('/evaluation-inputs')/case['id']/side))
            expected={r['path']:r for r in SOURCE_MANIFEST if r['case']==case['id'] and r['side']==side}
            assert set(expected)==memberships[0]
            assert _digest(source.read_bytes())==expected[relative]['sha256']
            dest=root/relative
            dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(source.read_bytes())
        git(root,'add','.');git(root,'commit','--allow-empty','-m',side)
        if side=='base':base=git(root,'rev-parse','HEAD')
    provider=GitSnapshotProvider(root);snapshot=provider.resolve(base)
    diff=provider.diff(snapshot);units=build_change_units(diff,case['changed_paths'])
    changes=build_change_context(provider,snapshot,case['changed_paths'])
    bundle=Bundle(id='B-EVAL',paths=case['changed_paths'],units=units,change_context={
        'snapshot_id':snapshot.id,'changes':[c.model_dump() for c in changes.changes],
        'limitations':list(changes.limitations),'unresolved_context':list(changes.unresolved_context)})
    manual=ManualProvider(case['id']) if MODE=='manual' else None
    impact=SnapshotLeadRetrieval(provider,snapshot,graph=manual,changed_paths=case['changed_paths'])
    import core.review.context_selection as selection
    if ARM!='baseline':
        if ARM not in {'breadth','combined','combined_defer_last'}:monkeypatch.setattr(selection,'schedule_questions',lambda rows:list(rows))
        if ARM not in {'reuse','combined','combined_defer_last'}:monkeypatch.setattr(selection,'_reusable_source',lambda *a,**kw:None)
        if ARM not in {'fallback','combined','combined_defer_last'}:monkeypatch.setattr(selection,'conditional_fallback',lambda retrieval:False)
        if ARM not in {'combined','combined_defer_last'}:monkeypatch.setattr(selection,'rank_candidates',lambda rows,*a:list(rows))
    captures=[]
    actual_retrieve=selection.retrieve_context_questions
    def observed_retrieve(*a,**kw):
        rows=actual_retrieve(*a,**kw)
        captures.extend(copy.deepcopy(rows))
        return rows
    monkeypatch.setattr(selection,'retrieve_context_questions',observed_retrieve)
    tools=ObservedTools(bundle,index=build_diff_index(diff),provider=provider,snapshot=snapshot,impact=impact)
    read_stats={'calls':0,'bytes':0,'seconds':0.0};actual_read=provider.read
    def counted_read(*args,**kwargs):
        started=time.perf_counter();value=actual_read(*args,**kwargs)
        read_stats['calls']+=1;read_stats['bytes']+=len(value.content);read_stats['seconds']+=time.perf_counter()-started
        return value
    monkeypatch.setattr(provider,'read',counted_read)
    def scripted_response(prompt):
        package=json.loads(prompt.split('\nPACKAGE\n',1)[1])
        assert 'units' in package, 'evaluation is discovery context, not a semantic proof experiment'
        return json.dumps({'assessments':[{'unit_id':u['unit_id'],'behavioral_delta':'Synthetic source change requires independent analysis',
            'contract':'This fixture does not establish behavioral correctness','contract_basis':'source_inference','contract_reference':'source only',
            'outcome':'unassessed','evidence_refs':[u['unit_id']],'missing_evidence':['Analytical sufficiency and semantic correctness remain unestablished'],
            'hypothesis':None} for u in package['units']]})
    state['respond']=scripted_response
    started=time.perf_counter();result=BundleAgent(discovery_protocol='semantic',max_steps=4).run_result(bundle,tools)
    elapsed=time.perf_counter()-started;reads=copy.deepcopy(read_stats)
    bodies=[r['body'] for r in requests]
    observation_values={o.id:o.model_dump(mode='json') for o in tools.source_observations.values()}
    if hasattr(tools.impact,'observations'):
        for obs in tools.impact.observations.values():
            value=obs.model_dump(mode='json')
            assert obs.id not in observation_values or observation_values[obs.id]==value
            observation_values[obs.id]=value
    observations=list(observation_values.values())
    questions=list(getattr(tools,'context_questions',{}).values())
    score=_score(case,snapshot,tools.lookup_results,observations,questions,bodies)
    for expected,scored in zip(case['questions'],score['roles']):
        admitted=[r for r in captures if _question_matches(r.get('question',{}),expected)]
        spans=[o for r in admitted for o in r.get('observations',[])]
        scored['authenticated_complete_capture']=[any(_covers(s,w,snapshot) for s in spans) for w in expected['witnesses']]
        scored['capture_admission_status']=[r.get('capture_status',r.get('role_status')) for r in admitted]
        scored['prepacking_reasons']=[r.get('reason') for r in admitted]
    score['authenticated_complete_captures']=sum(sum(r['authenticated_complete_capture']) for r in score['roles'])
    score['distinct_captured_owners']=len({(r['question']['unit_id'],r['question']['path'],r['question']['symbol']) for r in captures if r.get('observations')})
    score['distinct_delivered_owners']=len({(r['question']['unit_id'],r['question']['path'],r['question']['symbol']) for r in questions if r.get('delivered_to')})
    budget=getattr(tools.impact,'budget',None)
    payload={'case':case['id'],'arm':ARM,'mode':MODE,'prepacking_captures':captures,'snapshot':snapshot.model_dump(mode='json'),'snapshot_id':snapshot.id,
        'source_roots':{'agent':str(Path(sys.modules[BundleAgent.__module__].__file__)),'changes':str(Path(sys.modules[build_change_context.__module__].__file__))},
        'result':result.to_dict(),'questions':questions,'lookups':tools.lookup_results,'observations':observations,
        'sdk_requests':bodies,'score':score,'elapsed_seconds':elapsed,'snapshot_reads':reads,
        'parent_process_highwater_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        'highwater_scope':'cumulative arm pytest process, not independent per-case peak',
        'budget':({'queries':budget.queries,'spans':budget.spans,'chars':budget.chars,'max_queries':budget.max_queries,'max_spans':budget.max_spans,'max_chars':budget.max_chars} if budget else {'query_facade_cap':'none in true accepted plain lexical route'}),
        'manual_provider_calls':manual.calls if manual else [],'fake_usage_counters_are_not_token_measurements':True,
        'request_characters':sum(len(m['content']) for b in bodies for m in b['messages']),
        'request_utf8_bytes':sum(len(m['content'].encode()) for b in bodies for m in b['messages']),
        'schema_characters':sum(len(json.dumps(b.get('format',{}))) for b in bodies),
        'sdk_request_json_characters':sum(len(json.dumps(b)) for b in bodies),
        'sdk_request_json_utf8_bytes':sum(len(json.dumps(b,ensure_ascii=False).encode()) for b in bodies)}
    from tests.artifact_root import artifact_root
    out=artifact_root()/'evaluation';out.mkdir(exist_ok=True)
    (out/(case['id']+'.json')).write_text(json.dumps(payload,indent=2))
    assert bodies and all(b['options']['num_ctx']==8192 and b['options']['num_predict']==1100 for b in bodies)
    assert not result.candidates and not result.hypotheses
    assert payload['source_roots']['agent'].startswith(EXPECTED_CODE_ROOT)
    if budget:
        assert budget.queries<=4 and budget.spans<=20 and budget.chars<=16000
