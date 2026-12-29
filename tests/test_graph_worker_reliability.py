"""Deterministic transport failures without executing a provider or target."""
import json
import os
from types import SimpleNamespace

import pytest

from core.repository_knowledge import graph_extract as ge
from core.repository_knowledge.graph_artifacts import GraphUnavailable


class Worker:
    """Pipe EOF, data and exit can be controlled independently."""
    def __init__(self, payload=b'', status=0, err=b''):
        self.returncode = status
        self.pid = -1  # Never signal a real process in tests.
        self.stdout = self.pipe(payload)
        self.stderr = self.pipe(err)

    @staticmethod
    def pipe(data):
        read, write = os.pipe()
        with os.fdopen(write, 'wb') as output:
            output.write(data)
        return os.fdopen(read, 'rb')

    def poll(self):
        return self.returncode

    def wait(self, timeout):
        if self.returncode is None:
            raise ge.subprocess.TimeoutExpired('private path', timeout)
        return self.returncode


@pytest.fixture
def harness(monkeypatch):
    events = {}
    clock = [101.0]
    monkeypatch.setattr(ge, 'note', lambda **fields: events.update(fields))
    monkeypatch.setattr(ge, 'time', SimpleNamespace(monotonic=lambda: clock[0]))
    monkeypatch.setattr(ge, 'installed_identity', lambda: {})
    monkeypatch.setattr(ge.os, 'killpg', lambda *a: pytest.fail('unexpected process kill'))

    def run(factory, deadline=107.0):
        monkeypatch.setattr(ge, 'subprocess', SimpleNamespace(Popen=factory, PIPE=-1, TimeoutExpired=ge.subprocess.TimeoutExpired))
        return ge.RestrictedGraphifyExtractor(deadline=deadline)._run_worker([], {'provider': {}})

    return run, events, clock


@pytest.mark.parametrize('status,body,reason', [
    (1, b'', 'restricted_extraction_failed'),
    (-9, b'', 'restricted_extraction_signalled'),
    (81, b'', 'provider_environment_drift'),
    (82, b'', 'snapshot_source_drift'),
    (83, b'', 'extraction_profile_invalid'),
    (0, b'private: bad JSON', 'extraction_output_invalid'),
    (0, b'[]', 'extraction_output_invalid'),
    (0, b'{"isolation_validated":1}', 'extraction_profile_invalid'),
    (0, b'{"isolation_validated":true,"version":"other","raw":{}}', 'provider_environment_drift'),
])
def test_preserve_worker_cause_without_exposing_outputs(harness, status, body, reason):
    run, events, _ = harness
    with pytest.raises(GraphUnavailable, match=f'^{reason}$'):
        run(lambda *a, **kw: Worker(body, status, err=b'private'))
    assert events['worker_launched']
    assert events['worker_exit'] == (status if status >= 0 else None)
    assert events['worker_signal'] == (-status if status < 0 else None)
    assert events['output_bytes'] == len(body) + len(b'private')
    assert 'private' not in repr(events)


def test_launch_failure_keeps_cause(harness):
    run, events, _ = harness

    def fail(*a, **kw):
        raise OSError('private')

    with pytest.raises(GraphUnavailable, match='^restricted_extractor_launch_failed$') as caught:
        run(fail)
    assert isinstance(caught.value.__cause__, OSError)
    assert not events['worker_launched'] and 'private' not in repr(events)


def test_oversized_combined_streams(harness, monkeypatch):
    run, events, _ = harness
    monkeypatch.setattr(ge, 'OUTPUT_LIMIT', 5)
    with pytest.raises(GraphUnavailable, match='^extraction_output_limit$'):
        run(lambda *a, **kw: Worker(b'abc', err=b'def'))
    assert events['output_limit'] == 5 and events['output_bytes'] == 6


def test_absolute_deadline_covers_worker_startup(harness):
    run, events, clock = harness

    def slow_start(*a, **kw):
        clock[0] += 6
        return Worker()

    with pytest.raises(GraphUnavailable, match='^extraction_absolute_deadline$'):
        run(slow_start)
    assert events['worker_deadline'] == 107.0
    assert events['worker_seconds'] == 6


def test_deadline_before_launch(harness):
    run, events, _ = harness
    with pytest.raises(GraphUnavailable, match='^extraction_absolute_deadline$'):
        run(lambda *a, **kw: pytest.fail('launched'), deadline=101.0)
    assert not events['worker_launched']


def test_worker_wait_timeout_reaps_group(harness, monkeypatch):
    run, events, _ = harness
    worker = Worker(status=None)
    monkeypatch.setattr(ge.os, 'killpg', lambda pid, sig: setattr(worker, 'returncode', -sig))
    with pytest.raises(GraphUnavailable, match='^extraction_absolute_deadline$') as caught:
        run(lambda *a, **kw: worker)
    assert isinstance(caught.value.__cause__, ge.subprocess.TimeoutExpired)
    assert events['worker_signal'] == 9
    assert worker.stdout.closed and worker.stderr.closed


def test_success_keeps_sanitized_telemetry_only(harness):
    run, events, _ = harness
    payload = json.dumps(dict(isolation_validated=True, version='0.9.50', raw={'nodes': [], 'edges': []},
                              cpu_seconds=1.23, peak_rss_kib=1024, limits={'untrusted': 'private'})).encode()
    assert run(lambda *a, **kw: Worker(payload)) == {'nodes': [], 'edges': []}
    assert events['worker_cpu_seconds'] == 1.23
    assert events['worker_peak_rss_kib'] == 1024
    assert 'private' not in repr(events)


def test_validation_rechecks_deadline_before_accepting_graph(harness, monkeypatch):
    run, events, clock = harness
    payload = json.dumps(dict(isolation_validated=True, version='0.9.50', raw={})).encode()

    def slow_identity():
        clock[0] += 7
        return {}

    monkeypatch.setattr(ge, 'installed_identity', slow_identity)
    with pytest.raises(GraphUnavailable, match='^extraction_validation_deadline$'):
        run(lambda *a, **kw: Worker(payload))
    assert events['substage'] == 'environment_validation'
