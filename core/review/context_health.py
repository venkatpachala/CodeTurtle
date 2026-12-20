"""Project executed context work into existing health and unresolved contracts.

Satisfied means a bounded request was fulfilled, never semantic correctness or
complete dependency coverage. Provider availability is diagnostic only.
"""
from __future__ import annotations

import hashlib
import json

from core.review.contract import StageOutcome


def obligation(snapshot, operation, *, status, reason='', side='head', **scope):
    row = dict(snapshot_id=snapshot.id if snapshot else '', side=side,
               revision_sha=snapshot.revision(side) if snapshot and side in {'base', 'head'} else '',
               operation=operation, status=status, reason=reason, **scope)
    if snapshot and side == 'comparison':
        row.update(base_sha=snapshot.revision('base'), head_sha=snapshot.revision('head'))
    identity = {k: v for k, v in row.items() if k not in {'status', 'reason'}}
    row['id'] = 'CTX-' + hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()[:24]
    return row


def request_outcome(snapshot, operation, result, *, side='head', **scope):
    """Empty relationship lookup cannot supply a requested contract witness."""
    if result.get('lexical_status') == 'budget_exhausted' or result.get('status') == 'deferred':
        status = 'deferred'
    elif result.get('truncated'):
        status = 'clipped'
    elif result.get('error') or result.get('status') in {'error', 'denied', 'unavailable'}:
        status = 'unavailable'
    elif 'matches' in result and not result['matches']:
        status = 'ambiguous' if result.get('graph_status') == 'ambiguous' else 'unresolved'
    elif result.get('status') in {'empty', 'absent'}:
        status = 'unavailable'
    else:
        status = 'satisfied'
    # Side identity from the request is authoritative, not a response override.
    if snapshot and side not in {'base', 'head'}:
        status = 'unavailable'
    elif (snapshot and (result.get('snapshot_id', snapshot.id) != snapshot.id or
            result.get('revision_sha', snapshot.revision(side)) != snapshot.revision(side))):
        status = 'unavailable'
    row = obligation(snapshot, operation, side=side, status=status,
        reason=result.get('error') or ('bounded_request_fulfilled' if status == 'satisfied' else 'required_context_' + status), **scope)
    row.update({k: result[k] for k in ('graph_status','graph_reason','artifact_id','lexical_status') if k in result})
    return row


STATUSES = {'satisfied', 'unavailable', 'ambiguous', 'clipped', 'deferred', 'unresolved'}


def valid_recorded_obligations(rows, snapshot, bundle_id):
    if not isinstance(rows, list):
        return False
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get('status'), str) or row['status'] not in STATUSES or row.get('bundle_id') != bundle_id:
            return False
        side = row.get('side')
        if (not isinstance(side, str) or row.get('snapshot_id') != snapshot.id or side not in {'base', 'head', 'comparison'} or
                row.get('revision_sha') != (snapshot.revision(side) if side != 'comparison' else '') or
                not isinstance(row.get('operation'), str) or not isinstance(row.get('reason'), str)):
            return False
        identity = {k: v for k, v in row.items() if k not in {'id', 'status', 'reason', 'graph_status', 'graph_reason', 'artifact_id', 'lexical_status'}}
        try:
            expected_id = 'CTX-' + hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()[:24]
        except (TypeError, ValueError):
            return False
        if row.get('id') != expected_id:
            return False
        if side == 'comparison' and (row.get('base_sha') != snapshot.revision('base') or row.get('head_sha') != snapshot.revision('head')):
            return False
    return True


