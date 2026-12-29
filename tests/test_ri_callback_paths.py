"""Directional source navigation, never dispatch or behavioral proof."""
import pytest

from core.review.evidence_transport import EvidenceView
from tests.test_context_questions import setup_case
from tests.test_repository_exploration import ask, request


@pytest.mark.parametrize('body, kind', [
    ('hook = action\n    [register(hook) for hook in others]', None),
    ('hook = action\n    register(hook)', 'stored_callback_reference'),
    ('def nested():\n        return action(value)\n    register(nested)', 'nested_call_reference'),
    ('routes = {"start": action}\n    routes["start"]()', 'literal_dispatch_reference'),
    ('register([action])', 'callback_collection_reference'),
    ('hook = action\n    hook = other\n    register(hook)', None),
    ('def nested(action):\n        return action(value)\n    register(nested)', None),
    ('routes = {"start": action, "start": other}\n    routes["start"]()', None),
])
def test_callable_paths(tmp_path, body, kind):
    before = 'def run(value): return 1\n'
    client = 'from app import run as action\ndef install(value):\n    ' + body + '\n'
    provider, snapshot, _, tools, _ = setup_case(
        tmp_path, before, before.replace('1', '2'), {'client.py': client})
    tools.evidence_view = EvidenceView(provider, snapshot)
    result = ask(tools, request('find_references', 'app.py', 'run'))
    if kind is None:
        assert result['status'] == 'unavailable'
    else:
        assert result['locations'][0]['kind'] == kind
        assert result['runtime_dispatch'] == 'unestablished'
        assert body in result['observation']['text']


@pytest.mark.parametrize('argv, match', [
    (['python', '-m', 'app', 'pack'], True),
    (['python3', 'app.py', 'pack'], True),
    (['python', '-m', 'other', 'pack'], False),
    (['pack'], False),
])
def test_command_requires_registration_and_module_anchor(tmp_path, argv, match):
    before = '@cli.command("pack")\ndef build(): return 1\n'
    client = f'import subprocess\ndef launch():\n    subprocess.run({argv!r})\n'
    provider, snapshot, _, tools, _ = setup_case(
        tmp_path, before, before.replace('1', '2'), {'client.py': client})
    tools.evidence_view = EvidenceView(provider, snapshot)
    result = ask(tools, request('find_references', 'app.py', 'build'))
    if match:
        assert result['resolution'] == 'possible_command_dispatch'
        assert result['runtime_dispatch'] == 'unestablished'
        assert 'subprocess.run' in result['observation']['text']
    else:
        assert result['status'] == 'unavailable'


@pytest.mark.parametrize('body, kind', [
    ('hooks = []\n    hooks.append(action)\n    return hooks[0](value)', 'registration_with_possible_dispatch'),
    ('hooks = []\n    hooks.append(action)\n    hooks.clear()\n    return hooks[0](value)', 'callback_reference'),
    ('hook = partial(action, value)\n    register(hook)', 'partial_application_reference'),
    ('partial = other\n    return partial(action, value)', 'callback_reference'),
])
def test_registration_is_distinct_from_execution(tmp_path, body, kind):
    before = 'def run(value): return 1\n'
    client = 'from app import run as action\nfrom functools import partial\ndef install(value):\n    ' + body + '\n'
    provider, snapshot, _, tools, _ = setup_case(
        tmp_path, before, before.replace('1', '2'), {'client.py': client})
    tools.evidence_view = EvidenceView(provider, snapshot)
    result = ask(tools, request('find_references', 'app.py', 'run'))
    assert result['locations'][0]['kind'] == kind
    assert result['runtime_dispatch'] == 'unestablished'
    assert body in result['observation']['text']


def test_partial_applications_leave_capacity_for_distinct_locations(tmp_path):
    before = 'def run(value): return 1\n'
    client = 'from app import run as action\nfrom functools import partial\n' + ''.join(
        f'def prepare{i}(): return partial(action, {i})\n' for i in range(6))
    provider, snapshot, _, tools, _ = setup_case(
        tmp_path, before, before.replace('1', '2'), {'client.py': client})
    tools.evidence_view = EvidenceView(provider, snapshot)
    result = ask(tools, request('find_references', 'app.py', 'run'))
    assert {row['scope'] for row in result['locations']} == {f'prepare{i}' for i in range(6)}
