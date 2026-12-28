"""Discovery source is Git data. No target module is imported or executed."""
import json

from core.agent.semantic import _authenticate_changed_files
from core.review.context_selection import pack_request_context
from core.review.evidence_transport import EvidenceView
from tests.test_context_questions import setup_case


def test_large_class_contract_never_admits_arbitrary_module_statements(tmp_path):
    before = ('class Shipping:\n    """A missing zone uses standard rates."""\n'
              + ''.join(f'    def unrelated_{n}(self): return {n}\n' for n in range(180))
              + '    def quote(self, zone):\n        return zone or 10\n')
    after = before.replace('standard rates', 'priority rates').replace('zone or 10', 'zone or 15')
    _, snap, bundle, tools, _ = setup_case(tmp_path, before, after, {})
    tools.evidence_view = EvidenceView(tools.provider, snap)
    budget = tools.impact.budget
    budget.ceilings = (64, 256, 500_000, 4)
    rows = _authenticate_changed_files(tools, bundle.units)
    assert len(rows) == 4
    assert all('unrelated_' not in row['text'] for row in rows)
    docs = [row for row in rows if 'missing zone' in row['text']]
    assert {row['revision_side'] for row in docs} == {'base', 'head'}
    assert all(row['status'] == 'truncated' and row['scope'] == 'window' for row in docs)
    assert all(tools.evidence_view.authenticate(tools.source_observations[row['id']], ('app.py',))
               for row in rows)
    usage = budget.queries, budget.spans, budget.chars
    assert _authenticate_changed_files(tools, bundle.units) == rows
    assert usage == (budget.queries, budget.spans, budget.chars)


def test_duplicate_binding_gaps_cannot_crowd_out_actual_tests():
    gap = dict(status='unsupported', side='base', path='billing.py', reason='incomplete source')
    test = dict(path='test_billing.py', excerpt='assert charges() == 10')
    pkg = dict(units=[], impact_context=[], call_binding_facts=[gap] * 250 + [dict(gap, side='head')],
               related_tests=[test])
    packed = pack_request_context(pkg, instruction='Discover', limit=650)
    assert packed['related_tests'] == [test]
    assert packed['call_binding_facts'] == [gap, dict(gap, side='head')]
    assert len(pkg['call_binding_facts']) == 251
    assert len('Discover\nPACKAGE\n' + json.dumps(packed)) <= 650
