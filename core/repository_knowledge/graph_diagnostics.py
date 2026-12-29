"""Bounded, per-worker graph telemetry. Never serialize exception text."""
from contextlib import contextmanager
from contextvars import ContextVar
import time

_current = ContextVar('graph_preparation', default=None)
_CODES = {
    'artifact_missing':'CACHE_MISS', 'artifact_build_busy':'BUILD_BUSY',
    'artifact_hash':'CACHE_CORRUPT', 'artifact_decode':'CACHE_CORRUPT',
    'artifact_size_limit':'ARTIFACT_TOO_LARGE', 'artifact_size_or_type':'ARTIFACT_INVALID',
    'invalid_cache_root':'CACHE_UNTRUSTED', 'invalid_lock':'CACHE_UNTRUSTED',
    'restricted_extractor_unavailable':'PROVIDER_UNAVAILABLE',
    'provider_unavailable':'PROVIDER_UNAVAILABLE',
    'unqualified_provider_version':'PROVIDER_IDENTITY_MISMATCH',
    'unqualified_provider_identity':'PROVIDER_IDENTITY_MISMATCH',
    'provider_source_drift':'PROVIDER_IDENTITY_MISMATCH',
    'provider_environment_drift':'ENVIRONMENT_DRIFT',
    'restricted_extractor_launch_failed':'WORKER_LAUNCH_FAILED',
    'restricted_extraction_failed':'WORKER_EXIT_FAILED',
    'restricted_extraction_signalled':'WORKER_SIGNALLED',
    'extraction_absolute_deadline':'EXTRACTION_TIMEOUT',
    'extraction_validation_deadline':'VALIDATION_TIMEOUT',
    'extraction_output_limit':'OUTPUT_LIMIT', 'extraction_output_invalid':'ARTIFACT_INVALID',
    'extraction_profile_invalid':'ENVIRONMENT_DRIFT',
    **dict.fromkeys(('source_hash','source_identity','source_drift','snapshot_source_drift',
                     'index_source_drift'), 'SOURCE_DRIFT'),
    **dict.fromkeys(('artifact_identity','artifact_schema','artifact_field_limit','graph_size_limit',
                     'foreign_source','invalid_graph_path'), 'ARTIFACT_INVALID'),
    **dict.fromkeys(('no_eligible_python_source','side_inventory_unavailable','source_inventory_unavailable'), 'SOURCE_UNAVAILABLE'),
}
SAFE_CODES = {'GRAPH_' + code for code in _CODES.values()} | {
    'GRAPH_UNKNOWN_FAILURE','GRAPH_INDEX_FAILED','GRAPH_PROJECTION_FAILED',
    'GRAPH_PUBLICATION_FAILED','GRAPH_VALIDATION_TIMEOUT','GRAPH_PROJECTION_TIMEOUT',
    'GRAPH_CACHE_FAILED','GRAPH_INDEX_TIMEOUT','GRAPH_PREPARATION_TIMEOUT',
}


def failure_code(exc, stage=None):
    from .graph_artifacts import GraphUnavailable
    reason = exc.args[0] if isinstance(exc, GraphUnavailable) and exc.args else None
    if isinstance(reason, str) and reason in _CODES:
        return 'GRAPH_' + _CODES[reason]
    if reason == 'retrieval_deadline':
        return {'projection':'GRAPH_PROJECTION_TIMEOUT','index':'GRAPH_INDEX_TIMEOUT',
                'validation':'GRAPH_VALIDATION_TIMEOUT','quarantine':'GRAPH_VALIDATION_TIMEOUT',
                'source_authentication':'GRAPH_VALIDATION_TIMEOUT'}.get(stage,'GRAPH_PREPARATION_TIMEOUT')
    return {'index':'GRAPH_INDEX_FAILED','projection':'GRAPH_PROJECTION_FAILED',
            'publication':'GRAPH_PUBLICATION_FAILED','cache':'GRAPH_CACHE_FAILED'}.get(stage,'GRAPH_UNKNOWN_FAILURE')


def note(**fields):
    record = _current.get()
    if record is not None:
        if 'substage' in fields and fields['substage'] != record.get('substage'):
            now = time.monotonic()
            if record['timeline']:
                record['timeline'][-1]['end'] = now
            record['timeline'].append(dict(stage=fields['substage'], start=now))
        record.update(fields)


@contextmanager
def diagnostic(snapshot, side, deadline):
    start = time.monotonic()
    row = dict(side=side, revision_sha=snapshot.revision(side), snapshot_id=snapshot.id,
               start=start, deadline=deadline, timeline=[], worker_launched=False,
               allowance_seconds=max(0, deadline-start) if deadline is not None else None)
    token = _current.set(row)
    try:
        note(substage='prepare')
        yield row
    finally:
        end = time.monotonic()
        row['timeline'][-1]['end'] = end
        row.update(end=end, elapsed_seconds=end-start, expired=deadline is not None and end>=deadline)
        _current.reset(token)
