"""Phase05 annotations on existing proof runs, not a second investigator.

Only backend-authenticated facts have mechanical force. Model judgments remain
source-supported leads; final verification and publication own their decisions.
"""
from __future__ import annotations
import ast
from dataclasses import dataclass
import hashlib
import json
from typing import Literal

from core.domain.finding_verification import DispositionAssessment, EvidenceContext, SourceReference
from core.review.evidence_transport import operation_capture


def _id(value):return hashlib.sha256(json.dumps(value,sort_keys=True).encode()).hexdigest()[:24]


def consumer_target(symbol, trigger):
    """Identify a proposed two-operation scope, without establishing dispatch."""
    owner, dot, member = symbol.partition('.')
    prefix = f'Construct {owner}(); call '
    if not dot or member != '__init__' or not owner.isidentifier() or not trigger.startswith(prefix):
        return None
    try:
        call = ast.parse(trigger[len(prefix):].removesuffix('.'), mode='eval').body
        if (isinstance(call, ast.Call) and not call.args and not call.keywords
                and isinstance(call.func, ast.Attribute) and isinstance(call.func.value, ast.Name)
                and call.func.attr.isidentifier() and not call.func.attr.startswith('__')):
            return owner + '.' + call.func.attr
    except (ValueError, SyntaxError, RecursionError):
        pass
    return None


def authenticated_sources(tools, path=None, ids=None):
    view=getattr(tools,'evidence_view',None)
    if view is None:return []
    return [o for o in view.observations.values() if (path is None or o.path==path)
            and (ids is None or o.id in ids) and o.status in {'success','truncated'} and view.authenticate(o,(o.path,))]


def source_window(tools,path,symbol,side,anchor):
    """Reuse already authenticated complete bytes within the ORIGINAL read caps."""
    view=getattr(tools,'evidence_view',None)
    if view is not None:
        from core.input.excerpts import capture_excerpt

        adaptive = bool(symbol and getattr(getattr(getattr(tools, 'impact', None), 'budget', None), 'ceilings', ()))
        max_lines, max_chars, max_rendered = (300, 8500, 12000) if adaptive else (100, 4000, 5000)
        for obs in authenticated_sources(tools, path):
            if obs.revision_side != side:
                continue
            capture = operation_capture(view, obs, paths=(path,), path=path, symbol=symbol, anchor=anchor)
            if capture is None:
                continue
            if capture['coverage'] == 'complete_file':
                excerpt = capture_excerpt(obs.text, path, symbol=symbol, anchor=anchor,
                    max_lines=max_lines, max_chars=max_chars, prefer_symbol=adaptive)
                if not excerpt.complete or excerpt.fragments:
                    continue
                body, first, scope, scope_symbol = excerpt.text, excerpt.start_line, excerpt.scope, excerpt.symbol
                dependencies = list(excerpt.unresolved_dependencies)
                status = 'truncated' if dependencies or obs.status == 'truncated' else 'success'
            else:
                body, first, scope, scope_symbol = obs.text, obs.start_line, obs.scope, obs.scope_symbol
                dependencies = capture['dependencies']
                status = obs.status
            lines = body.splitlines()
            text = '\n'.join(f'{n}: {line}' for n, line in enumerate(lines, first))
            if len(lines) > max_lines or len(body) > max_chars or len(text) > max_rendered:
                continue
            return {'path':path,'text':text,'source':'git_snapshot','side':side,'snapshot_id':obs.snapshot_id,
                    'revision_sha':obs.revision_sha,'content_sha256':obs.file_sha256,'truncated':status=='truncated',
                    'scope':scope,'scope_symbol':scope_symbol,'start_line':first,
                    'end_line':first+len(lines)-1,'unresolved_dependencies':dependencies,
                    'status':status,'reused_observation_id':obs.id}
    return tools.read_source(path,symbol=symbol,side=side,anchor=anchor)


def _operation_bounds(full, symbol):
    from core.input.excerpts import lexical_dependencies
    from core.intelligence.python_symbols import FUNCTION, definitions_by_name, first_line

    if len(full.text) > 64_000 or not full.path.endswith('.py'):
        return None
    try:
        tree = ast.parse(full.text)
        runtime, _ = definitions_by_name(tree)
        matches = runtime.get(symbol, ())
        if len(matches) != 1 or not isinstance(matches[0], FUNCTION):
            return None
        node = matches[0]
        if lexical_dependencies(tree, node, symbol):
            return None
        return first_line(node), node.end_lineno
    except (SyntaxError, RecursionError, ValueError):
        return None