def context_obligations(snapshot, inspection, runs, *, queries=(), semantic_gaps=(), requirement_runs=()):
    """Reuse inspection, backend query outcomes and producer-declared gaps."""
    rows = list(queries)
    for assessment in inspection.assessments:
        rows.append(obligation(snapshot, 'unit_analysis', unit_id=assessment.unit_id, path=assessment.path,
            side='comparison', status='satisfied' if assessment.status == 'inspected' else
            'clipped' if assessment.excerpt_truncated else 'deferred' if assessment.status == 'omitted' else 'unresolved',
            reason=assessment.reason or 'bounded_unit_assessment'))
    for run in runs:
        recorded = run.get('context_obligations', [])
        if snapshot and not valid_recorded_obligations(recorded, snapshot, run.get('bundle_id')):
            rows.append(obligation(snapshot, 'recorded_context', status='unavailable', reason='invalid_context_record', bundle_id=run.get('bundle_id')))
        else:
            rows.extend(recorded)
        for question in run.get('context_questions', ()):
            q=question.get('question',{})
            state=question.get('role_status','unresolved')
            status='satisfied' if state=='fulfilled' and question.get('delivered_to') else state if state in STATUSES and state!='satisfied' else 'unresolved'
            rows.append(obligation(snapshot,'context_question',side=q.get('side','head'),status=status,
                reason=question.get('reason','required_question_unresolved'),bundle_id=run.get('bundle_id'),
                question_id=q.get('id',''),unit_id=q.get('unit_id',''),path=q.get('path',''),
                symbol=q.get('symbol',''),role=q.get('role',''),question=q))
        for proof in run.get('proof_runs', ()):
            investigation=proof.get('investigation',{})
            for item in investigation.get('obligations', ()):
                if not item.get('required'):continue
                status=item.get('status','unresolved')
                if not snapshot or investigation.get('snapshot_id')!=snapshot.id:status='unavailable'
                if status not in STATUSES:status='unresolved'
                rows.append(obligation(snapshot,'hypothesis_investigation',side=item.get('side','comparison'),
                    status=status,reason=item.get('reason') or investigation.get('reason','investigation_unresolved'),
                    bundle_id=run.get('bundle_id'),hypothesis_id=investigation.get('hypothesis_id'),
                    root_cause_id=investigation.get('root_cause_id'),role=item.get('role'),investigation_id=investigation.get('id')))
        for assessment in run.get('contract_assessments', ()):

            for gap in assessment.get('missing_evidence', ()):
                rows.append(obligation(snapshot, 'contract_evidence', status='unresolved', reason=gap,
                    bundle_id=run.get('bundle_id'), unit_id=assessment.get('unit_id'), gap=gap, side='comparison'))
        # Includes legacy and replayed calls; no reclassification of window observations.
        for call in run.get('tool_calls', ()):
            request, result = call.get('request', {}), call.get('result', {})
            if result.get('truncated') or result.get('error'):
                rows.append(request_outcome(snapshot, request.get('tool', 'tool_context'), result,
                    side=request.get('side', 'head'), bundle_id=run.get('bundle_id'),
                    path=request.get('path', ''), symbol=request.get('symbol', '')))
    for gap in semantic_gaps:
        rows.append(obligation(snapshot, 'structural_comparison', status='unresolved', reason=gap, gap=gap, side='comparison'))
    for run in requirement_runs:
        if run.status not in {'supported', 'confirmed'}:
            rows.append(obligation(snapshot, 'requirement_analysis',
                status='deferred' if not run.attempted else 'unresolved', reason=run.reason or run.status,
                requirement_id=run.requirement.id, side='comparison'))
        for gap in run.gaps:
            rows.append(obligation(snapshot, 'requirement_context', status='unresolved', reason=gap,
                requirement_id=run.requirement.id, gap=gap, side='comparison'))
    # Identical cached queries and restored records are one obligation. A later
    # successful lookup must not erase a prior clipping or packaging omission.
    unique = {}
    for row in rows:
        key = (row['id'], row['status'], row['reason'])
        unique[key] = row
    return list(unique.values())


