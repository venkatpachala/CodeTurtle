"""Verified OpenAI Standard text rates and a non-exact input estimator.

Rates are nano-USD per token from the Standard table published at
https://developers.openai.com/api/docs/pricing on 2026-12-20.
Short rates apply through 272,000 input tokens. Above that, long rates
apply to every token in the request. Output price includes reasoning tokens.
Cache-write prices are the 30-minute and 12-hour Standard rates.

The byte divisor is not a tokenizer. Counts that use it stay estimated.
"""
from __future__ import annotations

LONG_INPUT_TOKENS = 272_000
# Published context window and maximums for the four GPT-6 text models below.
CONTEXT_WINDOW = 1_050_000
MAX_INPUT_TOKENS = 922_000
MAX_OUTPUT_TOKENS = 128_000

# (uncached input, cached input, output) nano-USD per token.
# $1 / 1M tokens = 1_000 nano-USD per token.
_SHORT = "short"
_LONG = "long"

RATES: dict[str, dict[str, tuple[int, int, int]]] = {
    "gpt-6.2-sol": {
        _SHORT: (2_000, 100, 10_000),
        _LONG: (4_000, 200, 15_000),
        "write30_short": (2_500,),
        "write12_short": (5_000,),
        "write30_long": (5_000,),
        "write12_long": (10_000,),
    },
    "gpt-6-luna": {
        _SHORT: (100, 10, 500),
        _LONG: (200, 20, 750),
        "write30_short": (125,),
        "write12_short": (250,),
        "write30_long": (250,),
        "write12_long": (500,),
    },
    "gpt-6.1-terra": {
        _SHORT: (1_000, 50, 5_000),
        _LONG: (2_000, 100, 7_500),
        "write30_short": (1_250,),
        "write12_short": (2_500,),
        "write30_long": (2_500,),
        "write12_long": (5_000,),
    },
    "gpt-6.3-astra": {
        _SHORT: (8_000, 400, 40_000),
        _LONG: (16_000, 800, 60_000),
        "write30_short": (10_000,),
        "write12_short": (20_000,),
        "write30_long": (20_000,),
        "write12_long": (40_000,),
    },
}

# Roles for this migration. Astra is priced so a request can be refused
# explicitly; it is not an authorized full-experiment model.
MODEL_ROLE = {
    "gpt-6.2-sol": "primary",
    "gpt-6-luna": "qualification",
    "gpt-6.1-terra": "comparison",
    "gpt-6.3-astra": "reference",
}

ALLOWED_EFFORT = frozenset({"low", "medium", "high", "xhigh", "max"})
# These models reject reasoning effort none. Luna is not documented as
# accepting none either for this integration, so none is never sent.
REFERENCE_MODELS = frozenset({"gpt-6.3-astra"})


def estimate_input_tokens(text: str) -> int:
    """Conservative-leaning estimate: one token per three UTF-8 bytes.

    This is not an upper bound and not an exact tokenizer count.
    """
    if not isinstance(text, str):
        raise TypeError("prompt must be text")
    return max(1, (len(text.encode("utf-8")) + 2) // 3)


def quote_nano(
    model: str,
    input_tokens: int,
    output_tokens: int,
    *,
    cached_tokens: int = 0,
    write_30m_tokens: int = 0,
    write_12h_tokens: int = 0,
) -> int:
    for name, value in (
        ("input_tokens", input_tokens),
        ("output_tokens", output_tokens),
        ("cached_tokens", cached_tokens),
        ("write_30m_tokens", write_30m_tokens),
        ("write_12h_tokens", write_12h_tokens),
    ):
        if type(value) is not int or value < 0:
            raise ValueError(f"invalid {name}")
    rates = RATES.get(model)
    if rates is None:
        raise ValueError(f"no verified Standard price for {model}")
    if cached_tokens + write_30m_tokens + write_12h_tokens > input_tokens:
        raise ValueError("cached reads and cache writes exceed input tokens")
    long = input_tokens > LONG_INPUT_TOKENS
    uncached_rate, cached_rate, output_rate = rates[_LONG if long else _SHORT]
    write_30 = rates["write30_long" if long else "write30_short"][0]
    write_12 = rates["write12_long" if long else "write12_short"][0]
    # Reads, writes and ordinary input are disjoint billing buckets.
    uncached = input_tokens - cached_tokens - write_30m_tokens - write_12h_tokens
    return (
        uncached * uncached_rate
        + cached_tokens * cached_rate
        + output_tokens * output_rate
        + write_30m_tokens * write_30
        + write_12h_tokens * write_12
    )


def nano_to_usd(nano: int) -> str:
    if type(nano) is not int or nano < 0:
        raise ValueError("invalid nano amount")
    whole, frac = divmod(nano, 1_000_000_000)
    return f"{whole}.{frac:09d}"
