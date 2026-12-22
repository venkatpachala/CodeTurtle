"""Phase05 annotations on existing proof runs, not a second investigator.

Only backend-authenticated facts have mechanical force. Model judgments remain
source-supported leads; final verification and publication own their decisions.
"""
from __future__ import annotations
import hashlib
import json
from core.domain.finding_verification import DispositionAssessment


def _id(value):return hashlib.sha256(json.dumps(value,sort_keys=True).encode()).hexdigest()[:24]


def authenticated_sources(tools, path=None, ids=None):
    view=getattr(tools,'evidence_view',None)
    if view is None:return []
    return [o for o in view.observations.values() if (path is None or o.path==path)
            and (ids is None or o.id in ids) and o.status in {'success','truncated'} and view.authenticate(o,(o.path,))]


def source_window(tools,path,symbol,side,anchor):
    """Reuse already authenticated complete bytes within the ORIGINAL read caps."""
    view=getattr(tools,'evidence_view',None)
    if view is not None:
        for obs in authenticated_sources(tools,path):
            if obs.revision_side!=side or not view.complete_capture(obs,(path,)):continue
            from core.input.excerpts import capture_excerpt
            excerpt=capture_excerpt(obs.text,path,symbol=symbol,anchor=anchor,max_lines=100,max_chars=4000)
            if not excerpt.complete or excerpt.unresolved_dependencies or excerpt.fragments:continue
            text='\n'.join(f'{n}: {line}' for n,line in enumerate(excerpt.text.splitlines(),excerpt.start_line))
            if len(text)>5000:continue
            return {'path':path,'text':text,'source':'git_snapshot','side':side,'snapshot_id':obs.snapshot_id,
                    'revision_sha':obs.revision_sha,'content_sha256':obs.file_sha256,'truncated':False,
                    'scope':excerpt.scope,'scope_symbol':excerpt.symbol,'start_line':excerpt.start_line,
                    'end_line':excerpt.start_line+len(excerpt.text.splitlines())-1,'unresolved_dependencies':[],
                    'status':'success','reused_observation_id':obs.id}
    return tools.read_source(path,symbol=symbol,side=side,anchor=anchor)


