"""Character budget for packed model context.

The default matches the accepted semantic profile. A larger provider window
does not raise this budget unless the setting is changed.
"""
from __future__ import annotations


from core.review.budget import BudgetExceeded


class MandatoryContextOverflow(BudgetExceeded):
    """The required model-visible package cannot fit the character ceiling."""

    def __init__(self, size: int, limit: int):
        self.size, self.limit, self.excess = size, limit, size - limit
        super().__init__(f"mandatory context exceeds character limit ({size} > {limit})")


def proof_overflow_limit(budget, fixed_limit: int) -> int:
    from config import settings

    ceiling = settings.openai_proof_character_limit
    if settings.llm_backend != "openai" or ceiling is None or budget is None:
        return fixed_limit
    return max(fixed_limit, min(ceiling, budget.remaining_prompt_characters()))


def context_character_limit() -> int:
    from config import settings
    return int(settings.context_character_limit)
