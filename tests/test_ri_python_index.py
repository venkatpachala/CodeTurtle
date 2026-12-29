"""Source-only repository index controls on immutable fixture trees."""
import pytest

from core.review.evidence_transport import EvidenceView
from tests.test_context_questions import setup_case
from tests.test_input_snapshot import git
from tests.test_repository_exploration import ask, request


def _fixture(tmp_path, export='from .middle import alternate as published\n'):
    (tmp_path / 'pkg').mkdir()
    (tmp_path / 'pkg/middle').mkdir()
    sources = {
        'pkg/__init__.py': export,
        'pkg/middle/__init__.py': 'from app import configure as alternate\n',
        'other.py': 'def configure():\n    return 3\n',
        'client.py': 'from pkg import published as invoke\ndef use():\n    return invoke()\n',
    }
    return setup_case(tmp_path, 'def configure():\n    return 1\n',
                      'def configure():\n    return 2\n', sources)


def test_find_callers_recovers_an_alias_absent_from_lexical_results(tmp_path):
    provider, snapshot, _, tools, _ = _fixture(tmp_path)
    tools.evidence_view = EvidenceView(provider, snapshot)

    result = ask(tools, request('find_callers', 'app.py', 'configure'))
    assert result['resolution'] == 'explicit_import_call_site'
    assert result['observation']['path'] == 'client.py'
    assert 'from pkg import published as invoke' in result['observation']['text']
    relationship, = result['relationships']
    assert relationship['target_path'] == 'app.py'
    assert relationship['line'] == 3
    assert relationship['runtime_dispatch'] == 'unestablished'


def test_retained_syntax_recomputes_reexport_bindings_after_a_package_change(tmp_path):
    from core.repository_knowledge.python_index import SnapshotPythonIndex

    provider, old_snapshot, *_ = _fixture(tmp_path)
    (tmp_path / 'pkg/middle/__init__.py').write_text('from other import configure as alternate\n')
    git(tmp_path, 'commit', '-am', 'change the package export')
    snapshot = provider.resolve(old_snapshot.base_sha)
    index = SnapshotPythonIndex(provider, snapshot)

    base = index.read('client.py', 'base')
    head = index.read('client.py', 'head')
    assert base.syntax is head.syntax
    old, _ = index.resolve_import(base, 'invoke', None)
    new, _ = index.resolve_import(head, 'invoke', None)
    assert old.source.path == 'app.py'
    assert new.source.path == 'other.py'
    assert old.source.revision_sha == snapshot.revision('base')
    assert new.source.revision_sha == snapshot.revision('head')


@pytest.mark.parametrize('export', [
    'from pkg import published\n',
    'if condition:\n    from app import configure as published\n',
    'from app import configure as published\npublished = None\n',
    'from ..app import configure as published\n',
])
def test_unsupported_reexports_do_not_establish_a_call_site(tmp_path, export):
    provider, snapshot, _, tools, _ = _fixture(tmp_path, export)
    tools.evidence_view = EvidenceView(provider, snapshot)
    result = ask(tools, request('find_callers', 'app.py', 'configure'))
    assert result['status'] == 'unavailable'


@pytest.mark.parametrize('target', [
    'def configure():\n    return 2\nconfigure = replacement\n',
    'if condition:\n    def configure():\n        return 2\n',
])
def test_import_resolution_rejects_rebound_or_conditional_target(tmp_path, target):
    provider, snapshot, *_ = _fixture(tmp_path)
    (tmp_path / 'app.py').write_text(target)
    git(tmp_path, 'commit', '-am', 'make exported target ambiguous')
    newer = provider.resolve(snapshot.base_sha)
    from core.repository_knowledge.python_index import SnapshotPythonIndex

    index = SnapshotPythonIndex(provider, newer)
    assert index.resolve_import(index.read('client.py', 'head'), 'invoke', None) is None