def prepare(hyp,lead,assessment,tools,bundle,questions,resolved,*,admission=None):
    """Build only allegation-applicable obligations and replay mechanical facts."""
    snapshot=getattr(tools,'snapshot',None);sid=snapshot.id if snapshot else ''
    row={'id':'INV-'+_id([sid,hyp.bundle_id,hyp.id,hyp.root_cause_id]),'snapshot_id':sid,
         'hypothesis_id':hyp.id,'root_cause_id':hyp.root_cause_id,'bundle_id':hyp.bundle_id,
         'original_claim':hyp.hypothesis,'trigger':lead.trigger,'discovery_assessment':assessment.model_dump(mode='json'),'expected':lead.expected.model_dump(mode='json'),'contract_basis':assessment.contract_basis,
         'contract_reference':assessment.contract_reference,'requirement':None,
         'obligations':[],'evidence':[],'history':[],'disposition':'unresolved',
         'false_rejection':'not_adjudicated','mechanical_conflict':False,'bounded_refutation':False,
         'semantic_correctness':'not_verified','resources':{}}
    def obligation(role,status,required=True,refs=(),side='comparison',reason=''):
        row['obligations'].append({'id':'IO-'+_id([row['id'],role,side]),'role':role,'side':side,
            'status':status,'required':required,'observation_refs':list(refs),'reason':reason})
    if admission is not None:
        row['evidence_admission']=admission.packet()
        # Model agreement cannot discharge unresolved verification transport.
        for index,gap in enumerate(resolved.gaps):
            if gap.required:
                obligation('evidence:'+str(index),'unresolved',reason=gap.cause)
    allowed_refs={o.id for o in resolved.observations} if resolved else set()
    for q in questions:
        allowed_refs.update(getattr(tools,'context_questions',{}).get(q.id,{}).get('observation_refs',()))
    view=getattr(tools,'evidence_view',None)
    allowed_refs.update(o.id for o in view.observations.values() if o.path==hyp.file) if view else None
    observations=authenticated_sources(tools,ids=allowed_refs)
    for side in ('base','head'):
        selected=[o for o in observations if o.path==hyp.file and o.revision_side==side]
        obligation(side+'_operation','available_uninspected' if selected else 'unavailable',refs=[o.id for o in selected],side=side)
        for o in selected:row['evidence'].append({'proposition':'operation_source','direction':'contextual','side':side,'observation_refs':[o.id],
                                                'authenticity':'authenticated','semantic_entailment':'not_established'})
    original=resolved.packet().get('original_requirements',[]) if resolved else []
    matches=[r for r in original if r.get('requirement',{}).get('id')==assessment.contract_reference]
    if assessment.contract_basis=='explicit_requirement':
        if len(matches)==1:
            row['requirement']=matches[0]
            obligation('expectation_authority','available_uninspected')
        else:obligation('expectation_authority','unavailable',reason='original_requirement_unavailable')
    else:
        obligation('expectation_authority','unresolved',required=False,reason='source_inference_is_not_authoritative_requirement')
    obligation('trigger_and_expected_outcome','unresolved',reason='semantic_interpretation_required')
    obligation('introduced_behavior','unresolved',reason='BASE_HEAD_attribution_required')
    from core.intelligence.call_binding import binding_facts
    facts=binding_facts(observations,sid,view=getattr(tools,'evidence_view',None)) if snapshot else []
    relevant=[f for f in facts if f.get('status')=='resolved' and
              (f.get('callee_path'),f.get('callee'))==(hyp.file,hyp.symbol)]
    row['mechanical_facts']=relevant
    row['unsupported_relationships']=[f for f in facts if f.get('status')!='resolved' and f.get('path')==hyp.file][:32]
    for fact in relevant:
        row['evidence'].append({'proposition':'argument_binding','direction':('supporting' if fact.get('binding')=='incompatible' else 'opposing') if fact['side']=='head' and lead.suspected.kind=='raises' else 'contextual',
            'side':fact['side'],'observation_refs':[fact['caller_observation'],fact['callee_observation']],
            'fact_id':fact['id'],'scope':'argument_shape_only; not reachability or requirement truth','semantic_entailment':'not_established'})
    import re
    caller=re.match(r'([A-Za-z_]\w*)\(',lead.trigger)
    material=(hyp.symbol.startswith('_') or (caller is not None and caller.group(1)!=hyp.symbol)
              or (lead.suspected.kind=='raises' and any(f['side']=='head' and f['binding']=='incompatible' for f in relevant)))
    # Only a directly named supplied caller may narrow execution scope. A
    # partial caller inventory can never refute all ways to reach a helper.
    from core.verification.reachability import none_trigger_reaches_anchor
    caller_checks=[]
    caller_names=set()
    for fact in relevant:
        if fact['side']!='head' or not re.fullmatch(rf"{re.escape(fact['caller'])}\(\s*None\s*\)",lead.trigger):continue
        caller_names.add((fact['path'],fact['caller']))
        caller_obs=next((o for o in observations if o.id==fact['caller_observation']),None)
        reaches=None
        if caller_obs is not None and tools.evidence_view.complete_capture(caller_obs,(caller_obs.path,)):
            snippet=caller_obs.text.splitlines()[fact['call_line']-1]
            _,reaches=none_trigger_reaches_anchor(caller_obs.text,fact['caller'],lead.trigger,snippet)
        caller_checks.append(reaches)
        row['evidence'].append({'proposition':'supplied_caller_reaches_callsite','direction':'contextual',
            'side':'head','observation_refs':[fact['caller_observation']],'scope':lead.trigger,
            'fact_id':fact['id'],'reachable':reaches})
    incomplete=any(f.get('status')=='deferred' or (f.get('side')=='head' and (f.get('path'),f.get('caller')) in caller_names
        and (f.get('status')!='resolved' or (f.get('callee_path'),f.get('callee'))!=(hyp.file,hyp.symbol))) for f in facts)
    if caller_checks and len(caller_names)==1:
        # Positive reachability of one call prevents refuting the supplied
        # caller. Missing/dynamic facts never establish helper absence.
        reaches=True if any(v is True for v in caller_checks) else None if incomplete or any(v is None for v in caller_checks) else False
        if reaches is not None:
            row['claimed_caller_reachable']=reaches
            row['evidence'].append({'proposition':'supplied_caller_reaches_helper','direction':'supporting' if reaches else 'opposing',
                'side':'head','scope':lead.trigger,'callsite_count':len(caller_checks)})
    row['context_question_ids']=[]
    if material and not any(q.relation!='none' for q in questions):
        obligation('relationship:execution_scope','satisfied' if 'claimed_caller_reachable' in row else 'unresolved',reason='bounded_supplied_caller_check' if 'claimed_caller_reachable' in row else 'applicable_caller_or_precondition_not_established')
    if material:
        for q in questions:
            if q.relation=='none':continue
            record=getattr(tools,'context_questions',{}).get(q.id,{})
            state=record.get('role_status','unresolved')
            obligation('relationship:'+q.id,'available_uninspected' if record.get('observation_refs') else
                       state if state in {'unavailable','ambiguous','clipped','deferred'} else 'unresolved',
                       refs=record.get('observation_refs',()),side=q.side,reason=record.get('reason','relationship_unknown'))
            row['context_question_ids'].append(q.id)
    # Reuse existing supplied-call evaluator, NEVER sample a model's expectation.
    complete={}
    view=getattr(tools,'evidence_view',None)
    for side in ('base','head'):
        complete[side]=next((o for o in observations if o.path==hyp.file and o.revision_side==side and view.complete_capture(o,(hyp.file,))),None)
    row['invocation_status']='unsupported'
    if all(complete.values()):
        from core.intelligence.behavior import _functions,compare_invocation,Unsupported
        from core.verification.pure_contract import direct_call_inputs
        try:
            parameters=_functions(complete['head'].text)[hyp.symbol][2]
            inputs=direct_call_inputs(lead.trigger,hyp.symbol,parameters)
            fact=compare_invocation(complete['base'].text,complete['head'].text,hyp.symbol,inputs) if inputs is not None else None
        except (KeyError,ValueError,SyntaxError,Unsupported,RecursionError):fact=None
        if fact is not None:
            row['invocation_status']='evaluated';row['invocation']=fact
            row['evidence'].append({'proposition':'supplied_invocation_outcomes','direction':'contextual','side':'comparison',
                'observation_refs':[complete[s].id for s in ('base','head')],'fact':fact,'scope':'one invocation; expectation authority separate'})
    for name in ('queries','spans','chars','max_queries','max_spans','max_chars','max_seconds'):
        budget=getattr(getattr(tools,'impact',None),'budget',None)
        if budget is not None:row['resources'][name]=getattr(budget,name)
    row['history'].append({'stage':'obligations_prepared','disposition':'unresolved','reason':'authenticity_is_not_entailment'})
    return row