def reconcile_source_references(context, view, *, paths, path, symbol):
    """Prefer a separately authenticated full file over the same partial window.

    The partial producer record remains intact. Invalid references remain in
    the context so the existing resolver rejects them. Incomplete windows are
    never combined and other paths retain their own required evidence.
    """
    try:
        context = EvidenceContext.model_validate(context.model_dump(mode='json'))
    except (AttributeError, TypeError, ValueError):
        return context, ()
    if context.snapshot_id != view.snapshot.id or path not in context.required_paths or path not in paths:
        return context, ()
    complete = {}
    for obs in view.observations.values():
        if obs.path == path and obs.status == 'success' and view.complete_capture(obs, paths):
            complete.setdefault((obs.revision_side, obs.revision_sha, obs.file_sha256), obs)
    selected, attempts, bounds = {}, [], {}
    for ref in context.sources:
        obs = view.observations.get(ref.observation_id)
        if (obs is not None and obs.path == path and obs.status == 'truncated'
                and obs.scope == 'python_function' and obs.scope_symbol == symbol
                and not obs.unresolved_dependencies and view.authenticate(obs, paths)):
            replacement = complete.get((obs.revision_side, obs.revision_sha, obs.file_sha256))
            if replacement is not None and replacement.id not in bounds:
                bounds[replacement.id] = _operation_bounds(replacement, symbol)
            operation = bounds.get(replacement.id) if replacement else None
            if operation and operation[0] <= obs.start_line <= obs.end_line <= operation[1]:
                attempts.append({'action': 'reuse_complete_source', 'status': 'resolved',
                    'from_observation': obs.id, 'to_observation': replacement.id, 'path': path,
                    'side': obs.revision_side, 'revision_sha': obs.revision_sha,
                    'start_line': obs.start_line, 'end_line': obs.end_line,
                    'reason': 'authenticated_full_file_covers_same_operation_range'})
                ref = SourceReference(snapshot_id=context.snapshot_id, observation_id=replacement.id,
                    required=ref.required)
        # Preserve requiredness when replaced references converge.
        prior = selected.get(ref.observation_id)
        if prior is None or ref.required:
            selected[ref.observation_id] = ref
    if not attempts:
        return context, ()
    return context.model_copy(update={'sources': tuple(selected.values())}), tuple(attempts)


Phase = Literal['candidate', 'verification']
ObligationStatus = Literal['satisfied', 'available_uninspected', 'unavailable', 'ambiguous',
                           'clipped', 'deferred', 'unresolved', 'unsupported', 'conflicting']


@dataclass(frozen=True)
class ObligationScope:
    role: str
    side: str
    path: str
    revision_sha: str
    operation: str
    source_range: tuple[int, int] | None
    reference: str
    expected_scope: str

    def identity(self):
        return [self.role, self.side, self.path, self.revision_sha, self.operation,
                self.source_range, self.reference, self.expected_scope]


