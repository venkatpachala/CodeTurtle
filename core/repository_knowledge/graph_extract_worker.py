"""Standalone sandbox worker. No application/Graphify imports before isolation checks."""
import ctypes
import errno
import hashlib
import importlib.abc
import importlib.metadata
import json
import os
from pathlib import Path
import resource
import socket
import sys
from contextlib import redirect_stderr, redirect_stdout


def require(condition, code=83):
    if not condition:
        raise SystemExit(code)


def main():
    hard = resource.getrlimit(resource.RLIMIT_NPROC)[1]
    process_cap = 128 if hard == resource.RLIM_INFINITY else min(hard,128)
    resource.setrlimit(resource.RLIMIT_NPROC, (process_cap, process_cap))
    lib = ctypes.CDLL('libseccomp.so.2')
    lib.seccomp_init.argtypes = [ctypes.c_uint32]
    lib.seccomp_init.restype = ctypes.c_void_p
    lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    lib.seccomp_syscall_resolve_name.restype = ctypes.c_int
    lib.seccomp_rule_add.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint]
    lib.seccomp_load.argtypes = [ctypes.c_void_p]
    lib.seccomp_release.argtypes = [ctypes.c_void_p]
    ctx = lib.seccomp_init(0x7fff0000)
    require(ctx)
    for name in ('socket', 'socketpair', 'clone', 'clone3', 'fork', 'vfork', 'execve', 'execveat'):
        num = lib.seccomp_syscall_resolve_name(name.encode())
        require(num >= 0 and lib.seccomp_rule_add(ctx, 0x00050000 | errno.EPERM, num, 0) == 0)
    require(lib.seccomp_load(ctx) == 0)
    lib.seccomp_release(ctx)
    require(0 < resource.getrlimit(resource.RLIMIT_AS)[1] <= 2147483648)
    require(0 < resource.getrlimit(resource.RLIMIT_CPU)[1] <= 60)
    require(0 < resource.getrlimit(resource.RLIMIT_FSIZE)[1] <= 67108864)
    require(str(Path('/proc/self/ns/net').readlink()) != os.environ['QUAL_HOST_NETNS'])
    require(not Path('/home').exists() and not Path('/root/.ssh').exists())
    require(not list(Path('/tmp/home').iterdir()))
    require(not any(any(word in name for word in ('SECRET', 'TOKEN', 'PASSWORD', 'API_KEY')) for name in os.environ))
    for path, cap in (('/tmp', 268435456), ('/output', 67108864)):
        fs = os.statvfs(path)
        require(fs.f_blocks * fs.f_frsize <= cap)
    try:
        socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    except PermissionError:
        pass
    else:
        raise RuntimeError('network permitted')
    try:
        os.fork()
    except PermissionError:
        pass
    else:
        raise RuntimeError('process creation permitted')
    control = json.loads(Path('/control.json').read_text())
    identity = control['identity']
    for path in (Path('/deps/graphify/extract.py'), *(Path('/input') / f['path'] for f in identity['files'])):
        try:
            fd = os.open(path, os.O_RDWR)
        except OSError as exc:
            require(exc.errno == errno.EROFS)
        else:
            os.close(fd)
            raise RuntimeError('source mount writable')
    for name, wanted in control['pins'].items():
        require(hashlib.sha256((Path('/deps/graphify') / name).read_bytes()).hexdigest() == wanted, 81)
    paths = []
    for entry in identity['files']:
        path = Path('/input') / entry['path']
        require(hashlib.sha256(path.read_bytes()).hexdigest() == entry['sha256'], 82)
        paths.append(path)
    require(sorted(str(p.relative_to('/input')) for p in Path('/input').rglob('*') if p.is_file()) == sorted(e['path'] for e in identity['files']), 82)
    sys.path[:0] = ['/deps']
    require('/input' not in sys.path)

    def audit(event, args):
        if event == 'exec' and str(args[0].co_filename).startswith('/input/'):
            raise RuntimeError('target execution prohibited')
        if event == 'import' and len(args) > 1 and isinstance(args[1], str) and args[1].startswith('/input/'):
            raise RuntimeError('target import prohibited')
    sys.addaudithook(audit)

    class Guard(importlib.abc.MetaPathFinder):
        def find_spec(self, fullname, path=None, target=None):
            if fullname.startswith(('graphify.llm', 'graphify.cli', 'graphify.install', 'graphify.ingest',
                                    'graphify.hooks', 'graphify.cluster', 'graphify.serve', 'graphify.transcribe')):
                raise ImportError('non-code extraction disabled')
    sys.meta_path.insert(0, Guard())
    require(importlib.metadata.version('graphifyy') == '0.9.50', 81)
    from graphify.extract import extract
    with open('/tmp/extraction.log', 'w') as log, redirect_stdout(log), redirect_stderr(log):
        raw = extract(paths, cache_root=Path('/output'), root=Path('/input'), parallel=False, max_workers=1)
    require(not any(str(getattr(m, '__file__', '')).startswith('/input/') for m in sys.modules.values()))
    for entry in identity['files']:
        require(hashlib.sha256((Path('/input') / entry['path']).read_bytes()).hexdigest() == entry['sha256'], 82)
    usage = resource.getrusage(resource.RUSAGE_SELF)
    print(json.dumps({'cpu_seconds': usage.ru_utime + usage.ru_stime, 'peak_rss_kib': usage.ru_maxrss,
        'isolation_validated': True, 'version': '0.9.50', 'raw': raw,
        'limits': {name:resource.getrlimit(getattr(resource,name)) for name in ('RLIMIT_AS','RLIMIT_CPU','RLIMIT_NPROC','RLIMIT_FSIZE')}}))


if __name__ == '__main__':
    main()