def packet(row):
    value = {k:row[k] for k in ('id','hypothesis_id','root_cause_id','contract_basis','contract_reference',
        'requirement','obligations','evidence','mechanical_facts','unsupported_relationships','invocation_status')}
    if 'evidence_admission' in row:value['evidence_admission']=row['evidence_admission']
    return value


def blocked(row):
    return any(o['required'] and (o['status'] in {'unavailable','ambiguous','clipped','deferred'} or (o['role'].startswith(('relationship:','evidence:')) and o['status']!='satisfied')) for o in row['obligations'])


def delivered_roles(row,tools):
    """Role fulfillment comes from authenticated request transport, not citations."""
    for ob in row['obligations']:
        if not ob['role'].startswith('relationship:'):continue
        q=getattr(tools,'context_questions',{}).get(ob['role'].split(':',1)[1],{})
        if q.get('role_status')=='fulfilled' and any(s.startswith('semantic_proof') for s in q.get('delivered_to',())):
            ob['status']='satisfied'
        elif q.get('role_status') in {'clipped','deferred','unavailable','ambiguous'}:
            ob['status']=q['role_status']
            ob['reason']=q.get('reason','relationship_unresolved')


def inspect_guard(row,hyp,lead,tools,head_code):
    """Reuse the final verifier's narrow None-path predicate on exact HEAD bytes."""
    if not head_code:return
    from core.verification.reachability import none_trigger_reaches_anchor
    view=getattr(tools,'evidence_view',None)
    head=next((o for o in authenticated_sources(tools,hyp.file)
               if o.revision_side=='head' and view.complete_capture(o,(hyp.file,))),None)
    if head is None:return
    _,reaches=none_trigger_reaches_anchor(head.text,hyp.symbol,lead.trigger,head_code)
    row['head_operation_reachable']=reaches
    if reaches is False:
        row['evidence'].append({'proposition':'trigger_reaches_claimed_operation','direction':'opposing',
            'side':'head','observation_refs':[head.id],'scope':lead.trigger,
            'reason':'existing_bounded_HEAD_guard_check','semantic_entailment':'bounded_operation_unreachable'})