def prepare(hyp,lead,assessment,tools,bundle,questions,resolved,*,admission=None,source_resolution=()):
    """Build only allegation-applicable obligations and replay mechanical facts."""
    snapshot=getattr(tools,'snapshot',None);sid=snapshot.id if snapshot else ''
    row={'id':'INV-'+_id([sid,hyp.bundle_id,hyp.id,hyp.root_cause_id]),'snapshot_id':sid,
         'hypothesis_id':hyp.id,'root_cause_id':hyp.root_cause_id,'bundle_id':hyp.bundle_id,
         'original_claim':hyp.hypothesis,'trigger':lead.trigger,'discovery_assessment':assessment.model_dump(mode='json'),'expected':lead.expected.model_dump(mode='json'),'contract_basis':assessment.contract_basis,
         'contract_reference':assessment.contract_reference,'requirement':None,
         'obligations':[],'evidence':[],'history':[],'disposition':'unresolved',
         'false_rejection':'not_adjudicated','mechanical_conflict':False,'bounded_refutation':False,
         'semantic_correctness':'not_verified','resources':{},
         'source_resolution':list(source_resolution)}
    obligations_by_id = {}

    def obligation(role, status: ObligationStatus, required=True, refs=(), side='comparison',
                   reason='', *, path=hyp.file, reference='', scope='', source_range=None,
                   validation_stage: Phase = 'candidate', attempts=()):
        revision = snapshot.revision(side) if snapshot is not None and side in {'base', 'head'} else ''
        identity = ObligationScope(role, side, path, revision, hyp.symbol, source_range, reference, scope)
        identity_key = 'IO-' + _id([row['id'], identity.identity()])
        if identity_key in obligations_by_id:
            existing = obligations_by_id[identity_key]
            existing['observation_refs'] = list(dict.fromkeys([*existing['observation_refs'], *refs]))
            return
        value = {'id': identity_key, 'role': role, 'side': side, 'status': status, 'required': required,
            'observation_refs': list(refs), 'reason': reason, 'snapshot_id': sid,
            'hypothesis_id': hyp.id, 'root_cause_id': hyp.root_cause_id,
            'repository_identity': snapshot.repository_identity if snapshot else '',
            'revision_sha': revision, 'path': path, 'operation': hyp.symbol,
            'source_range': list(source_range) if source_range else None,
            'expected_scope': scope, 'reference': reference, 'validation_stage': validation_stage,
            'resolution_attempts': list(attempts)}
        # Keep the original requirement flag and validation stage authoritative.
        value['claim_role'] = {
            'trigger_and_expected_outcome': 'trigger',
            'introduced_behavior': 'revision_attribution',
            'consumer_source': 'consequence',
            'expectation_authority': 'requirement_authority',
            'conditional': 'conditional_assumption',
            'relationship': 'execution_context',
        }.get(role.partition(':')[0], 'supporting_source')
        obligations_by_id[identity_key] = value
        row['obligations'].append(value)

    operations = {}
    if admission is not None:
        row['evidence_admission']=admission.packet()
        operations = {o['side']: o for o in row['evidence_admission'].get('operations', ())}
        view = getattr(tools, 'evidence_view', None)
        for gap in resolved.gaps:
            if not gap.required:
                continue
            obs = view.observations.get(gap.reference) if view and gap.cause == 'incomplete source scope' else None
            path, side = hyp.file, 'comparison'
            source_range, refs = None, ()
            if obs is not None and view.authenticate(obs, (obs.path,)):
                path, side = obs.path, obs.revision_side
                source_range, refs = (obs.start_line, obs.end_line), (obs.id,)
            elif gap.cause == 'required source path unavailable or incomplete':
                side, _, path = gap.reference.partition(':')
            operation = operations.get(side, {})
            local_scope = (
                path == hyp.file and bool(operation)
                and operation['coverage'] != 'authenticated_absence'
                and (gap.cause == 'required source path unavailable or incomplete'
                    or (obs is not None and operation['observation_id'] == obs.id))
            )
            attempts = [{'action': 'inspect_authenticated_operation', 'status': 'partially_resolved',
                         'observation_id': operation['observation_id'],
                         'reason': 'whole_operation_available_dependency_coverage_unresolved'}] if local_scope else ()
            obligation('evidence:'+gap.cause, 'unresolved', side=side, refs=refs,
                reason=gap.cause, path=path, reference=gap.reference, source_range=source_range,
                scope='dependency_coverage' if local_scope else 'strict_evidence_context', attempts=attempts)
    allowed_refs={o.id for o in resolved.observations} if resolved else set()
    for q in questions:
        allowed_refs.update(getattr(tools,'context_questions',{}).get(q.id,{}).get('observation_refs',()))
    view=getattr(tools,'evidence_view',None)
    allowed_refs.update(o.id for o in view.observations.values() if o.path==hyp.file) if view else None
    observations=authenticated_sources(tools,ids=allowed_refs)
    for side in ('base','head'):
        selected=[o for o in observations if o.path==hyp.file and o.revision_side==side]
        admitted_operation = operations.get(side, {})
        source_range = (admitted_operation['start_line'], admitted_operation['end_line']) if admitted_operation else None
        attempts = [a for a in source_resolution if a['side'] == side]
        if admitted_operation:
            attempts.append({'action': 'authenticate_operation_scope', 'status': 'resolved',
                'observation_id': admitted_operation['observation_id'], 'reason': admitted_operation['coverage']})
        obligation(side+'_operation','available_uninspected' if selected else 'unavailable',
            refs=[o.id for o in selected], side=side, scope='complete_operation', source_range=source_range,
            attempts=attempts)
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
    target = consumer_target(hyp.symbol, lead.trigger)
    if target:
        row['consumer_target'] = target
        obligation('consumer_source', 'unresolved', side='head', scope='complete_consumer_operation',
                   reason='exact_downstream_source_must_be_delivered')
    from core.intelligence.call_binding import binding_facts
    facts=binding_facts(observations,sid,view=getattr(tools,'evidence_view',None)) if snapshot else []
    relevant=[f for f in facts if f.get('status')=='resolved' and
              (f.get('callee_path'),f.get('callee'))==(hyp.file,hyp.symbol)]
    row['mechanical_facts']=relevant
    if view is not None and '.' in hyp.symbol:
        from core.intelligence.receiver_provenance import receiver_leads

        owner = hyp.symbol.split('.', 1)[0]
        row['receiver_navigation_leads'] = [
            lead for lead in receiver_leads(observations, view=view)
            if (lead['definition_path'], lead['candidate_class']) == (hyp.file, owner)
        ]
    row['unsupported_relationships']=[f for f in facts if f.get('status')!='resolved' and f.get('path')==hyp.file][:32]
    for fact in relevant:
        row['evidence'].append({'proposition':'argument_binding','direction':('supporting' if fact.get('binding')=='incompatible' else 'opposing') if fact['side']=='head' and lead.suspected.kind=='raises' else 'contextual',
            'side':fact['side'],'observation_refs':[fact['caller_observation'],fact['callee_observation']],
            'fact_id':fact['id'],'scope':'argument_shape_only; not reachability or requirement truth','semantic_entailment':'not_established'})
    import re
    caller=re.match(r'([A-Za-z_]\w*)\(',lead.trigger)
    material=(hyp.symbol.startswith('_') or (caller is not None and caller.group(1)!=hyp.symbol)
              or (lead.suspected.kind=='raises' and any(f['side']=='head' and f['binding']=='incompatible' for f in relevant)))
    row['claim_scope'] = 'caller_or_precondition' if material else 'direct_operation'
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
                       refs=record.get('observation_refs',()),side=q.side,reason=record.get('reason','relationship_unknown'),
                       reference=q.id,scope=q.relation)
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
    if view is not None and operations and row['invocation_status'] == 'unsupported':
        from core.intelligence.conditional_invocation import compare_claim

        conditional = compare_claim(view, operations, hyp.file, hyp.symbol, lead.trigger)
        row['conditional_invocation'] = conditional
        if conditional['status'] == 'evaluated':
            row['invocation_status'] = 'evaluated'
            row['invocation'] = {side: conditional[side] for side in ('base', 'head')}
            for role in ('receiver_feasibility', 'ordinary_dispatch', 'expectation_authority'):
                obligation('conditional:' + role, 'unresolved', scope='conditional_source_only',
                           validation_stage='verification', reason='independent_evidence_required')
    for name in ('queries','spans','chars','max_queries','max_spans','max_chars','max_seconds'):
        budget=getattr(getattr(tools,'impact',None),'budget',None)
        if budget is not None:row['resources'][name]=getattr(budget,name)
    row['history'].append({'stage':'obligations_prepared','disposition':'unresolved','reason':'authenticity_is_not_entailment'})
    return row


