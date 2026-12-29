"""Directional repository flow navigation through the canonical source tool."""
import pytest

from core.review.evidence_transport import EvidenceView
from tests.test_context_questions import setup_case
from tests.test_repository_exploration import ask, request

CONSUMER = 'def apply(operand):\n    return operand + 2\n'


@pytest.mark.parametrize('side', ['base', 'head'])
def test_constructor_attribute_flows_into_an_imported_consumer(tmp_path, side):
    before = ('from arithmetic import apply as consume\n'
              'class Config:\n'
              '    def __init__(self):\n'
              '        self.timeout = 2\n'
              '    def read(self):\n'
              '        value = self.timeout\n'
              '        return consume(value)\n')
    after = before.replace('self.timeout = 2', 'self.timeout = None')
    provider, snapshot, _, tools, _ = setup_case(tmp_path, before, after, {'arithmetic.py': CONSUMER})
    tools.evidence_view = EvidenceView(provider, snapshot)
    result = ask(tools, request('find_value_consumers', 'app.py', 'Config.__init__', side, line=4))
    assert result['observation']['path'] == 'arithmetic.py'
    assert result['observation']['revision_sha'] == snapshot.revision(side)
    assert [edge['kind'] for edge in result['relationship']['path']] == [
        'receiver_attribute_read', 'argument_binding', 'return_use']
    assert result['relationship']['runtime_dispatch'] == 'unestablished'


def test_return_flows_through_an_unchanged_caller_and_keyword_binding(tmp_path):
    old = 'def initial():\n    return 2\n'
    new = 'def initial():\n    return None\n'
    provider, snapshot, _, tools, _ = setup_case(tmp_path, old, new, {
        'client.py': ('from app import initial as start\nfrom arithmetic import apply\n'
                      'def use():\n    value = start()\n    alias = value\n    return apply(operand=alias)\n'),
        'arithmetic.py': CONSUMER,
    })
    tools.evidence_view = EvidenceView(provider, snapshot)
    result = ask(tools, request('find_value_consumers', 'app.py', 'initial', line=2))
    assert result['observation']['path'] == 'arithmetic.py'
    first, second, last = result['relationship']['path']
    assert first['kind'] == 'return_to_call_site'
    assert first['destination']['path'] == 'client.py'
    assert second['parameters'] == ['operand']
    assert last['kind'] == 'return_use'


@pytest.mark.parametrize('rebind', ['    alias = 8\n', '    if condition:\n        alias = 8\n'])
def test_rebound_caller_value_does_not_produce_a_downstream_argument_path(tmp_path, rebind):
    old = ('from arithmetic import apply\ndef initial():\n    alias = 2\n'
           + rebind + '    return apply(alias)\n')
    new = old.replace('alias = 2', 'alias = 3')
    provider, snapshot, _, tools, _ = setup_case(tmp_path, old, new, {'arithmetic.py': CONSUMER})
    tools.evidence_view = EvidenceView(provider, snapshot)
    result = ask(tools, request('find_value_consumers', 'app.py', 'initial', line=3))
    assert result['status'] == 'unavailable'


def test_return_seed_does_not_mark_a_different_statement_on_the_same_line(tmp_path):
    old = 'def initial():\n    return 2\n'
    new = 'def initial():\n    return None\n'
    provider, snapshot, _, tools, _ = setup_case(tmp_path, old, new, {
        'client.py': ('from app import initial as start\nfrom arithmetic import apply\n'
                      'def use():\n    value = start(); unrelated = 99\n    return apply(unrelated)\n'),
        'arithmetic.py': CONSUMER,
    })
    tools.evidence_view = EvidenceView(provider, snapshot)
    result = ask(tools, request('find_value_consumers', 'app.py', 'initial', line=2))
    assert result['observation']['path'] == 'client.py'
    assert [edge['kind'] for edge in result['relationship']['path']] == ['return_to_call_site']


def test_directional_impact_identifies_parameter_and_attribute_changes(tmp_path):
    before = ('class Settings:\n    def apply(self, value=2):\n'
              '        self.limit = value\n        if value > 0:\n            return self.limit\n')
    after = before.replace('value=2', 'value=3').replace('self.limit = value', 'self.limit = value + 1')
    provider, snapshot, _, tools, _ = setup_case(tmp_path, before, after, {})
    tools.evidence_view = EvidenceView(provider, snapshot)
    result = ask(tools, request('compare_signatures', 'app.py', 'Settings.apply'))
    change = result['change_impact']
    assert change['signature_delta']['changed_defaults'] == ['value']
    assert [row['kind'] for row in change['changes']['base']] == ['attribute_write']
    assert [row['kind'] for row in change['changes']['head']] == ['attribute_write']
    assert result['other_identity']['revision'] == snapshot.revision('base')


