"""Explicit local-only Graphify extraction in the qualified Linux isolation profile."""
from __future__ import annotations

import importlib.metadata
import json
import os
from pathlib import Path
import selectors
import resource
import signal
import subprocess
import sys
import tempfile
import time

from core.repository_knowledge.graph_artifacts import GraphUnavailable, encode, installed_identity


class RestrictedGraphifyExtractor:
    """No host import, network, credentials, target imports, or unsafe fallback."""
    def __init__(self, *, deadline=None):
        self.deadline = deadline

    def extract(self, source, identity):
        if sys.version_info[:2] != (3,12) or sys.platform != 'linux' or not Path('/usr/bin/bwrap').is_file():
            raise GraphUnavailable('restricted_extractor_unavailable')
        if installed_identity() != identity['provider']:
            raise GraphUnavailable('provider_environment_drift')
        runtime = Path(sys.base_prefix).resolve()
        deps = Path(importlib.metadata.distribution('graphifyy').locate_file('')).resolve()
        worker = Path(__file__).with_name('graph_extract_worker.py')
        with tempfile.TemporaryDirectory(prefix='graphify-control-') as work:
            control = Path(work) / 'control.json'
            from core.repository_knowledge.graph_artifacts import PINS
            control.write_bytes(encode({'identity': identity, 'pins': PINS}))
            def cap(name, which, maximum):
                hard = resource.getrlimit(which)[1]
                selected = maximum if hard == resource.RLIM_INFINITY else min(hard, maximum)
                return f'--{name}={selected}:{selected}'
            argv = ['/usr/bin/prlimit', cap('as',resource.RLIMIT_AS,2147483648), cap('cpu',resource.RLIMIT_CPU,60),
                    cap('nofile',resource.RLIMIT_NOFILE,128), cap('fsize',resource.RLIMIT_FSIZE,67108864), '--core=0:0',
                    '/usr/bin/bwrap', '--unshare-all', '--unshare-user', '--die-with-parent', '--new-session',
                    '--uid', str(os.getuid()), '--gid', str(os.getgid()), '--cap-drop', 'ALL',
                    '--disable-userns', '--assert-userns-disabled', '--clearenv',
                    '--ro-bind', '/usr', '/usr', '--symlink', 'usr/bin', '/bin',
                    '--symlink', 'usr/lib', '/lib', '--symlink', 'usr/lib64', '/lib64',
                    '--ro-bind', str(runtime), '/runtime', '--ro-bind', str(deps), '/deps',
                    '--ro-bind', str(source), '/input', '--ro-bind', str(worker), '/worker.py',
                    '--ro-bind', str(control), '/control.json', '--proc', '/proc', '--remount-ro', '/proc',
                    '--dev', '/dev', '--size', '268435456', '--tmpfs', '/tmp', '--dir', '/tmp/home',
                    '--size', '67108864', '--tmpfs', '/output', '--remount-ro', '/', '--chdir', '/output']
            environment = {'HOME': '/tmp/home', 'XDG_CONFIG_HOME': '/tmp/home/config', 'XDG_CACHE_HOME': '/tmp/cache',
                'PATH': '/usr/bin', 'LANG': 'C.UTF-8', 'TMPDIR': '/tmp', 'GRAPHIFY_OUT': '/output/graphify-out',
                'QUAL_HOST_NETNS': str(Path('/proc/self/ns/net').readlink()), 'GRAPHIFY_MAX_WORKERS': '1',
                'OPENBLAS_NUM_THREADS': '1', 'OMP_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1', 'NUMEXPR_NUM_THREADS': '1'}
            for key, value in environment.items():
                argv += ['--setenv', key, value]
            argv += ['--', '/runtime/bin/python3.12', '-I', '-S', '-B', '/worker.py']
            started = time.monotonic()
            deadline = min(started + 120, self.deadline if self.deadline is not None else started + 120)
            if started >= deadline:
                raise GraphUnavailable('extraction_absolute_deadline')
            try:
                process = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True,
                                           env={'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8'})
            except OSError as exc:
                raise GraphUnavailable('restricted_extractor_launch_failed') from exc
            output, errors = bytearray(), bytearray()
            try:
                with selectors.DefaultSelector() as selector:
                    selector.register(process.stdout, selectors.EVENT_READ, output)
                    selector.register(process.stderr, selectors.EVENT_READ, errors)
                    while selector.get_map():
                        if time.monotonic() >= deadline:
                            raise GraphUnavailable('extraction_absolute_deadline')
                        for key, _ in selector.select(0.1):
                            block = os.read(key.fileobj.fileno(), 65536)
                            if not block:
                                selector.unregister(key.fileobj)
                                continue
                            key.data.extend(block)
                            if len(output) + len(errors) > 8_000_000:
                                raise GraphUnavailable('extraction_output_limit')
                process.wait(timeout=max(.01, deadline - time.monotonic()))
                if process.returncode:
                    raise GraphUnavailable('restricted_extraction_failed')
                result = json.loads(output)
                if not result.get('isolation_validated') or result.get('version') != '0.9.50':
                    raise GraphUnavailable('extraction_profile_invalid')
                if installed_identity() != identity['provider']:
                    raise GraphUnavailable('provider_environment_drift')
                self.last_receipt = {'version':result['version'], 'isolation_validated':True,
                                     'limits':result.get('limits',{}), 'elapsed_seconds':time.monotonic()-started}
                return result['raw']
            except (OSError, subprocess.TimeoutExpired, ValueError, KeyError) as exc:
                raise GraphUnavailable('extraction_unavailable:' + type(exc).__name__) from exc
            finally:
                if process.poll() is None:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait(timeout=5)
                process.stdout.close()
                process.stderr.close()
