"""Explicit local-only Graphify extraction in the qualified Linux isolation profile."""
from __future__ import annotations

import importlib.metadata
import json
import math
import os
from pathlib import Path
import selectors
import resource
import signal
import subprocess
import sys
import tempfile
import time

from core.repository_knowledge.graph_artifacts import GraphUnavailable, VERSION, encode, installed_identity
from core.repository_knowledge.graph_diagnostics import note

OUTPUT_LIMIT = 8_000_000


class RestrictedGraphifyExtractor:
    """No host import, network, credentials, target imports, or unsafe fallback."""
    def __init__(self, *, deadline=None):
        self.deadline = deadline

    def extract(self, source, identity):
        self.last_receipt = {}
        note(substage='worker_setup', worker_launched=False, output_limit=OUTPUT_LIMIT)
        if self.deadline is not None and time.monotonic() >= self.deadline:
            raise GraphUnavailable('extraction_absolute_deadline')
        try:
            return self._extract(source, identity)
        except (OSError, importlib.metadata.PackageNotFoundError) as exc:
            raise GraphUnavailable('restricted_extractor_unavailable') from exc

    def _extract(self, source, identity):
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
            return self._run_worker(argv, identity)

    def _run_worker(self, argv, identity):
        started = time.monotonic()
        deadline = started + 120
        if self.deadline is not None:
            deadline = min(deadline, self.deadline)
        note(substage='worker_launch', worker_started=started, worker_deadline=deadline,
             worker_launched=False, output_limit=OUTPUT_LIMIT)
        if started >= deadline:
            raise GraphUnavailable('extraction_absolute_deadline')
        try:
            process = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True,
                                       env={'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8'})
        except OSError as exc:
            raise GraphUnavailable('restricted_extractor_launch_failed') from exc

        output = bytearray()
        stderr_bytes = 0
        try:
            note(substage='worker_execution', worker_launched=True,
                 launch_seconds=time.monotonic() - started)
            with selectors.DefaultSelector() as selector:
                selector.register(process.stdout, selectors.EVENT_READ)
                selector.register(process.stderr, selectors.EVENT_READ)
                while selector.get_map():
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise GraphUnavailable('extraction_absolute_deadline')
                    for key, _ in selector.select(min(.1, remaining)):
                        block = os.read(key.fileobj.fileno(), 65536)
                        if not block:
                            selector.unregister(key.fileobj)
                            continue
                        if not output and not stderr_bytes:
                            note(substage='output_collection')
                        if key.fileobj is process.stdout:
                            output.extend(block)
                        else:
                            stderr_bytes += len(block)
                        if len(output) + stderr_bytes > OUTPUT_LIMIT:
                            raise GraphUnavailable('extraction_output_limit')
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise GraphUnavailable('extraction_absolute_deadline')
            status = process.wait(timeout=remaining)
            if status < 0:
                raise GraphUnavailable('restricted_extraction_signalled')
            if status:
                # The isolated worker reserves these exits for validated checks.
                raise GraphUnavailable({81: 'provider_environment_drift', 82: 'snapshot_source_drift',
                                        83: 'extraction_profile_invalid'}.get(status, 'restricted_extraction_failed'))
        except subprocess.TimeoutExpired as exc:
            raise GraphUnavailable('extraction_absolute_deadline') from exc
        except OSError as exc:
            raise GraphUnavailable('restricted_extraction_failed') from exc
        finally:
            try:
                if process.poll() is None:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass  # Worker exited between poll and termination.
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        # Keep the primary failure. Cleanup is not a new extraction attempt.
                        note(worker_cleanup_timeout=True)
            finally:
                process.stdout.close()
                process.stderr.close()
                code = process.returncode
                note(worker_exit=code if code is not None and code >= 0 else None,
                     worker_signal=-code if code is not None and code < 0 else None,
                     output_bytes=len(output) + stderr_bytes, stderr_bytes=stderr_bytes,
                     worker_seconds=time.monotonic() - started)

        note(substage='output_decode')
        if time.monotonic() >= deadline:
            raise GraphUnavailable('extraction_validation_deadline')
        try:
            result = json.loads(output)
        except (ValueError, RecursionError) as exc:
            raise GraphUnavailable('extraction_output_invalid') from exc
        if not isinstance(result, dict):
            raise GraphUnavailable('extraction_output_invalid')
        if result.get('isolation_validated') is not True:
            raise GraphUnavailable('extraction_profile_invalid')
        if result.get('version') != VERSION:
            raise GraphUnavailable('provider_environment_drift')
        if not isinstance(result.get('raw'), dict):
            raise GraphUnavailable('extraction_output_invalid')
        # Never copy arbitrary worker metadata into diagnostics.
        cpu, rss = result.get('cpu_seconds'), result.get('peak_rss_kib')
        if type(cpu) is float and math.isfinite(cpu) and cpu >= 0 and type(rss) is int and 0 <= rss < 2**63:
            note(worker_cpu_seconds=cpu, worker_peak_rss_kib=rss)
        note(substage='environment_validation')
        if time.monotonic() >= deadline:
            raise GraphUnavailable('extraction_validation_deadline')
        if installed_identity() != identity['provider']:
            raise GraphUnavailable('provider_environment_drift')
        finished = time.monotonic()
        if finished >= deadline:
            raise GraphUnavailable('extraction_validation_deadline')
        limits = result.get('limits')
        safe_limits = {}
        if isinstance(limits, dict):
            for name in ('RLIMIT_AS', 'RLIMIT_CPU', 'RLIMIT_NPROC', 'RLIMIT_FSIZE'):
                pair = limits.get(name)
                if isinstance(pair, list) and len(pair) == 2 and all(type(n) is int and 0 <= n < 2**63 for n in pair):
                    safe_limits[name] = pair
        self.last_receipt = {'version': VERSION, 'isolation_validated': True, 'limits': safe_limits,
                             'elapsed_seconds': finished - started}
        note(worker_limits=safe_limits)
        return result['raw']
