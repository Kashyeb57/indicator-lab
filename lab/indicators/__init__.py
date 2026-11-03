"""Indicator registry.

Every indicator module exposes:
    DEFAULTS: dict                       default parameters
    GRID: dict[str, list]                parameter values to try when optimising
    compute(df, **params) -> DataFrame   the indicator lines (for plotting / Pine parity checks)
    signal(df, **params)  -> Series      target position after each bar close (1, 0, -1)

To add one: create lab/indicators/<name>.py with those four things and add it to REGISTRY.
"""
from . import adaptive_macd, sats, sats_pro, sma_cross

REGISTRY = {
    "sats_pro": sats_pro,     # improved SATS (long-only, wider bands, filters) — see PROGRESS.md
    "sats": sats,
    "adaptive_macd": adaptive_macd,  # Joyeb's Adaptive MACD Final (Inflection-Filtered)             # Self-Aware Trend System (WillyAlgoTrader) port
    "sma_cross": sma_cross,   # example/template
}


def get(name: str):
    try:
        return REGISTRY[name]
    except KeyError:
        raise KeyError(f"Unknown indicator '{name}'. Available: {list(REGISTRY)}") from None