def packet(row):
    value = {k:row[k] for k in ('id','hypothesis_id','root_cause_id','contract_basis','contract_reference',
        'requirement','obligations','evidence','mechanical_facts','unsupported_relationships','invocation_status')}
    # Identity and replay diagnostics live in the trace. The proof request
    # already carries the directional operation and original gap identities.
    value['obligations'] = [{key: obligation[key] for key in ('id', 'role', 'side', 'status',
        'required', 'observation_refs', 'reason')} for obligation in row['obligations']]
    if 'evidence_admission' in row:value['evidence_admission']=row['evidence_admission']
    conditional = row.get('conditional_invocation', {})
    if conditional.get('status') == 'evaluated':
        value['conditional_scope'] = {'scope': conditional['scope'],
            'receiver_state': {side: conditional['paths'][side]['receiver_state'] for side in ('base', 'head')},
            'authority': 'not_established', 'public_reachability': 'not_established'}
    return value


def _candidate_blockers(row):
    return [o for o in row['obligations'] if o['required'] and o.get('validation_stage', 'candidate') == 'candidate'
        and (o['status'] in {'unavailable', 'ambiguous', 'clipped', 'deferred', 'unsupported', 'conflicting'}
             or ((o['role'] == 'consumer_source' or o['role'].startswith(('relationship:', 'evidence:')))
                 and o['status'] != 'satisfied'))
    ]


def blocked(row):
    return bool(_candidate_blockers(row))


def recover_claim_context(tools, ledger, hypothesis, changes, *, calls, review_budget):
    """Seek one downstream operation, within the existing shared lookup limits."""
    from core.review.source_tools import SourceRequest, directed_limit, explore

    obligation = next((item for item in ledger['obligations']
                       if item['role'] == 'introduced_behavior' and item['status'] == 'unresolved'), None)
    recovery = ledger['context_recovery'] = {'attempts': [], 'stop_reason': 'no_applicable_obligation'}
    if obligation is None:
        return None
    if '.' not in hypothesis.symbol:
        impact = getattr(tools, 'impact_records', {}).get((hypothesis.file, hypothesis.symbol), {})
        if not impact.get('flow_seed') and not (impact.get('signature_delta') or {}).get('changed_defaults'):
            return None
    recovery['obligation_id'] = obligation['id']
    recovery['stop_reason'] = 'no_changed_source_anchor'
    for side in ('head', 'base'):
        if not changes[side]:
            continue
        budget = tools.impact.budget
        try:
            request = SourceRequest(tool='find_value_consumers', side=side, path=hypothesis.file,
                                    query=hypothesis.symbol, line=min(changes[side]), direction='callees')
        except ValueError:
            recovery['stop_reason'] = 'unsupported_operation_identity'
            return None
        with tools.impact._lock:
            if (budget.queries >= budget.max_queries - 1
                or len(tools.impact.directed_requests) >= directed_limit(budget) - 1):
                recovery['stop_reason'] = 'reserve_last_query_for_directed_exploration'
                return None
            entry = explore(tools, request, calls=calls, review_budget=review_budget,
                            origin=hypothesis.id, question='Where is the changed value read downstream?',
                            capacity=True, stage='semantic_proof', model_directed=False)
        outcome = entry['result']
        recovery['attempts'].append({'tool_id': entry['id'], 'side': side,
                                    'status': outcome['status'], 'reason': outcome.get('error', '')})
        if outcome['status'] == 'captured':
            if outcome.get('resolution') == 'default_argument_consumer_lead':
                ledger['default_consumer_required'] = True
            recovery['stop_reason'] = 'one_contextual_consumer_captured'
            obligation['resolution_attempts'].append({'action': 'recover_downstream_source',
                'status': 'available_uninspected', 'observation_id': outcome['observation']['id'],
                'reason': 'syntactic_consumer_only'})
            return entry
        recovery['stop_reason'] = outcome.get('error', 'no_supported_consumer')
    return None


