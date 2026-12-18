"""Trusted stdlib freeze/reconciliation. Run before any Graphify extraction."""
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / '.validation/02a-execution-20261218'
FIX = ROOT / 'tests/fixtures/graphify_qualification'


def sha(b):
    return hashlib.sha256(b).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode()


def module(path):
    parts = list(Path(path).with_suffix('').parts)
    if parts[0] == 'src':
        parts = parts[1:]
    return '.'.join(parts)


def main():
    assert not (RUN / 'freeze.json').exists()
    assert not list(RUN.glob('??_*-base')) and not list(RUN.glob('??_*-head')), 'extraction preceded labels'
    author = json.loads((RUN / 'annotation-author.json').read_text())
    second = json.loads((RUN / 'annotation-independent.json').read_text())
    independent = {c['case_id']: c for c in second['cases']}
    for path, digest in second['source_sha256'].items():
        assert sha((ROOT / path).read_bytes()) == digest
    gold = json.loads(json.dumps(author))
    reconciliations = []
    for case in gold['cases']:
        for side, item in case['sides'].items():
            prefix = 'tests/fixtures/graphify_qualification/' + case['id'] + '/' + side + '/'
            annotations = independent[case['id']]['sides'][side]
            calls = []
            for e in annotations['calls']:
                sp, tp = e['source_path'].removeprefix(prefix), e['target_path'].removeprefix(prefix)
                calls.append((sp, e['source_qualified_name'].removeprefix(module(sp) + '.'),
                              tp, e['target_qualified_name'].removeprefix(module(tp) + '.'), e['line']))
            imports = [(e['source_path'].removeprefix(prefix), e['target_path'].removeprefix(prefix), e['line'])
                       for e in annotations['imports']]
            for q in item['queries']:
                if q['id'] == 'casefold_collision':
                    q['edges'] = [{'source_path': 'pkg/casefold.py', 'source_name': 'entry',
                                   'target_path': 'pkg/casefold.py', 'target_name': 'Run', 'relation': 'calls', 'line': 8}]
                    text = (FIX / case['id'] / side / 'pkg/casefold.py').read_text().splitlines()[7]
                    q['witnesses'] = [{'path': 'pkg/casefold.py', 'line': 8, 'text': text,
                                       'changed': False, 'file_changed': False}]
                    q['expected_status'] = 'supported'
                    q['unsupported'] = []
                    reconciliations.append({'case': case['id'], 'side': side,
                        'decision': 'Python Run/run remain distinct; entry->Run is statically supported. Provider ID risk must not erase a source-supported expected edge. Ambiguous abstention allowed but counts as missing, never wrong-target exactness.'})
                for e in q['edges']:
                    if e['relation'] == 'calls':
                        assert (e['source_path'], e['source_name'], e['target_path'], e['target_name'], e['line']) in calls, e
                    else:
                        assert (e['source_path'], e['target_path'], e['line']) in imports, e
                for w in q['witnesses']:
                    assert (FIX / case['id'] / side / w['path']).read_text().splitlines()[w['line'] - 1] == w['text']
    (RUN / 'gold-reconciled.json').write_text(json.dumps(gold, indent=2))
    (RUN / 'annotation-reconciliation.json').write_text(json.dumps(reconciliations, indent=2))
    # Create immutable Git objects for synthetic fixtures; no repository branch/checkpoint changes.
    gitdir = RUN / 'fixture-objects.git'
    env = {'PATH': '/usr/bin:/bin', 'HOME': str(RUN / 'git-home'), 'GIT_CONFIG_NOSYSTEM': '1',
           'GIT_CONFIG_GLOBAL': '/dev/null', 'GIT_AUTHOR_NAME': 'CodeTurtle fixture author',
           'GIT_AUTHOR_EMAIL': 'fixture@invalid', 'GIT_COMMITTER_NAME': 'CodeTurtle fixture author',
           'GIT_COMMITTER_EMAIL': 'fixture@invalid', 'GIT_AUTHOR_DATE': '2026-12-18T00:00:00Z',
           'GIT_COMMITTER_DATE': '2026-12-18T00:00:00Z'}
    subprocess.run(['/usr/bin/git', 'init', '--bare', '--template=', str(gitdir)], env=env, check=True, capture_output=True)
    def git(*args, data=None, index=None):
        use = dict(env)
        if index:
            use['GIT_INDEX_FILE'] = str(index)
        return subprocess.check_output(['/usr/bin/git', '--git-dir=' + str(gitdir), '-c', 'core.hooksPath=/dev/null', *args], input=data, env=use)
    identity = json.loads((RUN / 'runtime-identity.json').read_text())
    source_manif = json.loads((ROOT / '.validation/02a-feasibility-20261218/upstream-source-manifest.json').read_text())
    provider_sha = sha(canonical(source_manif))
    config = {'parallel': False, 'max_workers': 1, 'max_files': 200, 'max_chars': 2000000,
              'logical_query_cap': 4, 'depth_cap': 2, 'witness_cap': 20, 'context_chars': 16000,
              'repetitions': 10, 'memory': 2147483648, 'cpu': 60, 'wall': 120,
              'process_cap': 128, 'output': 67108864, 'scratch': 268435456}
    cases, protected, fixtures = [], [], []
    for case in gold['cases']:
        result = {'id': case['id'], 'sides': {}}
        basebytes = {str(p.relative_to(FIX / case['id'] / 'base')): p.read_bytes() for p in (FIX / case['id'] / 'base').rglob('*.py')}
        headbytes = {str(p.relative_to(FIX / case['id'] / 'head')): p.read_bytes() for p in (FIX / case['id'] / 'head').rglob('*.py')}
        changed = sorted(p for p in basebytes.keys() | headbytes.keys() if basebytes.get(p) != headbytes.get(p))
        commits = {}
        for side in ['base', 'head']:
            src = FIX / case['id'] / side
            files = []
            index = RUN / (case['id'] + '-' + side + '.index')
            for p in sorted(src.rglob('*.py')):
                path, data = str(p.relative_to(src)), p.read_bytes()
                row = {'path': path, 'sha256': sha(data), 'size': len(data)}
                files.append(row)
                fixtures.append(dict(row, case=case['id'], side=side))
                oid = git('hash-object', '-w', '--stdin', data=data).decode().strip()
                git('update-index', '--add', '--cacheinfo', '100644,' + oid + ',' + path, index=index)
                protected.append({'path': str(p.relative_to(ROOT)), 'sha256': sha(data)})
            assert len(files) <= 20 and sum(e['size'] for e in files) <= 102400
            tree = git('write-tree', index=index).decode().strip()
            args = ['commit-tree', tree]
            if side == 'head':
                args += ['-p', commits['base']]
            commit = git(*args, data=(case['id'] + ' ' + side + '\n').encode()).decode().strip()
            commits[side] = commit
            # Re-materialize from immutable Git blobs, not live fixture source.
            proj = RUN / 'snapshots' / case['id'] / side
            proj.mkdir(parents=True, exist_ok=False)
            for e in files:
                data = git('show', commit + ':' + e['path'])
                assert sha(data) == e['sha256']
                target = proj / e['path']; target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes(data)
                protected.append({'path': str(target.relative_to(ROOT)), 'sha256': sha(data)})
            control = {'case': case['id'], 'side': side, 'revision': commit, 'tree': tree, 'files': files,
                'source_manifest_sha256': sha(canonical(files)), 'changed_paths': changed,
                'provider': 'graphifyy:0.9.50', 'provider_source_sha256': provider_sha,
                'dependency_manifest_sha256': identity['manifest_sha256'], 'config_sha256': sha(canonical(config)),
                'schema': 'raw-graphify-0.9.50-experiment-v1',
                'queries': [{k: q[k] for k in ['id', 'path', 'qualified_name', 'direction', 'symbol']} for q in case['sides'][side]['queries']]}
            control['snapshot_id'] = sha(canonical({'case': case['id'], 'base': commits['base'], 'head': commits.get('head', 'pending')}))
            cpath = RUN / 'controls' / (case['id'] + '-' + side + '.json')
            cpath.parent.mkdir(exist_ok=True);cpath.write_text(json.dumps(control, indent=2))
            result['sides'][side] = {'projection': str(proj.relative_to(ROOT)), 'control': str(cpath.relative_to(ROOT)), 'revision': commit, 'tree': tree}
        # Both sides share comparison snapshot ID, but side/revision remain distinct.
        snapshot_id = sha(canonical({'case': case['id'], **commits}))
        for item in result['sides'].values():
            path = ROOT / item['control']; value = json.loads(path.read_text());value['snapshot_id'] = snapshot_id
            path.write_text(json.dumps(value, indent=2));protected.append({'path': str(path.relative_to(ROOT)), 'sha256': sha(path.read_bytes())})
        cases.append(result)
    for name in ['annotation-author.json', 'annotation-independent.json', 'gold-reconciled.json', 'annotation-reconciliation.json']:
        p = RUN / name;protected.append({'path': str(p.relative_to(ROOT)), 'sha256': sha(p.read_bytes())})
    for p in sorted(Path(__file__).parent.glob('*.py')):
        protected.append({'path': str(p.relative_to(ROOT)), 'sha256': sha(p.read_bytes())})
    denominators = {'pairs': len(cases), 'side_trees': len(cases) * 2, 'files': len(fixtures),
        'queries': sum(len(s['queries']) for c in gold['cases'] for s in c['sides'].values()),
        'supported_edges_query_scoped': sum(len(q['edges']) for c in gold['cases'] for s in c['sides'].values() for q in s['queries']),
        'witnesses_query_scoped': sum(len(q['witnesses']) for c in gold['cases'] for s in c['sides'].values() for q in s['queries'])}
    (RUN / 'fixture-manifest.json').write_text(json.dumps(fixtures, indent=2))
    freeze = {'protocol': config, 'adoption_gates': {'precision': 0.95, 'anchor_validity': 1.0, 'all_required_direct_edges': True,
        'R3_recall_at_least_R1': True, 'unchanged_caller_no_regression': True, 'alias_or_cross_file_gain': True,
        'reject_all_negative_artifacts': True, 'no_fabricated_dynamic_exactness': True, 'warm_query_p95_seconds': 1.0},
        'denominators': denominators, 'cases': cases, 'protected': protected, 'created_before_graphify': True}
    (RUN / 'freeze.json').write_text(json.dumps(freeze, indent=2));print(json.dumps(denominators, indent=2))


if __name__ == '__main__':
    main()
