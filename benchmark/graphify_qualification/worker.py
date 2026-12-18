"""Sandbox entry. Isolation checks precede all third-party/repository imports."""
import base64
import ctypes
import errno
import hashlib
import importlib.abc
import importlib.metadata
import io
import json
import os
from pathlib import Path
import resource
import socket
import sys
import time

sys.path[:0] = ['/harness', '/app', '/deps']


def lockdown():
    sec = ctypes.CDLL('libseccomp.so.2', use_errno=True)
    sec.seccomp_init.argtypes = [ctypes.c_uint32]
    sec.seccomp_init.restype = ctypes.c_void_p
    sec.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    sec.seccomp_syscall_resolve_name.restype = ctypes.c_int
    sec.seccomp_rule_add.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint]
    sec.seccomp_load.argtypes = [ctypes.c_void_p]
    sec.seccomp_release.argtypes = [ctypes.c_void_p]
    ctx = sec.seccomp_init(0x7fff0000)  # ALLOW default; deny all new processes and network sockets.
    assert ctx
    for name in ['socket', 'socketpair', 'clone', 'clone3', 'fork', 'vfork', 'execve', 'execveat']:
        num = sec.seccomp_syscall_resolve_name(name.encode())
        assert num >= 0
        assert sec.seccomp_rule_add(ctx, 0x00050000 | errno.EPERM, num, 0) == 0
    assert sec.seccomp_load(ctx) == 0
    sec.seccomp_release(ctx)