def test_import_lookup_preserves_qualified_class_member(tmp_path):
    before = 'from support import Handler as Imported\nversion = 1\n'
    provider, snapshot, _, tools, _ = setup_case(tmp_path, before, before.replace('1', '2'), {
        'support.py': 'class Handler:\n    @staticmethod\n    def run():\n        return 3\n',
    })
    tools.evidence_view = EvidenceView(provider, snapshot)
    result = ask(tools, request('resolve_import', 'app.py', 'Imported.run'))
    assert result['observation']['path'] == 'support.py'
    assert result['identity']['symbol'] == 'Handler.run'
    assert result['runtime_dispatch'] == 'unestablished'


def test_repeated_call_sites_leave_room_for_another_operation(tmp_path):
    from core.repository_knowledge.python_index import SnapshotPythonIndex

    before = 'def configure():\n    return 1\n'
    provider, snapshot, _, _, _ = setup_case(tmp_path, before, before.replace('1', '2'), {
        'client.py': ('from app import configure as invoke\ndef frequent():\n'
                      + '    invoke()\n' * 8 + 'def separate():\n    return invoke()\n'),
    })
    index = SnapshotPythonIndex(provider, snapshot)
    references, omitted = index.callers('app.py', 'configure', 'head', None)
    assert [ref.scope for ref in references] == ['frequent', 'separate']
    assert not omitted


def test_directional_context_uses_native_alias_fallback(tmp_path):
    from core.review.context_selection import retrieve_context_questions

    provider, snapshot, bundle, tools, questions = _fixture(tmp_path)
    tools.evidence_view = EvidenceView(provider, snapshot)
    first = next(q for q in questions if q.side == 'head' and q.relation == 'callers')
    row, = retrieve_context_questions(tools, [first])
    assert row['role_status'] == 'retrieved'
    assert row['observations'][0]['path'] == 'client.py'
    assert row['source_provenance'][0]['origins'] == [
        {'provider': 'native_python', 'semantic_status': 'navigation_lead'},
    ]


@pytest.mark.parametrize('shadow', ['other.abi.so', 'other.pyd', 'other.pyc', 'other'])
def test_verification_requires_unambiguous_module_in_full_inventory(tmp_path, shadow):
    from core.repository_knowledge.python_index import SnapshotPythonIndex

    provider, snapshot, *_ = _fixture(tmp_path)
    index = SnapshotPythonIndex(provider, snapshot)
    assert index.unique_source_module('other.py', 'head')

    (tmp_path / shadow).write_text('tracked import collision, never executed\n')
    git(tmp_path, 'add', shadow)
    git(tmp_path, 'commit', '-m', 'add import collision')
    newer = provider.resolve(snapshot.base_sha)
    index = SnapshotPythonIndex(provider, newer)
    assert index.unique_source_module('other.py', 'base')
    assert not index.unique_source_module('other.py', 'head')


@pytest.mark.parametrize('shadowed', [False, True])
def test_callback_reference_recovers_nested_registration_without_asserting_execution(tmp_path, shadowed):
    before = 'def configure():\n    return 1\n'
    parameter = 'invoke' if shadowed else ''
    provider, snapshot, _, tools, _ = setup_case(tmp_path, before, before.replace('1', '2'), {
        'client.py': ('from app import configure as invoke\n'
                      f'def register_hook({parameter}):\n    return register(wrapper(callback=invoke))\n'),
    })
    tools.evidence_view = EvidenceView(provider, snapshot)
    result = ask(tools, request('find_references', 'app.py', 'configure'))
    if shadowed:
        assert result['status'] == 'unavailable'
    else:
        assert result['observation']['path'] == 'client.py'
        assert result['observation']['revision_sha'] == snapshot.head_sha
        location, = result['locations']
        assert location['kind'] == 'callback_reference'
        assert location['line'] == 3
        assert result['runtime_dispatch'] == 'unestablished'