def delivered_roles(row,tools,*,prompt_sha256=None):
    """Role fulfillment comes from authenticated request transport, not citations."""
    for ob in row['obligations']:
        if not ob['role'].startswith('relationship:'):continue
        q=getattr(tools,'context_questions',{}).get(ob['role'].split(':',1)[1],{})
        receipt = (row.get('hypothesis_id'), prompt_sha256)
        if prompt_sha256 and receipt in q.get('proof_delivery_receipts', ()):
            ob['status']='satisfied'
        elif q.get('role_status') in {'clipped','deferred','unavailable','ambiguous'}:
            ob['status']=q['role_status']
            ob['reason']=q.get('reason','relationship_unresolved')
        elif ob['status'] == 'satisfied' and q.get('proof_delivery_receipts'):
            ob.update(status='available_uninspected', reason='required_question_request_omission')
        if q:
            ob.setdefault('resolution_attempts', []).append({'action':'inspect_role_delivery',
                'status':ob['status'], 'reason':ob.get('reason', ''), 'question_id':q.get('id', ob['role'].split(':', 1)[1])})


def inspect_consumer_delivery(row, tools, package):
    """Require exact current-request consumer bytes; acquisition alone is insufficient."""
    target = row.get('consumer_target')
    if not target:
        return
    from core.intelligence.python_symbols import definitions_by_name
    view = tools.evidence_view
    path = next(o['path'] for o in row['obligations'] if o['role'] == 'consumer_source')
    sources = [o for o in authenticated_sources(tools, path) if o.status == 'success' and o.scope == 'file']
    from core.intelligence.receiver_provenance import registration_call
    from core.verification.cross_object_contract import cross_object_path

    contracts, declarations, registrations, cross_paths = {}, {}, {}, {}
    obligation = next(o for o in row['obligations'] if o['role'] == 'consumer_source')
    row.pop('consumer_delivery', None)
    row.pop('registration_target', None)
    row.pop('consumer_contract', None)
    row.pop('consumer_missing', None)
    row.pop('cross_object_targets', None)
    obligation.update(status='unresolved', observation_refs=[], reason='exact_downstream_source_must_be_delivered')
    for side in ('base', 'head'):
        whole = [o for o in sources if o.revision_side == side]
        if len(whole) != 1:
            return
        try:
            tree = ast.parse(whole[0].text)
            definitions, _ = definitions_by_name(tree)
            matches = definitions.get(target, ())
            owner_name = target.rpartition('.')[0]
            owner = definitions.get(owner_name, ())
            if len(matches) != 1 or not isinstance(matches[0], ast.FunctionDef) or len(owner) != 1:
                return
            node = matches[0]
            declarations[side] = (node.lineno, node.end_lineno)
            contracts[side] = ast.get_docstring(owner[0]) or ''
            cross = cross_object_path(whole[0].text, obligation['operation'], target)
            if cross:
                cross_paths[side] = cross
            name = registration_call(node)
            if name is not None:
                symbol = owner_name + '.' + name
                helpers = definitions.get(symbol, ())
                if len(helpers) != 1 or not isinstance(helpers[0], ast.FunctionDef):
                    return
                registrations[side] = (symbol, helpers[0].lineno, helpers[0].end_lineno)
        except (SyntaxError, ValueError, RecursionError, TypeError):
            return
    candidates = list(package.get('context_observations', ()))
    candidates.extend(entry['result']['observation'] for entry in package.get('source_results', ())
                      if entry.get('result', {}).get('observation'))

    def delivered(side, first, last):
        for raw in candidates:
            obs = view.observations.get(raw.get('id'))
            if (obs and obs.model_dump(mode='json') == raw and obs.path == path and obs.revision_side == side
                    and obs.start_line <= first <= last <= obs.end_line and view.authenticate(obs, (path,))):
                return obs.id
        return None

    if cross_paths:
        if (set(cross_paths) != {'base', 'head'}
                or cross_paths['base'].path != cross_paths['head'].path):
            obligation['reason'] = 'paired_cross_object_scope_unavailable'
            return
        missing, refs = [], []
        for side in ('head', 'base'):
            trace = cross_paths[side]
            for symbol, node in zip(trace.path[1:], trace.operations[1:], strict=True):
                if ref := delivered(side, node.lineno, node.end_lineno):
                    refs.append(ref)
                else:
                    missing.append(dict(side=side, symbol=symbol, first=node.lineno, last=node.end_lineno))
        if missing:
            row['consumer_missing'] = missing
            obligation['reason'] = 'paired_cross_object_source_not_delivered'
            return
        row['cross_object_targets'] = list(cross_paths['head'].path[2:])
        obligation.update(status='satisfied', observation_refs=list(dict.fromkeys(refs)),
                          reason='paired_cross_object_source_delivered')
        row['consumer_delivery'] = {'observation_id': refs[0], 'range': list(declarations['head']),
                                    'runtime_dispatch': 'unestablished'}
        if contracts['base'] == contracts['head']:
            row['consumer_contract'] = contracts['head']
        return

    first, last = declarations['head']
    consumer = delivered('head', first, last)
    refs = [consumer]
    if registrations:
        if (set(registrations) != {'head', 'base'}
                or registrations['head'][0] != registrations['base'][0]):
            obligation['reason'] = 'paired_registration_scope_unavailable'
            return
        missing = []
        for side in ('head', 'base'):
            for symbol, begin, end in [(target, *declarations[side]), registrations[side]]:
                if ref := delivered(side, begin, end):
                    refs.append(ref)
                else:
                    missing.append(dict(side=side, symbol=symbol, first=begin, last=end))
        if missing:
            row['consumer_missing'] = missing
            obligation['reason'] = 'paired_registration_and_consumer_source_not_delivered'
            return
        row['registration_target'] = registrations['head'][0]
    elif consumer is None:
        row['consumer_missing'] = [dict(side='head', symbol=target, first=first, last=last)]
        return
    obligation.update(status='satisfied', observation_refs=list(dict.fromkeys(refs)),
                      reason='exact_current_request_source')
    row['consumer_delivery'] = {'observation_id': consumer, 'range': [first, last],
                                'runtime_dispatch': 'unestablished'}
    if contracts['base'] == contracts['head']:
        row['consumer_contract'] = contracts['head']


