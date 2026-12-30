"""Authenticate one explicitly constructed registry and replay its selected consumer."""
from dataclasses import replace

import pytest

from core.review.budget import ReviewBudget
from core.runtime.models import Candidate
from core.verification.source_verifier import SourceFindingVerifier
from tests.test_input_snapshot import repository  # noqa: F401
from tests.test_source_finding_verifier import verification_case  # noqa: F401


TRIGGER = 'Construct Envelope(); call envelope.render()'
INVARIANT = f"Compatibility contract: {TRIGGER} returns 'plain'."
PATH = ['Envelope.__init__', 'Envelope.render', 'Registry.add', 'Registry.consume']


def source(value=None):
    return f'''class Envelope:
    """{INVARIANT}"""
    def __init__(self):
        self.mode = {value!r}

    def render(self):
        registry = Registry()
        registry.add(value=self.mode)
        return registry.consume()


class Registry:
    def add(self, value):
        self.stored = value

    def consume(self):
        if self.stored is None:
            return 'plain'
        return 'encoded'
'''


def claim():
    return Candidate(bundle_id='B1', file='app.py', symbol=PATH[0], start_line=4,
        title='Changed fresh envelope mode changes registration output',
        claim='A fresh envelope renders the encoded value instead of the documented fallback.',
        existing_code='        self.mode = False', invariant=INVARIANT, violating_condition=TRIGGER,
        expected="'plain'", actual="'encoded'", execution_path=PATH,
        evidence=['app.py'], evidence_paths=['app.py'])


def verify(verification_case, before, after, candidate, *, source_rules=True):
    provider, snapshot = verification_case(before=before, after=after)
    budget = ReviewBudget()
    verifier = SourceFindingVerifier(provider, snapshot, lambda _: pytest.fail('source replay requires no model'),
                                     budget, source_rules=source_rules)
    result = verifier.verify(candidate, None, [])
    assert budget.calls == 0
    return result, verifier


def test_fresh_cross_object_registration_is_independently_verified(verification_case):
    result, verifier = verify(verification_case, source(), source(False), claim())
    assert result == 'VERIFIED'
    record, = verifier.records
    assert record.source_rule_id == 'python-cross-object-contract-v1'
    assert len(record.decision.supporting_citations) == 8
    assert {citation.start_line for citation in record.decision.supporting_citations} == {4, 6, 13, 16}
    record.validate_current(verifier.observations)


@pytest.mark.parametrize('rewrite', [
    lambda text: text.replace('registry = Registry()', 'Registry = Registry()').replace('registry.', 'Registry.'),
    lambda text: text.replace('registry = Registry()', 'registry = factories[0]()'),
    lambda text: text.replace('registry.add(value=self.mode)', 'registry.add(value=self.mode)\n        registry.add(value=None)'),
    lambda text: text.replace('registry.add(value=self.mode)', 'registry.add(value=None)'),
    lambda text: text.replace('class Registry:', 'class Registry(Other):'),
    lambda text: text.replace('    def consume(self):', '    @property\n    def consume(self):'),
    lambda text: text.replace('    def consume(self):', '    consume = None\n    def consume(self):'),
    lambda text: text.replace('class Registry:', 'Registry = replacement()\nclass Registry:'),
    lambda text: text.replace('self.stored is None', 'not self.stored'),
    lambda text: text.replace('registry.add(value=self.mode)', 'registry.add(other=self.mode)'),
], ids=['unbound-local-constructor', 'unknown-receiver', 'multiple-writes', 'dead-origin',
        'inheritance', 'descriptor', 'class-rebinding', 'module-effects', 'same-outcome', 'wrong-keyword'])
def test_unsupported_or_preexisting_paths_abstain(verification_case, rewrite):
    result, _ = verify(verification_case, rewrite(source()), rewrite(source(False)), claim())
    assert result == 'UNCERTAIN'


def test_contract_change_abstains(verification_case):
    after = source(False).replace(INVARIANT, 'Intentional incompatible change.')
    result, _ = verify(verification_case, source(), after, claim())
    assert result == 'UNCERTAIN'


@pytest.mark.parametrize('changes', [
    {'execution_path': [PATH[0], PATH[1], PATH[3], PATH[2]]},
    {'expected': "'invented'"},
    {'start_line': 7},
])
def test_claim_must_bind_exact_order_origin_and_endpoints(verification_case, changes):
    result, _ = verify(verification_case, source(), source(False), replace(claim(), **changes))
    assert result == 'UNCERTAIN'


def test_explicit_source_rule_ablation_keeps_cross_object_claim_unresolved(verification_case):
    result, _ = verify(verification_case, source(), source(False), claim(), source_rules=False)
    assert result == 'UNCERTAIN'


def test_receiver_construction_cannot_borrow_python_class_cell(verification_case):
    def use_class_cell(text):
        return text.replace('Registry', '__class__')

    candidate = replace(claim(), execution_path=[*PATH[:2], '__class__.add', '__class__.consume'])
    result, _ = verify(verification_case, use_class_cell(source()), use_class_cell(source(False)), candidate)
    assert result == 'UNCERTAIN'