def conclude(row,proof,assessment,*,spans=(),reason='',validated_support=False):
    """Resolve bounded propositions; a citation or model verdict alone is insufficient."""
    row['assessment']=assessment.model_dump(mode='json')
    row['model_judgment']=proof.model_dump(mode='json') if proof else None
    row['disposition']='deferred' if assessment.work_status=='deferred' else 'unresolved'
    transport_pending=any(o['required'] and o['role'].startswith('evidence:') and o['status']!='satisfied'
                          for o in row['obligations'])
    if proof:
        fact=row.get('invocation')
        comparable=(fact is not None and row['expected']['property'] in {'return','return_value'}
                    and row['expected']['kind'] in {'return_value','raises'})
        if comparable and proof.base and proof.head:
            row['mechanical_conflict']=any(
                (getattr(proof,side).kind,getattr(proof,side).value)!=(fact[side]['kind'],fact[side]['value'])
                for side in ('base','head'))
        for ob in row['obligations']:
            # Validated transition checks both side-specific citations. Other
            # available observations remain uninspected unless their role was
            # independently fulfilled by the existing context-question path.
            if validated_support and ob['role'] in {'base_operation','head_operation'}:
                ob['status']='satisfied'
            if ob['role']=='expectation_authority' and row.get('requirement'):
                ob['status']='satisfied'  # exact authenticated text transported
        if validated_support and not row['mechanical_conflict'] and not blocked(row):
            row['disposition']='supported'
            for ob in row['obligations']:
                if ob['role'] in {'trigger_and_expected_outcome','introduced_behavior'}:ob['status']='satisfied'
        # This refutes only the supplied pure invocation, never all callers or
        # an inferred requirement. No source or target code is executed.
        if comparable and not transport_pending and not row['mechanical_conflict'] and not proof.missing_evidence and (
                fact['head']['kind'],fact['head']['value']) == (row['expected']['kind'],row['expected']['value']):
            row['bounded_refutation']=True
            row['disposition']='refuted'
            reason='authenticated_supplied_invocation_preserves_expected_outcome'
            row['refutation_scope']={'symbol':fact['symbol'],'inputs':fact['inputs']}
            for ob in row['obligations']:
                if ob['role'] in {'base_operation','head_operation','trigger_and_expected_outcome','introduced_behavior'}:
                    ob['status']='satisfied'
    if proof and row.get('head_operation_reachable') is False:
        # An irrelevant operation citation does not refute the original claim:
        # a different operation in this function may still fail.
        row['disposition']='unresolved'
        reason='cited_HEAD_operation_unreachable; alternate_operations_unresolved'
    if proof and not transport_pending and row.get('claimed_caller_reachable') is False and not proof.missing_evidence:
        row['bounded_refutation']=True
        row['disposition']='refuted'
        row['refutation_scope']={'trigger':row['trigger'],'operation':'cited_HEAD_operation'}
        reason='authenticated_HEAD_guard_blocks_supplied_trigger'
        for ob in row['obligations']:
            if ob['role'] in {'base_operation','head_operation','trigger_and_expected_outcome','introduced_behavior'}:ob['status']='satisfied'
    if row['disposition']=='unresolved' and any(o['required'] and o['status']=='deferred' for o in row['obligations']):
        row['disposition']='deferred'
    if row['mechanical_conflict']:reason='model_judgment_conflicts_with_authenticated_invocation'
    row['assessment']=DispositionAssessment(work_status='deferred' if row['disposition']=='deferred' else assessment.work_status,
        protocol_status=assessment.protocol_status,evidence_status='valid' if row['disposition']=='refuted' else assessment.evidence_status,
        reported_conclusion=assessment.reported_conclusion,
        disposition='source_supported' if row['disposition']=='supported' else row['disposition'],
        semantic_check='bounded_refuted' if row['bounded_refutation'] else 'not_established',
        reason_category=assessment.reason_category,reason_code=reason or assessment.reason_code).model_dump(mode='json')
    row['reason']=reason or (proof.reason if proof else assessment.reason_code)
    row['history'].append({'stage':'investigation','disposition':row['disposition'],'reason':row['reason'],
                           'protocol_status':assessment.protocol_status,'evidence_status':assessment.evidence_status})
    return row['disposition']


