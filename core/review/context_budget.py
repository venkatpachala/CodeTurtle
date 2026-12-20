"""Character budget for packed model context.

The default matches the accepted semantic profile. A larger provider window
does not raise this budget unless the setting is changed.
"""
from __future__ import annotations


def context_character_limit() -> int:
    from config import settings
    return int(settings.context_character_limit)
