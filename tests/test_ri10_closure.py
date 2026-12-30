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
    'return\n        self.table["key"] = self.enabled',
    'self.table["key"] = self.enabled\n        self.table["key"] = True',
    'self.table["key"] = self.enabled\n        self.table.clear()',
    'self.table["key"] = self.enabled\n        consume(self.table)',
])
def test_unstable_registration_record_remains_unresolved(tmp_path, replacement):
    before = ORIGINAL.replace('self.table["key"] = self.enabled', replacement)
    after = before.replace('self.enabled = False', 'self.enabled = True')
    result = lookup(tmp_path, before, after, anchor='self.enabled =')
    assert result.get('resolution') != 'stored_value_consumer_lead'


@pytest.mark.parametrize('intentional', [False, True])
def test_recovered_registration_reaches_independent_verification(tmp_path, monkeypatch, intentional):
    from config import settings
    from core.agent.bundle_agent import BundleAgent
    from core.output.publication import render_review_report
    from core.runtime.review_runtime import ReviewRuntime
    from tests.artifact_root import artifact_root
    from tests.test_context_questions import setup_case
    from tests.test_repository_exploration import request
    from tests.test_semantic_review import assessment

    monkeypatch.setattr(settings, 'retrieval_profile', 'lexical')
    monkeypatch.setattr(settings, 'analysis_workers', 1)
    trigger = 'Construct Shelf(); call shelf.lookup()'
    contract = f"Compatibility contract: {trigger} returns 'open'."
    before = f"""class Shelf:
    \"\"\"{contract}\"\"\"
    def __init__(self):
        self.ready = True
        self.entries = {{}}
    def install(self):
        self.entries['state'] = self.ready
    def lookup(self):
        self.install()
        if self.entries['state']:
            return 'open'
        return 'closed'
"""
    after = before.replace('ready = True', 'ready = False')
    if intentional:
        after = after.replace(contract, 'Intentional compatibility change: lookup returns closed.')
    provider, snapshot, _, _, _ = setup_case(tmp_path, before, after, {})
    proofs = []

    def complete(prompt):
        packet = json.loads(prompt.split('\nPACKAGE\n', 1)[1])
        if 'units' in packet:
            rows = []
            for unit in packet['units']:
                row = assessment(unit['unit_id'], regression=True)
                row['hypothesis'] = dict(symbol='Shelf.__init__', trigger=trigger,
                    expected=dict(kind='return_value', property='return', value="'open'"),
                    suspected=dict(kind='return_value', property='return', value="'closed'"))
                rows.append(row)
            return json.dumps(dict(assessments=rows))
        proofs.append(packet)
        delivered = {(row['request']['query'], row['request']['side']): row['result']
                     for row in packet.get('source_results', ())}
        for side in ('base', 'head'):
            if ('Shelf', side) not in delivered:
                return json.dumps(dict(conclusion='unresolved', reason='Read the stored value chain',
                    missing_evidence=[f'{side} registration and consumption'], base=None, head=None,
                    source_request=request('resolve_symbol', 'app.py', 'Shelf', side)))
            assert "self.entries['state'] = self.ready" in delivered['Shelf', side]['observation']['text']
            assert 'self.install()' in delivered['Shelf', side]['observation']['text']
        outcomes = {}
        for side, value in [('base', "'open'"), ('head', "'closed'")]:
            span = next(s for s in packet['source_spans'] if s['side'] == side
                        and s['start_line'] == s['end_line'] == 4)
            outcomes[side] = dict(kind='return_value', property='return', value=value, span_id=span['span_id'])
        return json.dumps(dict(conclusion='violation_supported', reason='Fresh shelf lookup changed',
                               missing_evidence=[], **outcomes))

    result = ReviewRuntime(agent=BundleAgent(llm=complete, discovery_protocol='semantic'),
        rule_engine=lambda *args, **kwargs: []).run(SimpleNamespace(review_snapshot=snapshot,
        input_provider=provider, pr_base_sha=snapshot.base_sha, pr_head_sha=snapshot.head_sha,
        full_diff=provider.diff(snapshot), files_changed=['app.py']))
    assert len(proofs) == 3, [p.get('reason') for r in result.agent_runs for p in r['proof_runs']]
    report = render_review_report(result)
    (artifact_root() / f'ri10-closure-shelf-{intentional}.md').write_text(report)
    if intentional:
        assert not result.product_findings and not result.advisories
    else:
        assert result.product_findings, [p.get('reason') for r in result.agent_runs for p in r['proof_runs']]
        verification, = result.finding_verifications
        assert verification.source_rule_id == 'python-constructor-consumer-contract-v1'
        assert verification.verdict == 'supported'
        assert 'Shelf.install' in report and 'Shelf.lookup' in report