class ImportGuard(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.startswith(('graphify.llm', 'graphify.cli', 'graphify.install', 'graphify.ingest',
                                'graphify.transcribe', 'graphify.hooks', 'graphify.cluster', 'graphify.serve')):
            raise ImportError('Disallowed semantic/assistant/provider route: ' + fullname)
        return None


def audit(event, args):
    if event == 'exec':
        filename = str(args[0].co_filename)
        if filename.startswith('/input/'):
            raise RuntimeError('TARGET_CODE_EXECUTION_DENIED: ' + filename)
    if event == 'import' and len(args) > 1 and isinstance(args[1], str) and args[1].startswith('/input/'):
        raise RuntimeError('TARGET_IMPORT_DENIED')


def preflight():
    checks = {}
    assert resource.getrlimit(resource.RLIMIT_AS) == (2147483648, 2147483648)
    assert resource.getrlimit(resource.RLIMIT_CPU) == (60, 60)
    assert resource.getrlimit(resource.RLIMIT_NPROC) == (128, 128)
    checks['rlimits'] = {n: resource.getrlimit(getattr(resource, n)) for n in ['RLIMIT_AS', 'RLIMIT_CPU', 'RLIMIT_NPROC', 'RLIMIT_FSIZE']}
    for label, path in [('fixture', next(Path('/input').rglob('*.py'))),
                        ('graphify', Path('/deps/graphify/extract.py')),
                        ('baseline', Path('/app/core/input/impact.py'))]:
        try:
            fd = os.open(path, os.O_RDWR)
        except OSError as e:
            assert e.errno == errno.EROFS, (label, e)
            checks[label + '_readonly'] = True
        else:
            os.close(fd)
            raise RuntimeError('ISOLATION_FAILURE writable ' + label)
    assert not Path('/home/venkat').exists()
    assert not Path('/root/.ssh').exists()
    assert not Path('/app/.git').exists()
    assert not Path('/gold').exists()
    assert not any(k for k in os.environ if any(s in k.upper() for s in ['TOKEN', 'SECRET', 'PASSWORD', 'API_KEY']))
    assert not list(Path('/tmp/home').iterdir())
    checks['private_environment_absent'] = True
    for path, cap in [('/output', 67108864), ('/tmp', 268435456)]:
        fs = os.statvfs(path)
        assert fs.f_blocks * fs.f_frsize <= cap
        checks[path + '_quota'] = fs.f_blocks * fs.f_frsize
    assert str(Path('/proc/self/ns/net').readlink()) != os.environ['QUAL_HOST_NETNS']
    checks['network_namespace_differs_from_host'] = True
    assert '/input' not in sys.path
    checks['fixture_not_on_import_path'] = True
    try:
        socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    except PermissionError:
        checks['socket_denied'] = True
    else:
        raise RuntimeError('ISOLATION_FAILURE network socket permitted')
    try:
        os.fork()
    except PermissionError:
        checks['new_process_denied'] = True
    else:
        raise RuntimeError('ISOLATION_FAILURE fork permitted')
    return checks


def digest(b):
    return hashlib.sha256(b).hexdigest()


def main():
    resource.setrlimit(resource.RLIMIT_NPROC, (128, 128))
    lockdown()
    sys.meta_path.insert(0, ImportGuard())
    sys.addaudithook(audit)
    try:
        checks = preflight()
    except Exception as e:
        raise RuntimeError('ISOLATION_FAILURE: ' + repr(e)) from e
    if sys.argv[1] == 'preflight':
        # Prove fixture code compilation/execution is rejected before its body can run.
        filename = str(next(Path('/input').rglob('*.py')))
        try:
            exec(compile('raise AssertionError("executed")', filename, 'exec'), {})
        except RuntimeError as e:
            assert 'TARGET_CODE_EXECUTION_DENIED' in str(e)
            checks['target_execution_denied'] = True
        print(json.dumps({'isolation': checks}))
        return
    print('ISOLATION_OK', file=sys.stderr, flush=True)
    control = json.loads(Path('/control.json').read_text())
    for e in control['files']:
        assert digest((Path('/input') / e['path']).read_bytes()) == e['sha256']
    assert sorted(e['path'] for e in control['files']) == sorted(str(p.relative_to('/input')) for p in Path('/input').rglob('*.py'))
    assert importlib.metadata.version('graphifyy') == '0.9.50'
    if sys.argv[1] == 'selfcheck':
        from selfchecks import check
        checked = check(json.loads(Path('/raw-input.json').read_text()), control)
        print(json.dumps({'isolation': checks, 'selfchecks': checked}))
        return
    captured = io.StringIO()
    if sys.argv[1] == 'replay':
        start = time.perf_counter()
        loaded = json.loads(Path('/raw-input.json').read_text())
        warm_load = time.perf_counter() - start
        cold = None
    else:
        from graphify.extract import extract
        paths = [Path('/input') / e['path'] for e in control['files']]
        start = time.perf_counter()
        oldout, olderr = sys.stdout, sys.stderr
        sys.stdout = sys.stderr = captured
        try:
            graph = extract(paths, cache_root=Path('/output'), root=Path('/input'), parallel=False, max_workers=1)
        finally:
            sys.stdout, sys.stderr = oldout, olderr
        cold = time.perf_counter() - start
        Path('/output/raw.json').write_text(json.dumps(graph, sort_keys=True))
        start = time.perf_counter()
        loaded = json.loads(Path('/output/raw.json').read_text())
        warm_load = time.perf_counter() - start
    from retrieval import run_queries, integrity_checks
    tamper = integrity_checks(loaded, control)
    assert tamper[0]['actual'][0], tamper[0]
    results = run_queries(loaded, control)
    assert not any(str(getattr(m, '__file__', '')).startswith('/input/') for m in sys.modules.values())
    for e in control['files']:
        assert digest((Path('/input') / e['path']).read_bytes()) == e['sha256']
    files = {}
    sizes = {}
    for p in sorted(Path('/output').rglob('*')):
        if p.is_file():
            key = str(p.relative_to('/output'))
            data = p.read_bytes()
            files[key] = base64.b64encode(data).decode()
            sizes[key] = len(data)
    metrics = {'cold_extract_seconds': cold, 'warm_load_seconds': warm_load,
               'peak_rss_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
               'file_sizes': sizes, 'output_cache_bytes': sum(sizes.values()), 'serial_workers': 1}
    print(json.dumps({'runtime_version': importlib.metadata.version('graphifyy'), 'isolation': checks,
                      'metrics': metrics, 'queries': results, 'integrity': tamper,
                      'extraction_log': captured.getvalue()[:65536], 'files': files}))


if __name__ == '__main__':
    main()
