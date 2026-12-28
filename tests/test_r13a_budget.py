"""Offline controls for opt-in proof overflow and authoritative admission."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import json

import pytest

from config import settings
from core.gateway.gateway import AIGateway
from core.gateway.providers import openai_provider
from core.gateway.spend import SpendLedger
from core.review.budget import BudgetExceeded, ReviewBudget
from core.review.context_budget import MandatoryContextOverflow, proof_overflow_limit
from core.review.context_selection import pack_request_context


FIXED = 22_000


def prompt(package):
    return 'Prove\nPACKAGE\n' + json.dumps(package)


def packed(body, *, limit=FIXED, overflow_limit=None, **optional):
    return pack_request_context({'claim': body, **optional}, instruction='Prove',
                                stage='semantic_proof', limit=limit,
                                overflow_limit=overflow_limit)


@pytest.mark.parametrize('backend,ceiling,has_budget', [
    ('openai', None, True), ('ollama', 44_000, True), ('openai', 44_000, False),
])
def test_overflow_requires_explicit_openai_setting_and_shared_budget(
        monkeypatch, backend, ceiling, has_budget):
    monkeypatch.setattr(settings, 'llm_backend', backend)
    monkeypatch.setattr(settings, 'openai_proof_character_limit', ceiling)
    budget = ReviewBudget() if has_budget else None
    assert proof_overflow_limit(budget, FIXED) == FIXED
    with pytest.raises(MandatoryContextOverflow):
        packed('x' * FIXED, overflow_limit=proof_overflow_limit(budget, FIXED))


def test_configured_ceiling_and_aggregate_headroom_bound_allowance(monkeypatch):
    monkeypatch.setattr(settings, 'llm_backend', 'openai')
    monkeypatch.setattr(settings, 'openai_proof_character_limit', 44_000)
    budget = ReviewBudget(max_prompt_chars=60_000)
    assert proof_overflow_limit(budget, FIXED) == 44_000
    budget.reserve('d' * 30_000)
    assert budget.remaining_prompt_characters() == 30_000
    assert proof_overflow_limit(budget, FIXED) == 30_000
    assert budget.calls == 1 and budget.prompt_chars == 30_000


def test_mandatory_packet_fits_exact_overflow_boundary_and_rejects_one_less():
    body = 'é' * 4_000
    # JSON escaping participates in the character limit. The body itself is
    # deliberately shorter than the actual serialized model-visible prompt.
    reference = packed(body, limit=44_000)
    exact = len(prompt(reference))
    assert FIXED < exact < 44_000
    assert packed(body, overflow_limit=exact) == reference
    with pytest.raises(MandatoryContextOverflow, match=f'{exact} > {FIXED}'):
        packed(body, overflow_limit=exact - 1)


def test_unused_overflow_cannot_admit_optional_context():
    optional = [{'path': 'test_rates.py', 'excerpt': 'x' * 5_000}]
    regular = packed('x' * 19_000, related_tests=optional)
    expanded = packed('x' * 19_000, overflow_limit=44_000, related_tests=optional)
    assert expanded == regular
    assert expanded['related_tests'] == []
    assert expanded['context_omissions']['present'] is True


def test_borrowed_capacity_fits_only_required_packet():
    optional = [{'path': 'test_rates.py', 'excerpt': 'extra evidence'}]
    result = packed('x' * 23_000, overflow_limit=44_000, related_tests=optional)
    assert len(prompt(result)) > FIXED
    assert result['related_tests'] == []
    assert result['context_omissions']['present'] is True


def test_insufficient_remaining_aggregate_rejects_oversized_proof(monkeypatch):
    monkeypatch.setattr(settings, 'llm_backend', 'openai')
    monkeypatch.setattr(settings, 'openai_proof_character_limit', 44_000)
    budget = ReviewBudget(max_prompt_chars=30_000)
    budget.reserve('d' * 10_000)
    assert proof_overflow_limit(budget, FIXED) == FIXED
    with pytest.raises(MandatoryContextOverflow):
        packed('x' * 23_000, overflow_limit=proof_overflow_limit(budget, FIXED))
    # The fixed stage cap does not grant remaining aggregate authority either.
    small = prompt(packed('x' * 20_000))
    assert len(small) < FIXED
    assert budget.assess(small, lane='investigation').reason == 'review_prompt_limit'
    with pytest.raises(BudgetExceeded):
        budget.reserve(small, lane='investigation')
    assert budget.calls == 1 and budget.prompt_chars == 10_000


def test_concurrent_overflow_packing_cannot_double_reserve_aggregate(monkeypatch):
    monkeypatch.setattr(settings, 'llm_backend', 'openai')
    monkeypatch.setattr(settings, 'openai_proof_character_limit', 44_000)
    budget = ReviewBudget(max_prompt_chars=40_000)
    barrier = Barrier(2)

    def attempt(_):
        allowance = proof_overflow_limit(budget, FIXED)
        request = prompt(packed('x' * 23_000, overflow_limit=allowance))
        advice = budget.assess(request, lane='investigation')
        barrier.wait(timeout=5)
        try:
            budget.reserve(request, lane='investigation')
        except BudgetExceeded:
            return allowance, advice.admissible, False, len(request)
        return allowance, advice.admissible, True, len(request)

    with ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = list(executor.map(attempt, range(2)))
    assert all(allowance == 40_000 and admitted for allowance, admitted, _, _ in outcomes)
    assert sorted(reserved for _, _, reserved, _ in outcomes) == [False, True]
    assert budget.calls == 1
    assert budget.prompt_chars == outcomes[0][3] < budget.max_prompt_chars


def test_character_overflow_does_not_grant_financial_authority(monkeypatch):
    monkeypatch.setattr(settings, 'llm_backend', 'openai')
    monkeypatch.setattr(settings, 'openai_proof_character_limit', 44_000)
    budget = ReviewBudget()
    request = prompt(packed('x' * 23_000,
                            overflow_limit=proof_overflow_limit(budget, FIXED)))
    assert FIXED < len(request) < 44_000
    gateway = AIGateway()
    ledger = SpendLedger(0, {'engineering': 0}, allow_estimates=True)
    monkeypatch.setattr(gateway, '_get_provider', lambda _: (openai_provider, 'gpt-6.2-sol'))
    monkeypatch.setattr(openai_provider, 'active_ledger', lambda: ledger)
    monkeypatch.setattr(openai_provider, '_api_key',
                        lambda _: pytest.fail('offline preflight must not access credentials'))
    monkeypatch.setattr(openai_provider, '_post',
                        lambda *args: pytest.fail('offline preflight must not transmit'))
    monkeypatch.setenv('OPENAI_SPEND_LANE', 'engineering')
    advice = gateway.assess_budget(request, budget=budget, max_tokens=1400)
    assert advice.admissible is False and advice.reason == 'spend_overall_limit'
    assert advice.estimated_nano > 0 and advice.headroom_nano == 0
    assert ledger.requests == budget.calls == budget.prompt_chars == 0
