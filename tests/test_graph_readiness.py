"""Graph admission is independent of a model's assessment."""
from types import SimpleNamespace
import os
import time

import pytest

from core.repository_knowledge.graph_artifacts import (
    EphemeralGraphStore, GraphUnavailable, SnapshotGraphStore,
)
from core.runtime.review_runtime import ReviewRuntime
from core.output.publication import render_review_report
from tests.test_snapshot_graphify import make_graph, IDENTITY, RecordedExtractor, recorded


def test_store_honors_orchestrator_deadline(monkeypatch):
    deadline = time.monotonic() + 7
    monkeypatch.setattr('core.repository_knowledge.graph_artifacts.installed_identity', lambda: IDENTITY)
    monkeypatch.setattr(SnapshotGraphStore, 'build', lambda *a, **kw: kw['deadline'])
    assert EphemeralGraphStore().load(None, None, 'base', deadline=deadline) == deadline


@pytest.mark.parametrize('bad', [('head',), ('base',), ('base', 'head')])
def test_required_graph_denies_before_discovery(make_graph, monkeypatch, bad):
    from config import settings
    p, s, store, _ = make_graph()
    monkeypatch.setattr(settings, 'graphify_snapshot_artifact_dir', str(store.root))
    monkeypatch.setattr('core.repository_knowledge.graph_artifacts.installed_identity', lambda: IDENTITY)
    original = SnapshotGraphStore.load
    def fault(self, provider, snapshot, side, **kw):
        if side in bad:
            raise GraphUnavailable('extraction_absolute_deadline')
        return original(self, provider, snapshot, side, **kw)
    monkeypatch.setattr(SnapshotGraphStore, 'load', fault)
    ctx = SimpleNamespace(review_snapshot=s, input_provider=p, files_changed=['pkg/api.py'],
                          full_diff=p.diff(s), pr_base_sha=s.base_sha, pr_head_sha=s.head_sha)
    from core.agent.bundle_agent import BundleAgent
    runtime = ReviewRuntime(agent=BundleAgent(discovery_protocol='semantic'))
    monkeypatch.setattr(runtime.agent, '_complete', lambda *a, **kw: pytest.fail('model reached'))
    result = runtime.run(ctx, require_graph=True)
    receipt = result.provenance['repository_readiness']
    assert receipt['status'] == 'GRAPH_TREATMENT_UNAVAILABLE'
    assert result.target.diff_sha256 == s.diff_sha256
    assert result.health.status == 'failed' and not result.approval_eligible
    assert result.provenance['budget']['calls'] == 0 and not result.findings
    report = render_review_report(result)
    assert 'Not performed' in report and 'BUDGET_EXHAUSTED' not in report
    for side in bad:
        assert side.upper() in report and 'GRAPH_EXTRACTION_TIMEOUT' in report


@pytest.mark.parametrize('workers', [1, 2])
def test_readiness_warm(make_graph, workers):
    p, s, store, graph = make_graph()
    graph.prepare(time.monotonic()+10, workers=workers)
    for side in ('base','head'):
        record = graph.availability[side]
        assert record['diagnostic']['cache_status'] == 'hit'
        assert record['artifact_id'] == store.load(p, s, side).id
        assert graph._index(side)[0].id == record['artifact_id']


def test_cache_symlink_and_untrusted_root(make_graph, tmp_path):
    p, s, store, _ = make_graph()
    link = tmp_path/'alias'
    link.symlink_to(store.root)
    with pytest.raises(GraphUnavailable):
        SnapshotGraphStore(link, identity=IDENTITY).load(p, s)
    store.root.chmod(0o777)
    with pytest.raises(GraphUnavailable):
        store.load(p, s)


