"""One bounded reassessment of a terminal proof using claim-relevant source."""
from __future__ import annotations

from dataclasses import dataclass

from core.review.source_tools import SourceRequest, explore


@dataclass(frozen=True)
class RecoveryAction:
    obligation_id: str
    question: str
    entries: tuple[dict, ...] = ()
    role_id: str | None = None


def _observations(package):
    yield from package.get('context_observations', ())
    yield from package.get('document_leads', ())
    for record in package.get('contract_context', ()):
        yield from record.get('observations', ())
    for entry in package.get('source_results', ()):
        if raw := entry.get('result', {}).get('observation'):
            yield raw


def _covered(raw, package):
    return any(obs.get('revision_sha') == raw['revision_sha']
               and obs.get('path') == raw['path'] and obs.get('file_sha256') == raw['file_sha256']
               and obs['start_line'] <= raw['start_line'] <= raw['end_line'] <= obs['end_line']
               for obs in _observations(package))


def recover(tools, ledger, package, *, calls, review_budget):
    """Prefer the exact stated consumer, then source already captured for the claim."""
    obligations = {o['role']: o for o in ledger['obligations']
                   if o['required'] and o['status'] != 'satisfied'}
    record = ledger['iteration']['recovery']
    target = ledger.get('consumer_target')
    if target and (obligation := obligations.get('consumer_source')):
        question = 'How does the supplied invocation consume the changed value?'
        scopes = ledger.get('consumer_missing') or [{'side': 'head', 'symbol': target}]
        entries = []
        record['lookups'] = []
        for scope in scopes[:6]:
            request = SourceRequest(tool='resolve_symbol', path=obligation['path'], side=scope['side'],
                                    query=scope['symbol'], line=1, direction='callees')
            entry = explore(tools, request, calls=calls, review_budget=review_budget,
                            origin=ledger['hypothesis_id'], question=question, capacity=True,
                            stage='semantic_proof_recovery', model_directed=False)
            result = entry['result']
            record['lookups'].append({'id': entry['id'], 'request': entry['request'],
                                      'outcome': result.get('error') or result['status']})
            if result['status'] != 'captured':
                return None
            raw = result['observation']
            if scope.get('first') and not raw['start_line'] <= scope['first'] <= scope['last'] <= raw['end_line']:
                return None
            if not _covered(raw, package):
                entries.append(entry)
        if entries:
            return RecoveryAction(obligation['id'], question, entries=tuple(entries))
        return None
    for role, obligation in obligations.items():
        if not role.startswith('relationship:'):
            continue
        role_id = role.split(':', 1)[1]
        row = getattr(tools, 'context_questions', {}).get(role_id, {})
        if any(not _covered(raw, package) for raw in row.get('observations', ())):
            return RecoveryAction(obligation['id'], 'How does this source affect the required relationship?',
                                  role_id=role_id)
    introduced = obligations.get('introduced_behavior')
    if introduced:
        attempt_ids = {x['tool_id'] for x in ledger.get('context_recovery', {}).get('attempts', ())
                       if x['status'] == 'captured'}
        for entry in reversed(calls):
            raw = entry.get('result', {}).get('observation')
            if entry['id'] in attempt_ids and raw and not _covered(raw, package):
                return RecoveryAction(introduced['id'], 'What does this downstream operation establish?',
                                      entries=(entry,))
    return None


def role_source_ready(tools, package, role_id):
    """Verify the same exact role bytes the delivery ledger will reconcile."""
    known = getattr(tools, 'context_questions', {}).get(role_id, {})
    packet = next((r for r in package.get('contract_context', ())
                   if r.get('question', {}).get('id') == role_id), None)
    if packet is None or packet['question'] != known.get('question'):
        return False
    refs = set(known.get('observation_refs', ()))
    if not refs or refs != set(packet.get('observation_refs', ())):
        return False
    # Document leads are tracked separately and do not satisfy role transport.
    visible = {raw['id']: raw for raw in _observations({**package, 'document_leads': []})}
    return all(ref in visible and ref in tools.source_observations
               and visible[ref] == tools.source_observations[ref].model_dump(mode='json')
               for ref in refs)