def test_added_operation_has_no_invented_base_binding(tmp_path):
    provider, snapshot, _, tools, _ = setup_case(tmp_path, 'def existing():\n    return 0\n',
        'def existing():\n    return 0\n\ndef added(value):\n    return value\n', {})
    tools.evidence_view = EvidenceView(provider, snapshot)
    result = ask(tools, request('compare_signatures', 'app.py', 'added'))
    assert result['change_impact']['status'] == 'added'
    assert 'other_identity' not in result


def test_index_returns_scoped_sites_for_parameter_and_uses(tmp_path):
    before = 'def read(value):\n    result = value\n    return result\n'
    provider, snapshot, _, tools, _ = setup_case(tmp_path, before, before.replace('return result', 'return result + 1'), {})
    tools.evidence_view = EvidenceView(provider, snapshot)
    result = ask(tools, request('find_symbol', 'app.py', 'read.value'))
    assert result['resolution'] == 'lexical_scope_sites'
    assert [(ref['kind'], ref['line']) for ref in result['locations']] == [('parameter', 1), ('reference', 2)]


@pytest.mark.parametrize('unreachable', ['origin', 'caller'])
def test_unreachable_return_and_caller_sites_are_omitted(tmp_path, unreachable):
    before = 'def initial():\n    return 2\n'
    caller = 'from app import initial as start\ndef use():\n    return start()\n'
    if unreachable == 'origin':
        before = before.replace('    return 2', '    return 0\n    return 2')
    else:
        caller = caller.replace('    return start()', '    return 0\n    return start()')
    after = before.replace('return 2', 'return 3')
    provider, snapshot, _, tools, _ = setup_case(tmp_path, before, after, {'client.py': caller})
    tools.evidence_view = EvidenceView(provider, snapshot)
    result = ask(tools, request('find_value_consumers', 'app.py', 'initial', line=len(after.splitlines())))
    assert result['status'] == 'unavailable'


def test_reverse_trace_reaches_pinned_return_through_local_aliases(tmp_path):
    before = ('from arithmetic import apply\ndef read():\n    value = apply(2)\n'
              '    alias = value\n    return alias\n')
    provider, snapshot, _, tools, _ = setup_case(tmp_path, before, before.replace('apply(2)', 'apply(3)'),
                                                 {'arithmetic.py': CONSUMER})
    tools.evidence_view = EvidenceView(provider, snapshot)
    result = ask(tools, request('trace_value_origin', 'app.py', 'read.alias', line=5))
    assert result['observation']['path'] == 'arithmetic.py'
    assert result['observation']['revision_sha'] == snapshot.head_sha
    assert [edge['kind'] for edge in result['relationship']['path']] == [
        'local_definition', 'local_definition', 'return_to_call_site',
    ]


def test_impact_marks_swapped_return_values_as_unclassified_change(tmp_path):
    before = 'def read(flag):\n    if flag:\n        return 1\n    return 2\n'
    after = 'def read(flag):\n    if flag:\n        return 2\n    return 1\n'
    provider, snapshot, _, tools, _ = setup_case(tmp_path, before, after, {})
    tools.evidence_view = EvidenceView(provider, snapshot)
    result = ask(tools, request('compare_signatures', 'app.py', 'read'))
    assert result['change_impact']['status'] == 'partial'
    assert result['change_impact']['reason'] == 'unclassified_operation_change'


def test_conditional_alias_is_a_navigation_lead_with_open_path_assumption(tmp_path):
    before = ('from arithmetic import apply\ndef read(flag):\n    value = 2\n'
              '    alias = value if flag else 0\n    return apply(alias)\n')
    provider, snapshot, _, tools, _ = setup_case(tmp_path, before, before.replace('value = 2', 'value = 3'),
                                                 {'arithmetic.py': CONSUMER})
    tools.evidence_view = EvidenceView(provider, snapshot)
    result = ask(tools, request('find_value_consumers', 'app.py', 'read', line=3))
    assert result['observation']['path'] == 'arithmetic.py'
    assert 'conditional_expression_paths_unestablished' in result['relationship']['assumptions']
    assert result['authority'] == 'context_only'


def test_module_impact_reports_configuration_and_import_changes(tmp_path):
    before = 'from support import initial\nSETTING = 2\n'
    after = 'from support import replacement\nSETTING = 3\n'
    provider, snapshot, _, tools, _ = setup_case(tmp_path, before, after, {})
    tools.evidence_view = EvidenceView(provider, snapshot)
    tools.impact.changed = ('app.py',)
    result = ask(tools, request('compare_signatures', 'app.py', '<module>', line=2))
    assert result['revisions']['base']['sha'] == snapshot.base_sha
    assert result['revisions']['head']['sha'] == snapshot.head_sha
    for side in ('base', 'head'):
        assert [event['kind'] for event in result['change_impact']['changes'][side]] == [
            'import', 'configuration_binding',
        ]
