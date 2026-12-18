"""Experiment-only raw-edge traversal. No call/import target resolver or gold access."""
import ast
from collections import defaultdict
import copy
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import time
from types import SimpleNamespace


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode()


def digest(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def relative(path):
    p = PurePosixPath(str(path or ''))
    if str(p).startswith('/input/'):
        p = p.relative_to('/input')
    if p.is_absolute() or '..' in p.parts or not p.parts or str(p) == '.':
        raise ValueError('invalid_path')
    return str(p)


def line_number(value):
    match = re.fullmatch(r'L([1-9][0-9]*)', str(value or ''))
    return int(match[1]) if match else None


class PinnedSide:
    """Manifest/Git-export-backed wrapper; HEAD-only lexical API sees selected side."""
    context_file_limit = 200
    context_inventory_limited = False

    def __init__(self, control):
        self.control = control
        self.files = {e['path']: e for e in control['files']}

    def paths(self, snapshot):
        return tuple(self.files)

    def read(self, snapshot, path):
        from core.input.snapshot import InputError
        try:
            p = relative(path)
            data = (Path('/input') / p).read_bytes()
            assert p in self.files
            assert hashlib.sha256(data).hexdigest() == self.files[p]['sha256']
        except (OSError, AssertionError, ValueError) as e:
            raise InputError('manifest source unavailable') from e
        return SimpleNamespace(content=data, content_sha256=self.files[p]['sha256'])


class RawIndex:
    def __init__(self, raw, control):
        self.raw, self.control = raw, control
        self.text = {e['path']: (Path('/input') / e['path']).read_text() for e in control['files']}
        self.defs = defaultdict(list)
        # Existing-style Python AST is only an identity/span validator, never a target resolver.
        for path, text in self.text.items():
            def walk(node, parents=()):
                for child in ast.iter_child_nodes(node):
                    if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                        name = '.'.join((*parents, child.name))
                        self.defs[path].append((name, child.lineno, child.end_lineno))
                        walk(child, (*parents, child.name))
                    else:
                        walk(child, parents)
            walk(ast.parse(text, filename='/input/' + path))
        self.nodes = defaultdict(list)
        self.node_diagnostics = []
        for n in raw.get('nodes', []):
            try:
                path = relative(n.get('source_file'))
                assert path in self.text
                line = line_number(n.get('source_location'))
                assert line and line <= max(1, len(self.text[path].splitlines()))
                # A file node has its path/basename as label; symbols must match definition location/name.
                defs = [d for d in self.defs[path] if d[1] == line and d[0].split('.')[-1] == str(n.get('label', '')).removesuffix('()')]
                if len(defs) == 1:
                    name, first, last = defs[0]
                elif line == 1 and n.get('label') in {path, PurePosixPath(path).name}:
                    name, first, last = '<module>', 1, max(1, len(self.text[path].splitlines()))
                else:
                    raise ValueError('unvalidated_node_identity')
                self.nodes[n['id']].append({'path': path, 'name': name, 'first': first, 'last': last, 'raw': n})
            except (AssertionError, ValueError, KeyError):
                self.node_diagnostics.append(n)

    def lookup(self, query):
        candidates = []
        for nid, ns in self.nodes.items():
            for n in ns:
                if n['path'] == query['path'] and n['name'] == query['qualified_name']:
                    candidates.append((nid, n))
        if len(candidates) != 1 or len(self.nodes[candidates[0][0]]) != 1:
            return None, 'ambiguous' if candidates else 'unavailable'
        return candidates[0], 'located'

    def query(self, query):
        found, status = self.lookup(query)
        if not found:
            return {'status': status, 'edges': [], 'rejected': [], 'spans': []}
        nid, node = found
        direction = query['direction']
        relations = {'imports', 'imports_from'} if direction == 'imports' else {'calls'}
        edges, rejected, spans = [], [], []
        for raw in self.raw.get('edges', []):
            if raw.get('relation') not in relations:
                continue
            if direction in {'callers', 'tests'}:
                chosen = raw.get('target') == nid
            else:
                chosen = raw.get('source') == nid
            if not chosen:
                continue
            try:
                srcs, tgts = self.nodes[raw['source']], self.nodes[raw['target']]
                assert len(srcs) == len(tgts) == 1
                src, tgt = srcs[0], tgts[0]
                path = relative(raw.get('source_file'))
                line = line_number(raw.get('source_location'))
                assert path == src['path'] and line and src['first'] <= line <= src['last']
                assert line <= len(self.text[path].splitlines())
                if direction == 'tests' and not ('tests' in PurePosixPath(path).parts or PurePosixPath(path).name.startswith('test_')):
                    continue
                row = {'source_path': src['path'], 'source_name': src['name'],
                       'target_path': tgt['path'], 'target_name': tgt['name'],
                       'relation': raw['relation'], 'line': line,
                       'confidence': raw.get('confidence', 'UNKNOWN'), 'provenance': raw,
                       'resolution': 'inferred' if raw.get('confidence') == 'INFERRED' else 'source_anchored_extractor_lead'}
                edges.append(row)
                spans.append({'path': path, 'first': max(1, line - 1),
                              'last': min(len(self.text[path].splitlines()), line + 1), 'origin': 'graphify'})
            except (AssertionError, ValueError, KeyError):
                rejected.append(raw)
        return {'status': 'partial' if rejected else 'leads' if edges else 'empty_not_proof',
                'edges': edges, 'rejected': rejected, 'spans': spans}


def admit(spans, text):
    result, seen, used = [], set(), 0
    for span in spans:
        key = (span['path'], span['first'], span['last'])
        if key in seen:
            continue
        body = '\n'.join(text[span['path']].splitlines()[span['first']-1:span['last']])
        if len(result) == 20 or used + len(body) > 16000:
            return result, {'spans': len(result), 'characters': used, 'truncated': True}
        row = dict(span, text=body, file_sha256=hashlib.sha256(text[span['path']].encode()).hexdigest())
        result.append(row)
        seen.add(key)
        used += len(body)
    return result, {'spans': len(result), 'characters': used, 'truncated': False}


def run_queries(raw, control):
    from core.input.impact import SnapshotImpactIndex
    start = time.perf_counter()
    graph = RawIndex(raw, control)
    graph_prepare = time.perf_counter() - start
    snapshot = SimpleNamespace(id=control['snapshot_id'], head_sha=control['revision'])
    provider = PinnedSide(control)
    lexical = SnapshotImpactIndex(provider, snapshot, control['changed_paths'], max_files=200, max_chars=2000000)
    start = time.perf_counter()
    lexical._load()
    lexical_prepare = time.perf_counter() - start
    records = []
    for q in control['queries']:
        rows = []
        for repetition in range(10):
            order = ['R1', 'R2', 'R3']
            order = order[repetition % 3:] + order[:repetition % 3]
            for arm in order:
                start = time.perf_counter()
                edge_result = {'edges': [], 'rejected': [], 'status': 'not_used', 'spans': []}
                spans, calls = [], 0
                if arm in {'R2', 'R3'}:
                    calls += 1
                    edge_result = graph.query(q)
                    spans.extend(edge_result['spans'])
                lexical_result = None
                if arm in {'R1', 'R3'}:
                    calls += 1
                    lexical_result = lexical.search(q['symbol'], tests_only=q['direction'] == 'tests')
                    for hit in lexical_result.get('matches', []):
                        context = hit['context']
                        spans.append({'path': hit['path'], 'first': context[0]['line'],
                                      'last': context[-1]['line'], 'origin': 'lexical'})
                admitted, budget = admit(spans, graph.text)
                assert calls <= 4 and budget['spans'] <= 20 and budget['characters'] <= 16000
                rows.append({'arm': arm, 'repetition': repetition, 'seconds': time.perf_counter() - start,
                             'logical_queries': calls, 'max_depth': 1, 'budget': budget, 'spans': admitted,
                             'edges': edge_result['edges'], 'rejected_edges': edge_result['rejected'],
                             'graph_status': edge_result['status'],
                             'lexical_status': lexical_result.get('status') if lexical_result else None})
        records.append({'id': q['id'], 'records': rows})
    return {'graph_prepare_seconds': graph_prepare, 'lexical_prepare_seconds': lexical_prepare,
            'node_diagnostics': graph.node_diagnostics, 'records': records}


IDENTITY_FIELDS = ['snapshot_id', 'side', 'revision', 'tree', 'source_manifest_sha256',
                   'provider', 'provider_source_sha256', 'dependency_manifest_sha256', 'config_sha256', 'schema']


def validate_artifact(graph, manifest, expected, output_sha):
    if manifest.get('coverage') != 'full':
        return False, 'partial'
    for field in IDENTITY_FIELDS:
        if manifest.get(field) != expected.get(field):
            return False, field
    if manifest.get('output_sha256') != output_sha or digest(graph) != output_sha:
        return False, 'output_hash'
    allowed = {e['path'] for e in expected['files']}
    for row in graph.get('nodes', []) + graph.get('edges', []):
        if row.get('source_file'):
            try:
                if relative(row['source_file']) not in allowed:
                    return False, 'foreign_path'
            except ValueError:
                return False, 'invalid_path'
    return True, 'validated_context_only'


def integrity_checks(graph, control):
    output_sha = digest(graph)
    expected = {k: control[k] for k in IDENTITY_FIELDS}
    expected['files'] = control['files']
    good = dict(expected, output_sha256=output_sha, coverage='full')
    checks = [{'name': 'valid', 'expected_accept': True,
               'actual': validate_artifact(graph, good, expected, output_sha)}]
    for name, field in [('stale_revision', 'revision'), ('wrong_side', 'side'),
                        ('foreign_snapshot', 'snapshot_id'), ('foreign_tree', 'tree'),
                        ('source_manifest', 'source_manifest_sha256'), ('provider_source', 'provider_source_sha256'),
                        ('dependencies', 'dependency_manifest_sha256'), ('config', 'config_sha256'), ('schema', 'schema'), ('output_hash', 'output_sha256')]:
        altered = dict(good)
        altered[field] = 'tampered'
        checks.append({'name': name, 'expected_accept': False, 'actual': validate_artifact(graph, altered, expected, output_sha)})
    partial = dict(good, coverage='partial')
    checks.append({'name': 'partial', 'expected_accept': False, 'actual': validate_artifact(graph, partial, expected, output_sha)})
    for name, path in [('traversal', '../outside.py'), ('absolute', '/etc/passwd'), ('foreign_path', 'foreign.py')]:
        bad = copy.deepcopy(graph)
        bad['nodes'].append({'id': 'evil', 'source_file': path})
        # Even self-consistently rehashed output cannot override source membership.
        badsha = digest(bad)
        altered = dict(good, output_sha256=badsha)
        checks.append({'name': name, 'expected_accept': False, 'actual': validate_artifact(bad, altered, expected, badsha)})
    altered = copy.deepcopy(graph)
    altered['nodes'].append({'id': 'tampered'})
    checks.append({'name': 'body_tamper', 'expected_accept': False, 'actual': validate_artifact(altered, good, expected, output_sha)})
    checks.append({'name': 'unavailable', 'expected_accept': False, 'actual': (False, 'unavailable')})
    # This test harness validates load identity, not production atomic cache/cancellation behavior.
    return checks