def test_interrupted_publication_and_lock(make_graph, monkeypatch):
    import fcntl
    p, s, store, _ = make_graph()
    dest = store.path(p,s)
    original = dest.read_bytes()
    def build():
        store.build(p, s, extractor=RecordedExtractor(recorded('01_direct','head')))
    with dest.with_suffix('.lock').open('rb') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with pytest.raises(GraphUnavailable, match='artifact_build_busy'):
            build()
    def interrupt(*args):
        raise OSError('private message')
    monkeypatch.setattr(os,'replace',interrupt)
    with pytest.raises((GraphUnavailable,OSError)):
        build()
    assert dest.read_bytes() == original and not list(store.root.glob('*.tmp'))


@pytest.mark.parametrize('field,value', [('quarantine', None), ('quarantine', {'records':None}),
                                          ('ambiguous_node_ids', [None]), ('failed_sources', 1)])
def test_malformed_metadata_degrades_even_with_matching_digest(make_graph, field, value):
    import json
    from core.repository_knowledge.graph_artifacts import digest
    p, s, store, graph = make_graph()
    dest = store.path(p, s)
    envelope = json.loads(dest.read_bytes())
    envelope['raw'][field] = value
    envelope['output_hash'] = digest(envelope['raw'])
    dest.write_text(json.dumps(envelope))
    graph.prepare(time.monotonic()+10)
    assert graph.availability['head']['code'] == 'GRAPH_ARTIFACT_INVALID'


def test_writable_artifact_and_lock_rejected(make_graph):
    p, s, store, _ = make_graph()
    path = store.path(p, s)
    path.chmod(0o666)
    with pytest.raises(GraphUnavailable):
        store.load(p, s)
    path.with_suffix('.lock').chmod(0o666)
    with pytest.raises(GraphUnavailable):
        store.build(p, s, reuse=True, extractor=RecordedExtractor(recorded('01_direct','head')))


def test_git_inventory_observes_remaining_deadline(make_graph, monkeypatch):
    from core.input.snapshot import source_deadline
    from subprocess import CompletedProcess
    p, s, _, _ = make_graph()
    def run(command, **kw):
        assert 0 < kw['timeout'] <= 1
        return CompletedProcess(command, 0)
    monkeypatch.setattr('subprocess.run', run)
    with source_deadline(time.monotonic()+1):
        p._git('ls-tree', limit=1024)


def test_projection_expiry_stays_visible(make_graph, monkeypatch):
    p, s, store, graph = make_graph()
    def fail(*a, **kw):
        from core.repository_knowledge.graph_diagnostics import note
        note(substage='projection')
        raise GraphUnavailable('retrieval_deadline')
    monkeypatch.setattr(store, '_projection', fail)
    graph.prepare(time.monotonic()+5)
    assert all(r['code']=='GRAPH_PROJECTION_TIMEOUT' for r in graph.availability.values())


def test_cache_inside_reviewed_target_is_never_trusted(make_graph):
    p, s, _, _ = make_graph()
    store = SnapshotGraphStore(p.root / 'graphs', identity=IDENTITY)
    with pytest.raises(GraphUnavailable, match='invalid_cache_root'):
        store.build(p, s, extractor=RecordedExtractor(recorded('01_direct','head')))
    assert not store.root.exists()


def test_strict_failure_uses_comparison_tree_and_review_diff(make_graph, monkeypatch, tmp_path):
    from config import settings
    p, s, _, _ = make_graph()
    merged = s.model_copy(update={'comparison_base_sha': s.base_sha, 'base_sha': s.head_sha})
    monkeypatch.setattr(settings, 'graphify_snapshot_artifact_dir', str(tmp_path/'missing'))
    monkeypatch.setattr(settings, 'graphify_refresh_cache', False)
    ctx = SimpleNamespace(review_snapshot=merged, input_provider=p, files_changed=['pkg/api.py'],
                          full_diff=p.diff(s), pr_base_sha=merged.base_sha, pr_head_sha=merged.head_sha)
    result = ReviewRuntime().run(ctx, require_graph=True)
    assert result.target.comparison_base_sha == s.base_sha
    assert result.target.diff_sha256 == s.diff_sha256
    assert result.provenance['input_snapshot']['comparison_base_sha'] == s.base_sha
    assert s.base_sha in render_review_report(result)
