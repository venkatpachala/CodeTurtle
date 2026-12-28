"""Inert Python evidence fixtures for bounded directional source navigation."""

import ast
from textwrap import dedent

import pytest

from core.repository_knowledge.graph_artifacts import GraphUnavailable
from core.review.value_navigation import changed_value_seeds, consumer_leads


def inspect(source, symbol, changed):
    lines = dedent(source).strip().splitlines()
    match = [index for index, line in enumerate(lines, 1) if changed in line]
    assert len(match) == 1
    tree = ast.parse('\n'.join(lines))
    seeds = changed_value_seeds(tree, symbol, match)
    return seeds, consumer_leads(tree, symbol, seeds)


def test_same_class_attribute_consumers_exclude_same_spelling_and_nested_scope():
    seeds, leads = inspect('''
        class Envelope:
            def __init__(self, preference):
                if preference is None:
                    self.delivery_mode = 'standard'
            def use_mode(this):
                if this.delivery_mode == 'standard':
                    enqueue(this.delivery_mode)
            def another(self):
                return self.delivery_mode
            def nested(self):
                def lambda_scope(self):
                    return self.delivery_mode
                return lambda_scope
        class Other:
            def get(self):
                return self.delivery_mode
    ''', 'Envelope.__init__', "self.delivery_mode =")
    assert [(seed.name, seed.kind, seed.anchor) for seed in seeds] == [
        ('delivery_mode', 'receiver_attribute', 4),
    ]
    assert [(lead.symbol, lead.start_line, lead.end_line, lead.line, lead.use) for lead in leads] == [
        ('Envelope.use_mode', 5, 7, 6, 'condition'),
        ('Envelope.another', 8, 9, 9, 'return'),
    ]
    assert all(lead.runtime_dispatch == 'unestablished' for lead in leads)


def test_changed_guard_flows_through_one_local_to_attribute_assignment():
    seeds, leads = inspect('''
        class Ticket:
            def apply(self, supplied):
                if supplied is not None:
                    option = 'present'
                else:
                    option = 'fallback'
                self.route = option
            def submit(self):
                enqueue(self.route)
    ''', 'Ticket.apply', 'if supplied is not None')
    assert {(s.name, s.kind, s.anchor, s.via_line) for s in seeds} == {
        ('route', 'receiver_attribute', 4, 7), ('route', 'receiver_attribute', 6, 7),
        ('option', 'local', 4, None), ('option', 'local', 6, None),
    }
    downstream = [lead for lead in leads if lead.symbol == 'Ticket.submit']
    assert {lead.seed.anchor for lead in downstream} == {4, 6}
    assert all(lead.line == 9 and lead.use == 'call_argument' for lead in downstream)


def test_local_consumption_is_bounded_by_next_unconditional_reassignment():
    seeds, leads = inspect('''
        def materialize():
            read(source_key)
            source_key = 'initial-state'
            if source_key:
                release(source_key)
            source_key = 'replacement'
            return source_key
        def unrelated():
            return source_key
    ''', 'materialize', "'initial-state'")
    assert [seed.name for seed in seeds] == ['source_key']
    assert [(lead.symbol, lead.line, lead.use) for lead in leads] == [('materialize', 4, 'condition')]


@pytest.mark.parametrize('consumer', [
    'def publish(self):\n    self = AnotherClass()\n    return self.mode',
    '@staticmethod\ndef publish(self):\n    return self.mode',
    'def publish(self, obj):\n    return obj.mode',
    'def publish(self):\n    return getattr(self, "mode")',
])
def test_ambiguous_or_dynamic_receiver_does_not_produce_a_lead(consumer):
    source = '\n'.join(['class Queue:', '    def __init__(self):', '        self.mode = "first"',
                        *('    ' + line for line in consumer.splitlines())])
    seeds, leads = inspect(source, 'Queue.__init__', 'self.mode =')
    assert len(seeds) == 1
    assert leads == ()


def test_contract_is_directional_and_duplicate_owner_abstains():
    tree = ast.parse('def configure():\n    key = "old"\n    return key\n')
    assert changed_value_seeds(tree, 'configure', []) == ()
    assert changed_value_seeds(tree, 'configure', [1]) == ()
    duplicate = ast.parse('def configure():\n    key = "old"\n\ndef configure():\n    key = "new"\n')
    assert changed_value_seeds(duplicate, 'configure', [2, 5]) == ()
    with pytest.raises(GraphUnavailable):
        changed_value_seeds(tree, 'configure', [2], deadline=0)


@pytest.mark.parametrize('binding', [
    'import replacement as option', 'from replacement import option',
    'def option():\n    return "different"', 'class option:\n    pass',
])
def test_direct_name_binding_stops_local_to_attribute_projection(binding):
    source = ('class Config:\n    def initialize(self):\n        option = "changed"\n'
              + ''.join('        ' + line + '\n' for line in binding.splitlines())
              + '        self.mode = option\n    def consume(self):\n        return self.mode\n')
    tree = ast.parse(source)
    seeds = changed_value_seeds(tree, 'Config.initialize', [3])
    assert [(seed.name, seed.kind) for seed in seeds] == [('option', 'local')]
    assert consumer_leads(tree, 'Config.initialize', seeds) == ()


def test_late_consumer_reports_operation_limit_instead_of_no_consumer():
    source = ('class Config:\n    def initialize(self):\n        self.mode = "changed"\n'
              + ''.join(f'    def irrelevant_{i}(self):\n        return {i}\n' for i in range(32))
              + '    def consume(self):\n        return self.mode\n')
    tree = ast.parse(source)
    seeds = changed_value_seeds(tree, 'Config.initialize', [3])
    with pytest.raises(GraphUnavailable, match='value_navigation_operation_limit'):
        consumer_leads(tree, 'Config.initialize', seeds)
