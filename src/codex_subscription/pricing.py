"""Offline Standard API estimates, separate from subscription points and limits."""

from __future__ import annotations

# https://developers.openai.com/api/docs/pricing/ (Standard, USD per million tokens)
AS_OF = "2026-12-24"
SHORT_LIMIT = 272_000
FIELDS = ("input", "output", "cached", "write_30m", "write_12h")


def _rates(*values):
    return {tier: dict(zip(FIELDS, prices, strict=True))
            for tier, prices in (("short", values[:5]), ("long", values[5:]))}


STANDARD = {
    "gpt-6.3-astra": _rates(8.00, 40.00, 0.40, 10.00, 20.00,
                            16.00, 60.00, 0.80, 20.00, 40.00),
    "gpt-6.2-sol": _rates(2.00, 10.00, 0.10, 2.50, 5.00,
                          4.00, 15.00, 0.20, 5.00, 10.00),
    "gpt-6.1-terra": _rates(1.00, 5.00, 0.05, 1.25, 2.50,
                            2.00, 7.50, 0.10, 2.50, 5.00),
    "gpt-6-luna": _rates(0.10, 0.50, 0.01, 0.125, 0.25,
                         0.20, 0.75, 0.02, 0.25, 0.50),
    "gpt-6.2-astra": _rates(8.00, 40.00, 0.40, 10.00, 20.00,
                            16.00, 60.00, 0.80, 20.00, 40.00),
    "gpt-6-astra": _rates(10.00, 50.00, 1.00, 12.50, 25.00,
                          20.00, 75.00, 2.00, 25.00, 50.00),
    "gpt-6.1-sol": _rates(2.00, 10.00, 0.10, 2.50, 5.00,
                          4.00, 15.00, 0.20, 5.00, 10.00),
    "gpt-6-sol": _rates(2.00, 10.00, 0.20, 2.50, 5.00,
                        4.00, 15.00, 0.40, 5.00, 10.00),
    "gpt-5.6-sol": _rates(5.00, 30.00, 0.50, 6.25, 12.50,
                          10.00, 45.00, 1.00, 12.50, 25.00),
    "gpt-5.6-terra": _rates(2.00, 12.00, 0.20, 2.50, 5.00,
                            4.00, 18.00, 0.40, 5.00, 10.00),
    "gpt-5.6-luna": _rates(0.20, 1.20, 0.02, 0.25, 0.50,
                           0.40, 1.80, 0.04, 0.50, 1.00),
}

# Classify before aggregation. Bit 0 selects context length, bits 1 and 2
# isolate requests needing each optional write price. -1 means unpriceable.
PRICE_CLASS = f"""
CASE WHEN input_tokens IS NULL OR output_tokens IS NULL OR cached IS NULL
       OR cached + COALESCE(cache_write, 0) > input_tokens
       OR COALESCE(cache_write, 0) != COALESCE(write_30m, 0) + COALESCE(write_12h, 0)
     THEN -1
     ELSE (input_tokens > {SHORT_LIMIT}) + 2 * (COALESCE(write_30m, 0) > 0)
          + 4 * (COALESCE(write_12h, 0) > 0)
END
"""


def estimate(model, price_class, usage, overrides):
    """Price one homogeneous group. Negative savings mean writes cost more than reads saved."""
    tier = "long" if price_class & 1 else "short"
    price = overrides.get(model) or STANDARD.get(model, {}).get(tier)
    if price_class < 0 or not price:
        return {}
    reads = usage["cached"]
    savings = reads * (price["input"] - price["cached"])
    for key in ("write_30m", "write_12h"):
        if usage[key]:
            if price.get(key) is None:
                return {}
            savings -= usage[key] * (price[key] - price["input"])
    baseline = usage["input_tokens"] * price["input"] + usage["output_tokens"] * price["output"]
    return {"cost_usd": (baseline - savings) / 1e6, "savings_usd": savings / 1e6,
            "priced_tokens": usage["input_tokens"] + usage["output_tokens"]}