def inspect_default_delivery(row, tools, hyp, lead, package):
    """Authorize a small verification capture only after exact consumer delivery."""
    from core.intent.observations import collect_observations
    from core.review.budget import BudgetExceeded
    from core.review.evidence_transport import merge_contexts
    from core.repository_knowledge.graph_artifacts import GraphUnavailable
    from core.verification.default_consumer_contract import compare_default_consumer

    if not hyp.symbol.isidentifier() or lead.trigger != f'{hyp.symbol}()' or lead.expected.kind != 'return_value':
        return None
    view = tools.evidence_view
    for entry in package.get('source_results', ()):
        result = entry.get('result', {})
        if result.get('resolution') != 'default_argument_consumer_lead':
            continue
        relationship = result.get('relationship', {})
        raw = result.get('observation', {})
        obs = view.observations.get(raw.get('id'))
        name = relationship.get('symbol', '')
        if (obs is None or obs.model_dump(mode='json') != raw or obs.revision_side != 'head'
                or relationship.get('origin_path') != hyp.file or relationship.get('origin_symbol') != hyp.symbol
                or '/' in obs.path or not obs.path.endswith('.py') or not name.isidentifier()
                or not view.authenticate(obs, (obs.path,))):
            continue

        module = obs.path.removesuffix('.py')
        index = tools.impact.python_index
        budget = tools.impact.budget
        paths = (hyp.file, obs.path)
        try:
            with tools.impact._lock, budget.active('retrieval'):
                if any(not index.unique_source_module(obs.path, side, budget.deadline())
                       for side in ('base', 'head')):
                    return None
                if not budget.reserve():
                    return None
                sources, gaps = collect_observations(tools.provider, tools.snapshot, paths,
                    max_paths=2, max_chars=4000, max_lines=60, check_remaining=budget.remaining)
                if gaps or any(o.status != 'success' or not view.authenticate(o, paths) for o in sources):
                    return None
                delivered_head = next(o for o in sources if o.path == obs.path and o.revision_side == 'head')
                if delivered_head.file_sha256 != obs.file_sha256:
                    return None
                for source in sources:
                    key = (source.snapshot_id, source.revision_side, source.path,
                           source.start_line, source.end_line, source.file_sha256)
                    if not budget.admit(key, len(source.text)):
                        return None
                facts = compare_default_consumer(sources, hyp.file, hyp.symbol, obs.path, name)
                if facts is None:
                    return None
                view.register(sources)
                tools.source_observations.update({source.id: source for source in sources})
        except (BudgetExceeded, GraphUnavailable, StopIteration):
            return None

        line = facts['head']['line']
        snippet = facts['head']['origin'].text.splitlines()[line - 1]
        if tools.index.line_for_exact_snippet(hyp.file, line, snippet, added_only=True) is None:
            return None
        row['invocation_status'] = 'evaluated'
        row['invocation'] = dict(symbol=hyp.symbol, inputs={},
                                 **{side: facts[side]['outcome'] for side in ('base', 'head')})
        row['default_consumer_delivery'] = dict(observation_id=obs.id, path=obs.path, symbol=name,
                                               runtime_dispatch='bounded_direct_import')
        context = view.context(paths, bundle_id=hyp.bundle_id, origin_id=hyp.id, observations=sources)
        return f'{module}.{name}', merge_contexts(hyp.evidence_context, context), line, snippet
    return None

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


def _defer_local_coverage(row, proof, fact):
    """Only an independently evaluated direct claim can proceed across a coverage gap."""
    if (row.get('claim_scope') != 'direct_operation' or row.get('mechanical_conflict')
            or proof.conclusion != 'violation_supported' or proof.missing_evidence
            or not proof.base or not proof.head):
        return
    expected = row['expected']
    if fact['base'] == fact['head']:
        return
    if (fact['base']['kind'], fact['base']['value']) != (expected['kind'], expected['value']):
        return
    conditional = row.get('conditional_invocation', {})
    if conditional.get('status') == 'evaluated':
        row['candidate_scope'] = conditional['scope']
    for obligation in row['obligations']:
        if obligation.get('expected_scope') != 'dependency_coverage':
            continue
        obligation['validation_stage'] = 'verification'
        obligation['status'] = 'deferred'
        attempt = {'action':'evaluate_authenticated_direct_invocation',
            'status':'candidate_scope_resolved', 'reason':'bounded_BASE_HEAD_outcomes_match_proposed_transition'}
        if conditional.get('status') == 'evaluated':
            side = obligation['side']
            binding = conditional['bindings'][side]
            attempt.update(coverage_id='CC-' + _id([row['id'], side, binding['observation_id']]),
                           observation_id=binding['observation_id'], source_range=binding['range'],
                           remaining='receiver_dispatch_loading_reachability_and_authority_unestablished')
        obligation['resolution_attempts'].append(attempt)


