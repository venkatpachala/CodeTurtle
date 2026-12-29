"""Compact the model-visible projection only. Never alter a proof ledger or citation."""
from __future__ import annotations

import hashlib
import json


def _span_reference(span, observation):
    """Reference only a selectable span inside the mandatory operation in this packet."""
    first, last = span['start_line'], span['end_line']
    if (span['path'] != observation.path or span['side'] != observation.revision_side
            or not observation.start_line <= first <= last <= observation.end_line
            or last - first >= 6):
        return span
    provenance = (observation.snapshot_id, observation.revision_sha, observation.revision_side,
                  observation.path, observation.file_sha256, first, last)
    identity = 'S-' + hashlib.sha256(json.dumps(provenance).encode()).hexdigest()[:16]
    quoted = '\n'.join(observation.text.splitlines()[first-observation.start_line:last-observation.start_line+1])
    if identity != span['span_id'] or quoted != span.get('text'):
        return span
    return {'span_id': identity, 'side': span['side'], 'observation_id': observation.id,
            'start_line': first, 'end_line': last}


def compact_proof(package, tools):
    """Project repeated citation text and trace-only metadata onto admitted sources.

    The six-line span catalog and the original full investigation packet stay
    with the caller. The packer retains both operation bodies atomically.
    """
    view = getattr(tools, 'evidence_view', None)
    investigation = package.get('investigation', {})
    admission = investigation.get('evidence_admission', {})
    if not admission.get('admitted') or view is None:
        return package

    observations = {}
    operations = []
    for operation in admission['operations']:
        obs = view.observations.get(operation['observation_id'])
        if (obs is None or obs.path != package['path'] or obs.snapshot_id != admission['snapshot_id']
                or obs.revision_side != operation['side'] or obs.revision_sha != operation['revision_sha']
                or obs.start_line != operation['start_line'] or obs.end_line != operation['end_line']
                or not view.authenticate(obs, (obs.path,))
                or obs.model_dump(mode='json') not in package['context_observations']):
            raise ValueError('proof operation does not match authenticated source')
        observations[obs.revision_side] = obs
        compact = {key: value for key, value in operation.items()
                   if key not in {'start_line', 'end_line', 'revision_sha'}}
        # Dependencies can be independently reconstructed from original bytes.
        # Keep them when they differ from the observation's recorded metadata.
        if compact.get('dependencies') == list(obs.unresolved_dependencies):
            del compact['dependencies']
        operations.append(compact)
    if len(operations) != 2 or set(observations) != {'base', 'head'}:
        raise ValueError('proof requires both directional operation observations')

    obligations = []
    for original in investigation['obligations']:
        row = {key: value for key, value in original.items() if key != 'id' and value not in ('', [])}
        if row['role'] == 'evidence:' + row.get('reason', ''):
            row.pop('reason', None)
        obligations.append(row)
    # The request and authenticated observations already carry these exact
    # identities. Keep validation metadata in the original ledger, not copies.
    repeated = {'snapshot_id'} | {key for key in ('path', 'symbol')
                                  if package.get(key) == admission.get(key)}
    projected_admission = {key: value for key, value in admission.items() if key not in repeated}
    admitted_ids = {o.id for o in observations.values()}
    # The evidence context already carries these source IDs. The original
    # ledger retains the contextual rows independently of prompt packing.
    context = package.get('evidence_context')
    source_ids = admitted_ids | {ref['id'] for ref in (context or {}).get('source_observation_refs', ())}
    projected = {**investigation, 'obligations': obligations,
                 'evidence_admission': {**projected_admission, 'operations': operations}}
    if 'evidence' in investigation:
        projected['evidence'] = [
            item for item in investigation['evidence']
            if not (item.get('proposition') == 'operation_source' and item.get('direction') == 'contextual'
                    and item.get('semantic_entailment') == 'not_established'
                    and set(item) <= {'proposition', 'direction', 'side', 'observation_refs',
                                      'authenticity', 'semantic_entailment'}
                    and set(item.get('observation_refs', ())) <= source_ids)
        ]
    evidence_projection = {}
    if context is not None and 'source_observation_refs' in context:
        by_id = {obs.id: obs for obs in observations.values()}
        refs = []
        for original in context['source_observation_refs']:
            obs = by_id.get(original['id'])
            if obs is not None:
                repeated_source = {'side': obs.revision_side, 'path': obs.path, 'scope': obs.scope}
                original = {key: value for key, value in original.items()
                            if key not in repeated_source or value != repeated_source[key]}
            refs.append(original)
        evidence_projection['evidence_context'] = {**context, 'source_observation_refs': refs}
    return {
        **package,
        **evidence_projection,
        'investigation': projected,
        'source_spans': [_span_reference(span, observations[span['side']])
                         for span in package['source_spans']],
    }


def followup_context(package):
    """Remove audit-only copies. Keep original authority, directional evidence and all obligations."""
    context = dict(package.get('evidence_context', {}))
    investigation = package['investigation']
    obligations = investigation['obligations']
    # Remove only coverage gaps duplicated in the mandatory obligation list.
    def repeated(gap):
        return any(o['role'] == 'evidence:' + gap['cause'] and o['required'] == gap['required']
                   and (gap['reference'] in o.get('observation_refs', ())
                        or gap['reference'] == o.get('side', '') + ':' + package['path'])
                   for o in obligations)

    if context.get('gaps'):
        context['gaps'] = [g for g in context['gaps'] if not repeated(g)]
    if context.get('source_observation_refs'):
        # These are pointers, never source. Original selection roles remain
        # in the backend, along with snapshot and hypothesis origin.
        represented = {ref for row in obligations for ref in row.get('observation_refs', ())}
        context['audit_ids'] = list(dict.fromkeys(
            o['id'] for o in context.pop('source_observation_refs') if o['id'] not in represented))
    if context.get('snapshot_id') and context.get('origins'):
        context['origins'] = [{k: v for k, v in row.items()
                               if k != 'snapshot_id' or v != context['snapshot_id']}
                              for row in context['origins']]
    result = {**package, 'evidence_context': context}
    if package.get('producer_windows'):
        # One admitted operation per side. The side and exact lines identify
        # the location, the original catalog still owns each selectable ID.
        result['source_spans'] = [
            {k: v for k, v in span.items() if k != 'observation_id'}
            for span in package['source_spans']]
    return result