@pytest.mark.parametrize('control', ['recovered', 'intentional', 'preexisting', 'incomplete', 'ambiguous'])
def test_controller_recovers_serialized_cross_object_operations(tmp_path, monkeypatch, control):
    import json
    from types import SimpleNamespace

    from config import settings
    from core.agent.bundle_agent import BundleAgent
    from core.output.publication import render_review_report
    from core.review import context_selection
    from core.runtime.review_runtime import ReviewRuntime
    from tests.artifact_root import artifact_root
    from tests.test_context_questions import setup_case
    from tests.test_semantic_review import assessment

    monkeypatch.setattr(settings, 'retrieval_profile', 'lexical')
    monkeypatch.setattr(settings, 'analysis_workers', 1)
    before, after = source(), source(False)
    if control == 'intentional':
        after = after.replace(INVARIANT, 'Intentional incompatible change.')
    if control == 'preexisting':
        before, after = (text.replace('self.stored is None', 'not self.stored') for text in (before, after))
    if control == 'ambiguous':
        before, after = (text.replace('registry = Registry()', 'registry = factory()') for text in (before, after))
    provider, snapshot, _, _, _ = setup_case(tmp_path, before, after, {})
    packets, prompts = [], []
    pack = context_selection.pack_request_context

    def pack_without_whole_file(package, **kwargs):
        if kwargs['stage'].startswith('semantic_proof'):
            package = {
                **package,
                'context_observations': [o for o in package['context_observations'] if o['scope'] != 'file'],
                'source_results': [
                    entry for entry in package.get('source_results', ())
                    if entry['request']['tool'] == 'resolve_symbol'
                    and not (control == 'incomplete' and entry['request']['query'] == PATH[-1]
                             and entry['request']['side'] == 'head')
                ],
            }
        return pack(package, **kwargs)

    monkeypatch.setattr(context_selection, 'pack_request_context', pack_without_whole_file)

    def complete(prompt):
        prompts.append(prompt)
        packet = json.loads(prompt.split('\nPACKAGE\n', 1)[1])
        if 'units' in packet:
            rows = [assessment(unit['unit_id'], regression=True) for unit in packet['units']]
            for row in rows:
                row['hypothesis'] = dict(symbol=PATH[0], trigger=TRIGGER,
                    expected=dict(kind='return_value', property='return', value="'plain'"),
                    suspected=dict(kind='return_value', property='return', value="'encoded'"))
            return json.dumps({'assessments': rows})
        packets.append(packet)
        outcomes = {
            side: dict(kind='return_value', property='return', value=value,
                       span_id=next(s['span_id'] for s in packet['source_spans']
                                    if s['side'] == side and s['start_line'] == s['end_line'] == 4))
            for side, value in [('base', "'plain'"), ('head', "'encoded'")]
        }
        # The fixture never asks for source. The first terminal response is
        # only a proposal until the backend transports the paired operations.
        return json.dumps(dict(conclusion='violation_supported', reason='Proposed change in registered output',
                               missing_evidence=[], **outcomes))

    result = ReviewRuntime(agent=BundleAgent(llm=complete, discovery_protocol='semantic'),
        rule_engine=lambda *args, **kwargs: []).run(
        SimpleNamespace(review_snapshot=snapshot, input_provider=provider, pr_base_sha=snapshot.base_sha,
                        pr_head_sha=snapshot.head_sha, full_diff=provider.diff(snapshot),
                        files_changed=['app.py']))
    assert packets and not packets[0].get('source_results')
    assert len(packets) <= 2
    assert bool(result.product_findings) is (control == 'recovered')
    assert not result.advisories
    report = render_review_report(result)
    artifacts = artifact_root()
    (artifacts / f'ri11-cross-object-{control}.md').write_text(report)
    (artifacts / f'ri11-cross-object-{control}.json').write_text(json.dumps({
        'prompts': prompts, 'result': result.to_dict(),
    }, indent=2) + '\n')
    if control == 'recovered':
        assert len(packets) == 2
        recovered = {(entry['request']['side'], entry['request']['query']): entry['result']['observation']
                     for entry in packets[1]['source_results']}
        for side in ('base', 'head'):
            actual = (before if side == 'base' else after).splitlines()
            for symbol in PATH[1:]:
                obs = recovered[side, symbol]
                assert obs['revision_sha'] == snapshot.revision(side)
                assert obs['text'] == '\n'.join(actual[obs['start_line'] - 1:obs['end_line']])
        verification, = result.finding_verifications
        assert verification.source_rule_id == 'python-cross-object-contract-v1'
        assert 'Registry.consume' in report and TRIGGER in report


def test_private_keyword_parameter_abstains(verification_case):
    def private(text):
        return (text.replace('def add(self, value)', 'def add(self, __value)')
                    .replace('add(value=self.mode)', 'add(__value=self.mode)')
                    .replace('self.stored = value', 'self.stored = __value'))

    result, _ = verify(verification_case, private(source()), private(source(False)), claim())
    assert result == 'UNCERTAIN'


def test_private_parameter_does_not_shadow_global_receiver_class(verification_case):
    def private(text):
        return (text.replace('def render(self)', 'def render(__registry)')
                    .replace('Registry()', '_Envelope__registry()')
                    .replace('value=self.mode', 'value=__registry.mode')
                    .replace('class Registry:', 'class _Envelope__registry:'))

    candidate = replace(claim(), execution_path=[*PATH[:2], '_Envelope__registry.add',
                                                 '_Envelope__registry.consume'])
    result, _ = verify(verification_case, private(source()), private(source(False)), candidate)
    assert result == 'UNCERTAIN'