def corrected_expected_outcome(row, proof, lead):
    """Keep a refuted allegation intact and propose a distinct, bounded comparison."""
    fact = row.get('conditional_invocation', {})
    if (proof.conclusion != 'violation_refuted' or proof.missing_evidence or not proof.base or not proof.head
            or row['claim_scope'] != 'direct_operation' or row['contract_basis'] != 'source_inference'
            or fact.get('status') != 'evaluated' or lead.expected.property not in {'return', 'return_value', 'result'}
            or fact['base'] == fact['head']):
        return None
    base, head = fact['base'], fact['head']
    expected = lead.expected.model_copy(update=base)
    if (expected.identity == lead.expected.identity or
            lead.suspected.identity != (head['kind'], lead.expected.property, head['value']) or
            proof.base.identity != expected.identity or proof.head.identity != lead.suspected.identity):
        return None
    return expected


def conclude(row,proof,assessment,*,spans=(),reason='',validated_support=False):
    """Resolve bounded propositions; a citation or model verdict alone is insufficient."""
    row['assessment']=assessment.model_dump(mode='json')
    row['model_judgment']=proof.model_dump(mode='json') if proof else None
    row['disposition']='deferred' if assessment.work_status=='deferred' else 'unresolved'
    transport_pending=any(o['required'] and o['role'].startswith('evidence:') and o['status']!='satisfied'
                          for o in row['obligations'])
    if proof:
        fact=row.get('invocation')
        conditional = row.get('conditional_invocation', {}).get('status') == 'evaluated'
        comparable=(fact is not None and row['expected']['property'] in
                    ({'return','return_value','result'} if conditional else {'return','return_value'})
                    and row['expected']['kind'] in {'return_value','raises'})
        if comparable and proof.base and proof.head:
            row['mechanical_conflict']=any(
                (getattr(proof,side).kind,getattr(proof,side).value)!=(fact[side]['kind'],fact[side]['value'])
                for side in ('base','head'))
            if validated_support:
                _defer_local_coverage(row, proof, fact)
        for ob in row['obligations']:
            # Validated transition checks both side-specific citations. Other
            # available observations remain uninspected unless their role was
            # independently fulfilled by the existing context-question path.
            if validated_support and ob['role'] in {'base_operation','head_operation'}:
                ob['status']='satisfied'
            if ob['role']=='expectation_authority' and row.get('requirement'):
                ob['status']='satisfied'  # exact authenticated text transported
        if (validated_support and not row['mechanical_conflict'] and not blocked(row)
                and (not conditional or row.get('candidate_scope') == 'conditional_source_only')):
            row['disposition']='supported'
            for ob in row['obligations']:
                if ob['role'] in {'trigger_and_expected_outcome','introduced_behavior'}:
                    ob['status']='satisfied'
                    if conditional:
                        ob['resolution_attempts'].append({'action':'compare_directional_selected_paths',
                            'status':'candidate_scope_resolved', 'reason':'conditional_source_only'})
        # This refutes only the supplied pure invocation, never all callers or
        # an inferred requirement. No source or target code is executed.
        if comparable and not conditional and not transport_pending and not row['mechanical_conflict'] and not proof.missing_evidence and (
                fact['head']['kind'],fact['head']['value']) == (row['expected']['kind'],row['expected']['value']):
            row['bounded_refutation']=True
            row['disposition']='refuted'
            reason='authenticated_supplied_invocation_preserves_expected_outcome'
            row['refutation_scope']={'symbol':fact['symbol'],'inputs':fact['inputs']}
            for ob in row['obligations']:
                if ob['role'] in {'base_operation','head_operation','trigger_and_expected_outcome','introduced_behavior'}:
                    ob['status']='satisfied'
        # A direct invocation can already fail its proposed return contract
        # on BASE. Close only introduction for that exact input. Never use
        # equivalence of exception classes or conditional receiver traces.
        if (comparable and not conditional and not transport_pending
                and row.get('claim_scope') == 'direct_operation'
                and proof.conclusion == 'violation_refuted' and proof.base and proof.head
                and not proof.missing_evidence and not row['mechanical_conflict']
                and proof.base.property == proof.head.property == row['expected']['property']
                and fact['base'] == fact['head'] and fact['head']['kind'] == 'return_value'
                and row['expected']['kind'] == 'return_value'
                and fact['head']['value'] != row['expected']['value']):
            row['bounded_refutation'] = True
            row['disposition'] = 'refuted'
            reason = 'authenticated_same_return_preexisting_for_trigger'
            row['refutation_scope'] = {'symbol': fact['symbol'], 'inputs': fact['inputs']}
            for obligation in row['obligations']:
                if obligation['role'] in {'base_operation', 'head_operation', 'introduced_behavior'}:
                    obligation['status'] = 'satisfied'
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
    if row['disposition']=='unresolved' and any(o['required'] and o['status']=='deferred'
            and o.get('validation_stage', 'candidate') == 'candidate' for o in row['obligations']):
        row['disposition']='deferred'
    if row['mechanical_conflict']:reason='model_judgment_conflicts_with_authenticated_invocation'
    row['assessment']=DispositionAssessment(work_status='deferred' if row['disposition']=='deferred' else assessment.work_status,
        protocol_status=assessment.protocol_status,evidence_status='valid' if row['disposition']=='refuted' else assessment.evidence_status,
        reported_conclusion=assessment.reported_conclusion,
        disposition='source_supported' if row['disposition']=='supported' else row['disposition'],
        semantic_check='bounded_refuted' if row['bounded_refutation'] else 'not_established',
        reason_category=assessment.reason_category,reason_code=reason or assessment.reason_code).model_dump(mode='json')
    row['reason']=reason or (proof.reason if proof else assessment.reason_code)
    row['pending_verification_obligations'] = [o['id'] for o in row['obligations']
        if o.get('validation_stage') == 'verification' and o['required'] and o['status'] != 'satisfied']
    row['investigation_termination'] = ('candidate_scope_resolved' if row['disposition'] == 'supported'
        else 'bounded_refutation' if row['disposition'] == 'refuted'
        else 'mechanical_conflict' if row['mechanical_conflict']
        else 'deferred' if row['disposition'] == 'deferred'
        else 'unsupported_invocation' if transport_pending and row.get('invocation_status') != 'evaluated'
        else assessment.reason_code or 'no_progress')
    if row['disposition'] != 'supported':
        blockers = _candidate_blockers(row)
        withheld = 'insufficient_validated_transition'
        if row['disposition'] == 'refuted':
            withheld = 'bounded_refutation'
        elif row['mechanical_conflict']:
            withheld = 'mechanical_conflict'
        elif not proof:
            withheld = assessment.reason_code or 'proof_not_available'
        elif blockers and validated_support:
            withheld = blockers[0].get('reason') or blockers[0]['status']
        row['candidate_withheld'] = {'stage': 'investigation', 'reason': withheld,
            'obligation_ids': [ob['id'] for ob in blockers if 'id' in ob]}
    else:
        row.pop('candidate_withheld', None)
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


