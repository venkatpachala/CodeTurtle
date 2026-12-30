import json
from types import SimpleNamespace

import pytest

from core.repository_knowledge.retrieval_profile import retrieval_mode
from core.repository_knowledge.snapshot_graph import CompositeGraphProvider, LeadResult, RetrievalBudget
from tests.test_ri10_navigation import lookup


def test_selective_provider_uses_secondary_only_on_empty_primary():
    assert retrieval_mode(SimpleNamespace(retrieval_profile='selective_graph')) == 'selective_graph'
    calls = []

    def member(name, leads):
        def query(*args, **kwargs):
            calls.append(name)
            return LeadResult('partial', artifact_id=name, leads_json=json.dumps(leads))
        return SimpleNamespace(query=query)

    primary = member('graphify', [{'path': 'a.py', 'line': 2}])
    secondary = member('codebase_memory', [{'path': 'b.py', 'line': 4}])
    graph = CompositeGraphProvider({'graphify': primary, 'codebase_memory': secondary}, selective=True)

    budget = RetrievalBudget(max_queries=4)
    assert budget.reserve()
    reserve = lambda: budget.reserve(keep=2)
    assert graph.query('item', side='head', kind='callers', reserve_extra=reserve).leads[0]['path'] == 'a.py'
    assert calls == ['graphify']
    assert budget.queries == 1

    graph.members['graphify'] = member('graphify', [])
    assert graph.query('item', side='head', kind='node', reserve_extra=reserve).leads == []
    assert calls == ['graphify', 'graphify']
    assert graph.query('item', side='head', kind='callers', reserve_extra=reserve).leads[0]['path'] == 'b.py'
    assert budget.queries == 2
    assert graph.query('item', side='head', kind='callers', reserve_extra=reserve).leads == []
    assert budget.queries == 2


ORIGINAL = '''class Rule:
    def __init__(self):
        self.enabled = False

    def register(self):
        self.table["key"] = self.enabled

    def check(self):
        if not self.table["key"]:
            raise ValueError("disabled")
        return 1
'''
REVISED = ORIGINAL.replace('self.enabled = False', 'self.enabled = True')


@pytest.mark.parametrize('side', ['base', 'head'])
def test_registration_record_recovers_later_validation(tmp_path, side):
    result = lookup(tmp_path, ORIGINAL, REVISED, anchor='self.enabled =', side=side)
    assert result['resolution'] == 'stored_value_consumer_lead'
    assert result['relationship']['symbol'] == 'Rule.check'
    assert [edge['kind'] for edge in result['relationship']['path']] == [
        'receiver_attribute_read', 'literal_key_write', 'literal_key_read', 'validation_guard']
    assert result['relationship']['runtime_dispatch'] == 'unestablished'
    assert 'raise ValueError' in result['observation']['text']


@pytest.mark.parametrize('replacement', [
    'self.table[key] = self.enabled',
    'self.table["key"] = self.enabled\n        self.table["key"] = True',
    'self.table["key"] = self.enabled\n        self.table.clear()',
    'self.table["key"] = self.enabled\n        consume(self.table)',
])
def test_unstable_registration_record_remains_unresolved(tmp_path, replacement):
    before = ORIGINAL.replace('self.table["key"] = self.enabled', replacement)
    after = before.replace('self.enabled = False', 'self.enabled = True')
    result = lookup(tmp_path, before, after, anchor='self.enabled =')
    assert result.get('resolution') != 'stored_value_consumer_lead'
