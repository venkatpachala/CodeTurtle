"""Graph origin and source navigation over inert Git fixtures."""
import json

from core.input.impact import SnapshotImpactIndex
from core.repository_knowledge.snapshot_graph import LeadResult
from core.review.context_selection import retrieve_context_questions, pack_request_context, mark_request_delivery
from tests.test_context_questions import setup_case
from tests.test_snapshot_graphify import make_graph, RecordedExtractor, recorded


def test_multiple_lexical_matches_preserve_file_diversity(tmp_path):
    _, _, _, tools, _ = setup_case(tmp_path, extras={
        'consumer.py': 'from app import accept\ndef first():\n    return accept(1)\ndef second():\n    return accept(2)\n',
        'other.py': 'from app import accept\ndef third():\n    return accept(3)\n'})
    result = SnapshotImpactIndex(tools.provider, tools.snapshot).search('accept')
    assert {3, 5} <= {h['line'] for h in result['matches'] if h['path'] == 'consumer.py'}
    assert result['n'] <= 20
    assert any(h['path'] == 'other.py' for h in result['matches'][:3])


def test_graph_origin_survives_lexical_overlap_and_serialization(tmp_path, monkeypatch):
    monkeypatch.setattr('core.review.context_selection.conditional_fallback', lambda _: False)
    _, _, _, tools, questions = setup_case(tmp_path)
    class Graph:
        def query(self, *args, **kwargs):
            leads = [dict(path='client.py', line=3, source_path='client.py', source_symbol='submit',
                          target_path='app.py', target_symbol='accept', relation='calls',
                          artifact_id='fixture-artifact')]
            return LeadResult('partial', 'source_lead', 'fixture-artifact', json.dumps(leads))
    tools.impact.graph = Graph()
    rows = retrieve_context_questions(tools, questions[:1])
    row = rows[0]
    assert row['role_status'] == 'retrieved'
    assert {o['provider'] for o in row['source_provenance'][0]['origins']} == {'graph', 'lexical'}
    assert not row['evidence_lifecycle']['serialized_to']
    package = pack_request_context(dict(units=[], impact_context=rows), instruction='DATA', tools=tools, limit=10000)
    mark_request_delivery(tools, 'DATA\nPACKAGE\n'+json.dumps(package), 'semantic_discovery')
    assert row['evidence_lifecycle']['serialized_to'] == ['semantic_discovery']
    assert row['semantic_correctness'] == 'not_verified'


def test_warm_build_reuses_only_valid_pinned_artifact(make_graph):
    provider, snapshot, store, _ = make_graph()
    extractor = RecordedExtractor(recorded('01_direct', 'head'))
    warm = store.build(provider, snapshot, extractor=extractor, reuse=True)
    assert extractor.calls == 0
    assert warm.id == store.load(provider, snapshot).id
    store.path(provider, snapshot).write_text('corrupt')
    cold = store.build(provider, snapshot, extractor=extractor, reuse=True)
    assert extractor.calls == 1
    assert cold.id == warm.id


def test_graph_attribution_requires_matching_revision_artifact_and_definition():
    from core.review.context_selection import source_origins
    detail = dict(path='entry.py', line=11, source_symbol='entry',
                  target_path='handlers.py', target_symbol='record', target_first=5, target_last=8,
                  artifact_id='head')
    result = dict(artifact_id='head', matches=[
        dict(path='entry.py', line=11, relationships=[detail])])
    assert source_origins(result, 'handlers.py', 5, 8, 'callees')[0]['provider'] == 'graph'
    assert not source_origins(result, 'handlers.py', 10, 15, 'callees')
    assert not source_origins(result, 'entry.py', 1, 9, 'callers')
    assert not source_origins(result | {'artifact_id': 'base'}, 'entry.py', 9, 12, 'callers')


def test_guarded_import_and_command_dispatch_are_navigation_only():
    import ast

    from core.review.navigation import dispatch_hints, guarded_import_hints
    tree = ast.parse(
        'import subprocess\n'
        'import typing as t\n'
        'if t.TYPE_CHECKING:\n'
        '    from model import Entry\n'
        '    from other import Unused\n'
        'def run(callback, unknown, entry: Entry):\n'
        '    routes = {"create": callback}\n'
        '    routes["create"]()\n'
        '    routes[unknown]()\n'
        '    subprocess.run(["app", "create"])\n')
    imports = list(guarded_import_hints(tree, 'entry.py', {'Entry'}))
    assert imports == [dict(name='Entry', module='model', symbol='Entry', line=4,
                            guard_line=3, runtime_binding='unestablished')]
    leads = list(dispatch_hints(tree))
    assert [lead['line'] for lead in leads] == [8, 10]
    assert leads[0]['reference'] == 'callback'
    assert leads[1]['argv'] == ['app', 'create']
    assert all(lead['reachability'] == 'unresolved' for lead in leads)
