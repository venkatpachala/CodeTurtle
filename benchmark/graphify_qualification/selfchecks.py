"""Focused experiment checks; no extraction/model/target execution."""
import copy
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace


def check(graph, control):
    from retrieval import RawIndex, PinnedSide, admit, digest, IDENTITY_FIELDS, validate_artifact
    from core.input.impact import SnapshotImpactIndex
    results = []
    idx = RawIndex(graph, control)
    incoming, outgoing = control['queries']
    a, b = idx.query(incoming), idx.query(outgoing)
    assert a['edges'] and a['edges'] == b['edges']
    assert all(e['source_name'] == 'caller' and e['target_name'] == 'leaf' for e in a['edges'])
    results.append('direction_preserved_from_raw_endpoints')
    assert len(a['edges']) == len([e for e in graph['edges'] if e['relation'] == 'calls'])
    results.append('multiplicity_not_invented_or_repaired')
    missing = dict(incoming, qualified_name='absent')
    assert idx.query(missing)['status'] == 'unavailable'
    results.append('absent_symbol_explicit_unavailable')
    bad = copy.deepcopy(graph)
    for e in bad['edges']:
        if e.get('relation') == 'calls':
            e['source_location'] = 'L999999'
    invalid = RawIndex(bad, control).query(incoming)
    assert invalid['rejected'] and not invalid['edges'] and invalid['status'] == 'partial'
    results.append('invalid_edge_anchor_rejected')
    expected = {k: control[k] for k in IDENTITY_FIELDS}
    expected['files'] = control['files']
    manifest = dict(expected, coverage='full', output_sha256=digest(graph))
    assert validate_artifact(graph, manifest, expected, digest(graph))[0]
    # Explicit unavailable-loader boundary: never invoke traversal without an artifact.
    def load(value):
        if value is None:
            return None, 'unavailable'
        okay, status = validate_artifact(value, manifest, expected, digest(graph))
        return (RawIndex(value, control), status) if okay else (None, status)
    provider, status = load(None)
    assert provider is None and status == 'unavailable'
    results.append('missing_artifact_loader_returns_unavailable')
    changed = copy.deepcopy(graph)
    changed['nodes'].append({'id': 'forged'})
    assert load(changed)[0] is None
    results.append('tampered_artifact_not_traversed')
    side = SimpleNamespace(id=control['snapshot_id'], head_sha=control['revision'])
    lexical = SnapshotImpactIndex(PinnedSide(control), side, control['changed_paths'])
    def retrieve_with_unavailable_graph():
        seeds = [] if provider is None else provider.query(incoming)['spans']
        hits = lexical.search(incoming['symbol'])['matches']
        seeds += [{'path': h['path'], 'first': h['context'][0]['line'], 'last': h['context'][-1]['line'], 'origin': 'lexical'} for h in hits]
        return admit(seeds, idx.text)
    spans, budget = retrieve_with_unavailable_graph()
    assert spans and all(s['origin'] == 'lexical' for s in spans) and budget['characters'] <= 16000
    results.append('unavailable_graph_falls_back_to_actual_lexical_path')
    # Exercise shared admission on a single stream, including saturation; no per-arm extra cap.
    synthetic = {'x.py': '\n'.join('x' * 1000 for _ in range(30))}
    candidates = [{'path': 'x.py', 'first': n, 'last': n, 'origin': 'graphify' if n % 2 else 'lexical'} for n in range(1, 31)]
    spans, budget = admit(candidates, synthetic)
    assert budget['truncated'] and len(spans) == 16 and budget['characters'] == 16000
    results.append('graph_and_lexical_share_character_limit')
    synthetic = {'x.py': '\n'.join('x' for _ in range(30))}
    spans, budget = admit(candidates, synthetic)
    assert budget['truncated'] and len(spans) == 20
    results.append('shared_span_limit')
    return {'passed': len(results), 'failed': 0, 'checks': results}
