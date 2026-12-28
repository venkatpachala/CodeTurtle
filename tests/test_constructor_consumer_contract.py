"""Source-only proof of changed constructor state consumed by unchanged source."""
from dataclasses import replace

import pytest

from core.intent.observations import collect_observations
from core.runtime.models import Candidate
from core.verification.constructor_consumer_contract import verify_constructor_consumer
from tests.test_input_snapshot import repository  # noqa: F401
from tests.test_source_finding_verifier import verification_case  # noqa: F401


TRIGGER = 'Construct Envelope(); call envelope.render()'
CONTRACT = f"Compatibility contract: {TRIGGER} returns 'plain'."


def source(mode='plain', *, contract=CONTRACT, assignment=None, consumer=None, extra=''):
    assignment = assignment or f'self.mode = {mode!r}'
    consumer = consumer or ('    def render(self):\n        if self.mode == "plain":\n'
                            '            return "plain"\n        return "encoded"\n')
    return (f'class Envelope:\n    """{contract}"""\n    def __init__(self):\n'
            f'        {assignment}\n' + consumer + extra)


def claim(**changes):
    return Candidate(bundle_id='B1', file='app.py', symbol='Envelope.__init__', start_line=4,
        title='Changed initial mode changes an unchanged rendering contract',
        claim='A fresh envelope renders an encoded value instead of its supported plain default.',
        existing_code="        self.mode = 'encoded'", invariant=CONTRACT,
        violating_condition=TRIGGER, expected="'plain'", actual="'encoded'",
        execution_path=['Envelope.__init__', 'Envelope.render'], **changes)


def observations(verification_case, before, after):
    provider, snapshot = verification_case(before=before, after=after)
    captured, gaps = collect_observations(provider, snapshot, ('app.py',))
    assert not gaps
    return captured


def test_constructor_change_requires_and_cites_unchanged_consumer(verification_case):
    captured = observations(verification_case, source(), source('encoded'))
    decision = verify_constructor_consumer(claim(), captured)
    assert decision is not None and decision.verdict == 'supported'
    assert decision.checked_trigger == TRIGGER
    sources = {observation.id: observation for observation in captured}
    assert len(decision.supporting_citations) == 4
    for citation in decision.supporting_citations:
        citation.validate_against(sources)
    assert {citation.start_line for citation in decision.supporting_citations} == {4, 5}
    assert all('def render' in citation.quote for citation in decision.supporting_citations
               if citation.start_line == 5)


@pytest.mark.parametrize('after', [
    source('encoded', contract='Returns a rendering.'),
    source('encoded', consumer='    def another(self):\n        return self.mode\n'),
    source('encoded', assignment='self.mode = load_mode()'),
    source('encoded', consumer='    def render(self):\n        """Intentional incompatible change."""\n        return "encoded"\n'),
    source('encoded', consumer='    def render(self):\n        return "plain"\n'),
    source(),
    source('encoded', extra='    def mutate(self):\n        self.mode = "plain"\n'),
    source('encoded', extra='    def __getattribute__(self, name):\n        return "plain"\n'),
    source('encoded', consumer='    @property\n    def render(self):\n        return self.mode\n'),
])
def test_missing_ambiguous_intentional_or_contradictory_controls_abstain(verification_case, after):
    captured = observations(verification_case, source(), after)
    assert verify_constructor_consumer(claim(), captured) is None


def test_an_irrelevant_changed_attribute_cannot_borrow_another_origin(verification_case):
    before = source(assignment="self.mode = 'plain'\n        self.note = 'old'")
    after = source(assignment="self.mode = 'encoded'\n        self.note = 'new'")
    captured = observations(verification_case, before, after)
    proposed = replace(claim(), start_line=5, existing_code="        self.note = 'new'")
    assert verify_constructor_consumer(proposed, captured) is None


@pytest.mark.parametrize('changes', [
    {'execution_path': ['Envelope.__init__']},
    {'execution_path': ['Envelope.__init__', 'Other.render']},
    {'violating_condition': 'Construct Envelope(); call envelope.render(1)'},
    {'existing_code': "self.mode = 'encoded'"},
    {'start_line': 5},
    {'expected': "'invented'"},
])
def test_claim_identity_and_exact_changed_assignment_are_required(verification_case, changes):
    captured = observations(verification_case, source(), source('encoded'))
    assert verify_constructor_consumer(replace(claim(), **changes), captured) is None


def test_foreign_snapshot_and_partial_source_never_establish_receiver(verification_case):
    captured = observations(verification_case, source(), source('encoded'))
    base, head = captured
    foreign = head.model_copy(update={'snapshot_id': '0' * 64})
    assert verify_constructor_consumer(claim(), (base, foreign)) is None
    partial = head.model_copy(update={'scope': 'window', 'status': 'truncated'})
    assert verify_constructor_consumer(claim(), (base, partial)) is None


def test_documented_constructor_break_stays_unresolved(verification_case):
    after = source('encoded').replace('    def __init__(self):\n',
        '    def __init__(self):\n        """Intentional incompatible change."""\n')
    captured = observations(verification_case, source(), after)
    candidate = replace(claim(), start_line=5)
    assert verify_constructor_consumer(candidate, captured) is None