def apply_context_health(health, unresolved, rows):
    gaps = [row for row in rows if row['status'] != 'satisfied']
    if rows:
        health.stages.append(StageOutcome(stage='required_context',
            status='degraded' if gaps else 'succeeded',
            code='required_context_unresolved' if gaps else 'bounded_obligations_satisfied',
            detail='Accounts only for executed requests and declared analysis obligations; dependency coverage and semantic correctness remain unproven.'))
    unresolved.extend(dict(row, stage='required_context') for row in gaps)
    if gaps and health.status == 'completed':
        health.status = 'partial'


def replay_context_work(tools, record):
    """Recheck cached retrieval through current bounded tools, never trust status.

    Checkpoint checksums bind bytes, not the truth of recorded work. Non-replayable
    omissions cause normal bundle recapture. No model/provider calls occur here.
    """
    if any(p.get('investigation') for p in record.get('proof_runs',())):
        raise ValueError('hypothesis investigation requires authenticated recapture')
    if record.get('context_questions') is not None:
        from core.review.context_selection import validate_question_records
        if not validate_question_records(tools,record):
            raise ValueError('invalid full context question identity')
        raise ValueError('03A role evidence requires explicit recapture under current shared admission')
    requests = []
    for row in record['context_obligations']:
        if row['status'] != 'satisfied':
            raise ValueError('checkpoint incomplete context requires recapture')
        operation = row['operation']
        if operation in {'read_source', 'callee_contract'}:
            request = {'tool': operation, 'symbol': row.get('symbol', '')}
            if operation == 'read_source':
                request.update(path=row.get('path', ''), side=row['side'], anchor=row.get('anchor'))
        elif operation in {'node', 'callers', 'callees', 'tests'}:
            request = {'tool': 'graph_' + operation, 'symbol': row.get('symbol', ''), 'side':row['side'],'path':row.get('path','')}
        else:
            raise ValueError('checkpoint context work requires recapture')
        requests.append(request)
    requests.extend(call['request'] for call in record.get('tool_calls', ())
                    if call.get('request', {}).get('tool') in {'read_source', 'callee_contract', 'graph_node', 'graph_callers', 'graph_callees', 'graph_tests'})
    # Direct semantic packaging lookups do not appear in tool_calls. Reconstruct
    # their seeds as well so a missing ledger row cannot erase those requests.
    semantic_discovery = record.get('stage_status', {}).get('discovery') == 'SEMANTIC_CONTRACT'
    if semantic_discovery:
        admitted = {row['unit_id'] for row in record.get('admission', ()) if row.get('selected')}
        def unit_value(unit, key, default):
            return unit.get(key, default) if isinstance(unit, dict) else getattr(unit, key, default)
        symbols = [str(symbol) for unit in tools.bundle.units
                   if unit_value(unit, 'id', '') in admitted
                   for symbol in unit_value(unit, 'symbols', ())]
        ignored = {'pub', 'self', 'mod', 'use', 'format', 'Some', 'Err', 'Ok'}
        symbols = [symbol for symbol in dict.fromkeys(symbols) if symbol not in ignored]
        # More than two seeds depends on discovery batching/repair history. Do
        # normal recapture rather than inventing extra resumed retrieval work.
        if len(symbols) > 2:
            raise ValueError('checkpoint context selection requires recapture')
        symbols.extend(h.get('symbol', '') for h in record.get('hypotheses', ()) if h.get('symbol') not in ignored)
        requests.extend({'tool': 'graph_callers', 'symbol': symbol} for symbol in dict.fromkeys(symbols) if symbol)
    seen = set()
    for request in requests:
        key = json.dumps(request, sort_keys=True)
        if key in seen:
            continue
        seen.add(key)
        if request['tool'] == 'read_source':
            tools.read_source(request.get('path', ''), symbol=request.get('symbol', ''),
                              side=request.get('side', 'head'), anchor=request.get('anchor'))
        else:
            result = tools.dispatch(request)
            if semantic_discovery and request['tool'] == 'graph_callers' and len(result.get('matches', ())) > 3:
                tools.record_context('caller_packaging', {'truncated': True}, symbol=request.get('symbol', ''))
    record['context_obligations'] = list(tools.context_obligations.values())