def recover_changed_contract(tools, ledger, hypothesis, *, calls, review_budget):
    """Seed one pinned lookup from an added documentation line, never grant authority."""
    import re
    from core.change_units import unit_kind
    from core.review.source_tools import SourceRequest, directed_limit, explore

    record = getattr(tools, 'impact_records', {}).get((hypothesis.file, hypothesis.symbol), {})
    signature = record.get('signature_delta') or {}
    parameters = set(signature.get('changed_defaults', ())) | set(signature.get('added', ()))
    parameters.update(record.get('sides', {}).get('head', {}).get('parameters', ()))
    symbols = {name.casefold() for name in hypothesis.symbol.split('.') if not name.startswith('_')}
    parameters = {name.casefold() for name in parameters if len(name) >= 4 and name != 'self'}
    best = (0, '')
    import time
    deadline = tools.impact.budget.deadline()
    for path in sorted(tools.index.file_set())[:128]:
        if time.monotonic() >= deadline:
            ledger['contract_recovery'] = {'status': 'deferred', 'reason': 'retrieval_deadline'}
            return None
        if unit_kind(path) != 'docs':
            continue
        for hunk in tools.index.hunks_for(path)[:12]:
            for line in hunk.added[:6000].splitlines():
                phrase = line.strip().lstrip('+').strip()[:128]
                words = set(re.findall(r'\w+', phrase.casefold()))
                if not words & symbols and not words & parameters:
                    continue
                score = 3 * len(words & symbols) + 2 * len(words & parameters)
                score += bool(words & {'changed', 'deprecated', 'compatibility', 'now', 'instead'})
                if score > best[0] and len(phrase) >= 8 and '\0' not in phrase:
                    best = (score, phrase)
    if not best[0]:
        return None
    budget = tools.impact.budget
    request = SourceRequest(tool='find_contracts', path='', side='head', query=best[1],
                            line=1, direction='callers')
    with tools.impact._lock:
        if (budget.queries >= budget.max_queries - 1
                or len(tools.impact.directed_requests) >= directed_limit(budget) - 1):
            ledger['contract_recovery'] = {'status': 'deferred', 'reason': 'reserve_directed_lookup'}
            return None
        entry = explore(tools, request, calls=calls, review_budget=review_budget,
                        origin=hypothesis.id, question='Does the documented change apply to this trigger?',
                        capacity=True, stage='semantic_proof', model_directed=False)
    result = entry['result']
    ledger['contract_recovery'] = dict(tool_id=entry['id'], status=result['status'],
                                       applicability='unestablished')
    if result['status'] == 'captured':
        return entry
    return None
