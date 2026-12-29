"""RI-10F exercises bounded value queries against inert, revision-bound files."""
import pytest

from core.review.evidence_transport import EvidenceView
from tests.test_context_questions import setup_case
from tests.test_repository_exploration import ask, request


def lookup(tmp_path, before, after, *, anchor, extras=None, side='head', symbol='Rule.__init__'):
    provider, snapshot, _, tools, _ = setup_case(tmp_path, before, after, extras or {})
    tools.evidence_view = EvidenceView(provider, snapshot)
    text = after if side == 'head' else before
    line, = [i for i, row in enumerate(text.splitlines(), 1) if anchor in row]
    result = ask(tools, request('find_value_consumers', 'app.py', symbol, side, line=line))
    if result['status'] == 'captured':
        assert result['observation']['revision_sha'] == snapshot.revision(side)
        assert result['authority'] == 'context_only'
        assert result['runtime_dispatch'] == 'unestablished'
    return result


OLD = '''class Rule:
    def __init__(self, value, explicit):
        if value is None:
            value = True
        self.enabled = value
    def register(self, registry):
        registry.add(self, active=self.enabled)
'''
NEW = OLD.replace('if value is None:\n            value = True',
                  'if not explicit:\n            if value is None:\n                value = True')


@pytest.mark.parametrize('side', ['base', 'head'])
def test_unchanged_assignment_links_changed_initializer_to_registration(tmp_path, side):
    result = lookup(tmp_path, OLD, NEW, anchor='self.enabled =', side=side)
    assert result['relationship']['symbol'] == 'Rule.register'
    assert result['relationship']['use'] == 'receiver_and_value_forwarded'
    assert result['relationship']['seed']['via_line'] == (6 if side == 'head' else 5)
    assert 'registry.add' in result['observation']['text']


def test_changed_guard_controls_unchanged_assignment(tmp_path):
    before = OLD.replace('value = True\n        self.enabled = value', 'self.enabled = True')
    result = lookup(tmp_path, before, before.replace('if value', 'if not explicit and value'),
                    anchor='self.enabled =')
    assert result['relationship']['seed']['name'] == 'enabled'


def test_unchanged_projection_reaches_cross_file_validation(tmp_path):
    before = 'from checks import validate as register\n' + OLD.replace(
        'registry.add(self, active=self.enabled)', 'return register(active=self.enabled)')
    after = before.replace('if value is None', 'if value is None and not explicit')
    validator = 'def validate(active):\n    if active is None:\n        raise KeyError()\n    return active\n'
    result = lookup(tmp_path, before, after, anchor='self.enabled =', extras={'checks.py': validator})
    assert result['observation']['path'] == 'checks.py'
    assert [edge['kind'] for edge in result['relationship']['path']] == [
        'receiver_attribute_read', 'argument_binding', 'validation_guard']
    assert 'raise KeyError' in result['observation']['text']


def test_multiple_changed_origins_are_candidates_only(tmp_path):
    before = OLD.replace('value = True', 'value = True\n        else:\n            value = False')
    after = before.replace('if value is None', 'if value is None and not explicit')
    result = lookup(tmp_path, before, after, anchor='self.enabled =')
    assert result['error'] == 'ambiguous_or_missing_changed_anchor'
    assert [candidate['anchor'] for candidate in result['candidate_anchors']] == [4, 6]
    assert 'observation' not in result


@pytest.mark.parametrize('extra', [
    'value = 10', 'self = other', 'def nested():\n            value = 0',
])
def test_nearby_assignments_do_not_establish_flow(tmp_path, extra):
    before = OLD.replace('self.enabled = value', extra + '\n        self.enabled = value')
    if 'nested' in extra:
        before = before.replace('self.enabled = value', 'self.enabled = external')
    result = lookup(tmp_path, before, before.replace('value = True', 'value = False'),
                    anchor='self.enabled =')
    assert result['status'] == 'unavailable'


def test_anchor_cannot_jump_to_other_operation(tmp_path):
    result = lookup(tmp_path, OLD, NEW, anchor='registry.add')
    assert result['status'] == 'unavailable'


def test_inherited_symbol_is_a_lead_only(tmp_path):
    text = 'from rules import Base as Root\nclass Local(Root):\n    pass\n'
    provider, snapshot, _, tools, _ = setup_case(tmp_path, text, text + '# update\n',
        {'rules.py': 'class Base:\n    def policy(self):\n        return 10\n'})
    tools.evidence_view = EvidenceView(provider, snapshot)
    result = ask(tools, request('find_symbol', 'app.py', 'Local.policy'))
    assert result['observation']['path'] == 'rules.py'
    assert result['runtime_dispatch'] == 'unestablished'
    assert result['resolution'] == 'single_parent_declaration_lead'


@pytest.mark.parametrize('body', ['policy = descriptor()', 'def __getattribute__(self, key): return 0'])
def test_dynamic_resolution_does_not_bind_a_parent(tmp_path, body):
    text = f'class Base:\n    def policy(self): return 10\nclass Local(Base):\n    {body}\n'
    provider, snapshot, _, tools, _ = setup_case(tmp_path, text, text + '# update\n', {})
    tools.evidence_view = EvidenceView(provider, snapshot)
    result = ask(tools, request('find_symbol', 'app.py', 'Local.policy'))
    assert result.get('resolution') != 'single_parent_declaration_lead'


def test_alias_patch_prevents_parent_navigation(tmp_path):
    text = 'from rules import Base as Root\nRoot.policy = patch\nclass Local(Root): pass\n'
    provider, snapshot, _, tools, _ = setup_case(tmp_path, text, text + '# update\n',
        {'rules.py': 'class Base:\n    def policy(self): return 10\n'})
    tools.evidence_view = EvidenceView(provider, snapshot)
    result = ask(tools, request('find_symbol', 'app.py', 'Local.policy'))
    assert result.get('resolution') != 'single_parent_declaration_lead'


def test_tuple_overwrite_breaks_changed_local_link(tmp_path):
    before = OLD.replace('self.enabled = value', 'value, other = pair\n        self.enabled = value')
    assert lookup(tmp_path, before, before.replace('True', 'False'),
                  anchor='self.enabled =')['status'] == 'unavailable'


def test_declaration_page_and_continuation_preserve_anchor(tmp_path):
    text = 'def send(\n' + ''.join(f'    a{i},\n' for i in range(32)) + '):\n'
    text += ''.join(f'    value = {i}\n' for i in range(108))
    provider, snapshot, _, tools, _ = setup_case(tmp_path, text, text + '# update\n', {})
    tools.evidence_view = EvidenceView(provider, snapshot)
    page = ask(tools, request('find_symbol', 'app.py', 'send'))
    assert page['observation']['text'].endswith('):') and not page['complete_operation']
    line = page['continuation']['line']
    assert line == 35
    second = ask(tools, request('read_source', 'app.py', '', line=line))['observation']
    assert second['start_line'] <= line <= second['end_line']