def test_selective_cache_binds_to_side_artifact_and_keeps_exact_query_cost():
    calls = []
    available = {side: {'status': 'loaded', 'artifact_id': side + '-1'} for side in ('base', 'head')}

    def query(symbol, *, side, **kwargs):
        calls.append((symbol, side))
        return LeadResult('partial', artifact_id=available[side]['artifact_id'])

    graph = CompositeGraphProvider({'graphify': SimpleNamespace(query=query, availability=available)},
                                   selective=True)
    budget = RetrievalBudget(max_queries=4)

    def lookup(side):
        return graph.query('route', side=side, kind='callers', reserve_extra=budget.reserve,
                           reserve_primary=budget.reserve)

    assert not lookup('head').provider_outcomes[0]['raw_cache_hit']
    assert lookup('head').provider_outcomes[0]['raw_cache_hit']
    assert not lookup('base').provider_outcomes[0]['raw_cache_hit']
    available['head']['artifact_id'] = 'head-2'
    assert not lookup('head').provider_outcomes[0]['raw_cache_hit']
    assert budget.queries == len(calls) == 3


def test_receiver_field_query_binds_exact_write_to_its_enclosing_operation(tmp_path):
    result = lookup(tmp_path, ORIGINAL, REVISED, anchor='self.enabled =', symbol='Rule.enabled')
    assert result['resolution'] == 'stored_value_consumer_lead'
    assert result['requested_symbol'] == 'Rule.enabled'


def test_overwritten_constructor_assignment_is_not_a_registration_origin(tmp_path):
    before = ORIGINAL.replace('self.enabled = False', 'self.enabled = False\n        self.enabled = True')
    after = before.replace('self.enabled = False', 'self.enabled = None')
    result = lookup(tmp_path, before, after, anchor='self.enabled = None')
    assert result.get('resolution') != 'stored_value_consumer_lead'


def test_partial_composite_query_retains_primary_when_deadline_expires(monkeypatch):
    from core.repository_knowledge import snapshot_graph

    now = [0]
    monkeypatch.setattr(snapshot_graph.time, 'monotonic', lambda: now[0])

    def primary(*args, **kwargs):
        now[0] = 1
        return LeadResult('partial', artifact_id='a',
                          leads_json=json.dumps([{'path': 'a.py', 'line': 2}]))

    def secondary(*args, **kwargs):
        pytest.fail('secondary must not run')

    graph = CompositeGraphProvider({'graphify': SimpleNamespace(query=primary),
                                    'codebase_memory': SimpleNamespace(query=secondary)}, selective=True)
    result = graph.query('route', side='head', kind='callers', deadline=1, reserve_extra=lambda: True)
    assert result.leads == [{'path': 'a.py', 'line': 2}]


def test_selective_review_config_binds_each_artifact_root(monkeypatch):
    from config import settings
    from core.review.worker import review_config

    monkeypatch.setattr(settings, 'retrieval_profile', 'selective_graph')
    monkeypatch.setattr(settings, 'graphify_snapshot_artifact_dir', '/graphify-a')
    monkeypatch.setattr(settings, 'codebase_memory_artifact_dir', '/cbm-a')
    first = review_config()
    monkeypatch.setattr(settings, 'graphify_snapshot_artifact_dir', '/graphify-b')
    monkeypatch.setattr(settings, 'codebase_memory_artifact_dir', '/cbm-b')
    second = review_config()
    assert first['snapshot_graph'] != second['snapshot_graph']
    assert first['snapshot_codebase_memory'] != second['snapshot_codebase_memory']