def finalize(runs,candidates,dropped,verification_records,findings):
    """Append final runtime outcomes without altering producer evidence/verdicts."""
    # Runtime IDs and bundle-local hypothesis IDs are separate identities.
    for run in runs:
        for proof in run.get('proof_runs',()):
            row=proof.get('investigation')
            if not row:continue
            selected=[c for c in candidates if c.bundle_id==run.get('bundle_id') and c.hypothesis_id==row['hypothesis_id']]
            row['candidate_ids']=[c.candidate_id for c in selected]
            finals=[v for v in verification_records if v.candidate_id in row['candidate_ids']]
            row['verification_ids']=[v.id for v in finals]
            row['publication']='promoted' if any(getattr(f,'candidate_id',None) in row['candidate_ids'] for f in findings) else 'not_promoted'
            row['final_disposition']=row['disposition']
            for value in finals:
                row['final_disposition']=('supported' if value.verdict=='supported' else 'refuted' if value.verdict=='refuted' else 'unresolved') if not row.get('mechanical_conflict') else 'unresolved'
                row['history'].append({'stage':'final_verification','verification_id':value.id,'disposition':row['final_disposition'],
                    'reason':value.reason,'assessment':value.assessment.model_dump(mode='json') if value.assessment else None})
            row['rejection_reasons']=[{'stage':d.get('stage','qualification_or_reflection'),'reason':d.get('drop_reason','unknown')}
                 for d in dropped if d.get('candidate_id') in row['candidate_ids']]
            for rejection in row['rejection_reasons']:
                row['history'].append({'stage':rejection['stage'],'disposition':'unresolved','reason':rejection['reason']})
            if row['rejection_reasons'] and not finals:row['final_disposition']='unresolved'
            row['first_loss_stage']=('investigation' if row['disposition'] in {'unresolved','deferred'} else
                'qualification_or_reflection' if row['rejection_reasons'] and not finals else
                'final_verification' if finals and row['final_disposition'] in {'unresolved','deferred','refuted'} else
                'none' if row['publication']=='promoted' else 'not_promoted')
            row['history'].append({'stage':'publication','disposition':row['final_disposition'],'reason':row['publication']})
