"""Trusted stdlib experiment supervisor. Never import repository/Graphify on host."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import selectors
import signal
import subprocess
import time

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / '.validation/02a-execution-20261218'
FEAS = ROOT / '.validation/02a-feasibility-20261218'
HARNESS = Path(__file__).resolve().parent
DEPS = ROOT / '.venv/lib/python3.12/site-packages'
PYTHON = (ROOT / '.venv/bin/python').resolve()
PYBASE = PYTHON.parent.parent
LIMIT = 64 * 1024 * 1024


def digest(data):
    return hashlib.sha256(data).hexdigest()


def identity():
    """Hash source/data, metadata and verify installed distribution RECORD, no import."""
    import csv
    import io
    metadata = DEPS / 'graphifyy-0.9.50.dist-info'
    assert 'Version: 0.9.50\n' in (metadata / 'METADATA').read_text()
    inspected = json.loads((FEAS / 'upstream-source-manifest.json').read_text())
    for item in inspected:
        if item['path'].startswith('graphify/'):
            assert digest((DEPS / item['path']).read_bytes()) == item['sha256'], item
    verified = []
    for path, checksum, size in csv.reader(io.StringIO((metadata / 'RECORD').read_text())):
        if not checksum:
            continue
        p = DEPS / path
        kind, value = checksum.split('=', 1)
        assert kind == 'sha256'
        got = base64.urlsafe_b64encode(hashlib.sha256(p.read_bytes()).digest()).decode().rstrip('=')
        assert got == value and p.stat().st_size == int(size), path
        verified.append(path)
    # Freeze all dependency/runtime files visible to execution, including outside-lock packages.
    entries = []
    for prefix, folder in [('deps', DEPS), ('runtime', PYBASE)]:
        for p in sorted(folder.rglob('*')):
            if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc':
                entries.append({'path': prefix + '/' + str(p.relative_to(folder)), 'sha256': digest(p.read_bytes())})
    result = {'version': '0.9.50', 'upstream_commit': '43d54acbfa9e731f7a592bb582c1f4b9d48ed73e',
              'record_verified_count': len(verified), 'entries': entries,
              'manifest_sha256': digest(json.dumps(entries, sort_keys=True).encode())}
    (RUN / 'runtime-identity.json').write_text(json.dumps(result, indent=2))
    return result


def projection():
    dest = RUN / 'reviewer-v2'
    dest.mkdir(exist_ok=False)
    # Only existing lexical baseline and its necessary source modules; no evaluator/gold.
    names = sorted(str(p.relative_to(ROOT)) for p in (ROOT / 'core').rglob('*.py')) + ['config.py']
    entries = []
    for name in names:
        p = ROOT / name
        target = dest / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(p.read_bytes())
        entries.append({'path': name, 'sha256': digest(p.read_bytes())})
    (RUN / 'reviewer-manifest.json').write_text(json.dumps(entries, indent=2))


def argv_for(input_dir, control, action, raw_input=None):
    args = ['/usr/bin/prlimit', '--as=2147483648:2147483648', '--cpu=60:60',
            '--nofile=128:128', '--fsize=67108864:67108864', '--core=0:0',
            '/usr/bin/bwrap', '--unshare-all', '--unshare-user', '--die-with-parent', '--new-session',
            '--uid', str(os.getuid()), '--gid', str(os.getgid()), '--cap-drop', 'ALL',
            '--disable-userns', '--assert-userns-disabled', '--clearenv',
            '--ro-bind', '/usr', '/usr', '--symlink', 'usr/bin', '/bin',
            '--symlink', 'usr/lib', '/lib', '--symlink', 'usr/lib64', '/lib64',
            '--ro-bind', str(PYBASE), '/runtime', '--ro-bind', str(DEPS), '/deps',
            '--ro-bind', str(HARNESS), '/harness', '--ro-bind', str(RUN / 'reviewer-v2'), '/app',
            '--ro-bind', str(input_dir), '/input', '--ro-bind', str(control), '/control.json',
            '--proc', '/proc', '--remount-ro', '/proc', '--dev', '/dev',
            '--size', '268435456', '--tmpfs', '/tmp', '--dir', '/tmp/home',
            '--size', '67108864', '--tmpfs', '/output', '--remount-ro', '/', '--chdir', '/output']
    if raw_input is not None:
        where = args.index('--remount-ro', args.index('/output'))
        args[where:where] = ['--ro-bind', str(raw_input), '/raw-input.json']
    env = {'HOME': '/tmp/home', 'XDG_CONFIG_HOME': '/tmp/home/config', 'XDG_CACHE_HOME': '/tmp/cache',
           'PATH': '/usr/bin', 'TMPDIR': '/tmp', 'LANG': 'C.UTF-8', 'LC_ALL': 'C.UTF-8',
           'PYTHONDONTWRITEBYTECODE': '1', 'GRAPHIFY_OUT': '/output/graphify-out', 'GRAPHIFY_MAX_WORKERS': '1',
           'QUAL_HOST_NETNS': str(Path('/proc/self/ns/net').readlink()), 'OMP_NUM_THREADS': '1', 'OPENBLAS_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1', 'NUMEXPR_NUM_THREADS': '1'}
    for k, v in env.items():
        args += ['--setenv', k, v]
    return args + ['--', '/runtime/bin/python3.12', '-I', '-S', '-B', '/harness/worker.py', action]


def sandbox(label, input_dir, control, action, raw_input=None):
    out = RUN / label
    out.mkdir(exist_ok=False)  # Never overwrite an attempt or silently retry.
    args = argv_for(input_dir, control, action, raw_input)
    started = time.monotonic()
    record = {'argv': args, 'wall_seconds': 120, 'stdout_cap': LIMIT, 'action': action}
    (out / 'command.json').write_text(json.dumps(record, indent=2))
    proc = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True,
                            env={'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8'})
    selector = selectors.DefaultSelector()
    selector.register(proc.stdout, selectors.EVENT_READ, 'stdout')
    selector.register(proc.stderr, selectors.EVENT_READ, 'stderr')
    buffers = {'stdout': bytearray(), 'stderr': bytearray()}
    deadline = started + 120
    reason = None
    while selector.get_map():
        if time.monotonic() >= deadline:
            reason = 'absolute_wall_deadline'
        if reason:
            os.killpg(proc.pid, signal.SIGKILL)
            break
        for key, _ in selector.select(min(0.1, max(0, deadline - time.monotonic()))):
            block = os.read(key.fileobj.fileno(), 65536)
            if not block:
                selector.unregister(key.fileobj)
                continue
            buffers[key.data].extend(block)
            if sum(map(len, buffers.values())) > LIMIT:
                reason = 'supervisor_output_cap'
                break
    try:
        proc.wait(timeout=max(0.1, deadline - time.monotonic()))
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.wait(timeout=5)
        reason = 'absolute_wall_deadline'
    for key in buffers:
        (out / (key + '.log')).write_bytes(buffers[key][:LIMIT])
    if b'ISOLATION_OK\n' in buffers['stderr']:
        (out / 'isolation-ok.json').write_text('{"pre_import_checks": true}')
    record.update(exit_code=proc.returncode, termination_reason=reason,
                  elapsed_seconds=time.monotonic() - started)
    if proc.returncode == 0 and not reason:
        result = json.loads(buffers['stdout'])
        (out / 'result.json').write_text(json.dumps(result, indent=2))
        for name, content in result.pop('files', {}).items():
            rel = Path(name)
            assert not rel.is_absolute() and '..' not in rel.parts
            target = out / 'output' / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(base64.b64decode(content))
        record['metrics'] = result.get('metrics')
    (out / 'command.json').write_text(json.dumps(record, indent=2))
    print(label, 'exit', proc.returncode, reason or '', round(record['elapsed_seconds'], 4), flush=True)
    return proc.returncode == 0 and not reason


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['prepare', 'preflight', 'run', 'project', 'replay', 'selfcheck'])
    action = parser.parse_args().action
    RUN.mkdir(exist_ok=True)
    if action == 'prepare':
        identity()
        projection()
        sentinel = RUN / 'sentinel'
        sentinel.mkdir(exist_ok=False)
        (sentinel / 'sentinel.py').write_text('raise RuntimeError("TARGET MUST NEVER EXECUTE")\n')
        (RUN / 'preflight-control.json').write_text('{}')
    elif action == 'project':
        projection()
    elif action == 'preflight':
        assert sandbox('isolation-preflight-v4', RUN / 'sentinel', RUN / 'preflight-control.json', 'preflight')
    elif action == 'selfcheck':
        assert sandbox('focused-selfchecks', RUN / 'snapshots/01_direct/base', RUN / 'controls/01_direct-base.json', 'selfcheck', RUN / '01_direct-base/output/raw.json')
    else:
        assert (RUN / 'isolation-preflight-v4/result.json').is_file(), 'isolation not qualified'
        # Freeze must have reconciled both independent annotations before Graphify is imported.
        freeze = json.loads((RUN / 'freeze.json').read_text())
        if action == 'replay':
            freeze = json.loads((RUN / 'replay-freeze.json').read_text())
        for entry in freeze['protected']:
            assert digest((ROOT / entry['path']).read_bytes()) == entry['sha256'], entry
        current_identity = identity()  # Revalidate source immediately before execution.
        for case in freeze['cases']:
            for side in ['base', 'head']:
                control = json.loads((ROOT / case['sides'][side]['control']).read_text())
                assert control['dependency_manifest_sha256'] == current_identity['manifest_sha256']
        for case in freeze['cases']:
            for side in ['base', 'head']:
                c = case['sides'][side]
                label = ('replay2-' if action == 'replay' else '') + case['id'] + '-' + side
                raw_input = RUN / (case['id'] + '-' + side) / 'output/raw.json' if action == 'replay' else None
                good = sandbox(label, ROOT / c['projection'], ROOT / c['control'], 'replay' if action == 'replay' else 'qualify', raw_input)
                # A required isolation failure stops every following extraction, ordinary extraction errors do not vanish.
                if not good:
                    record = json.loads((RUN / label / 'command.json').read_text())
                    if not (RUN / label / 'isolation-ok.json').is_file():
                        raise SystemExit('Required isolation failed; remaining cases NOT_ATTEMPTED')


if __name__ == '__main__':
    main()
