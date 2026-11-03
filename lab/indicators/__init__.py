"""Indicator registry.

Every indicator module exposes:
    DEFAULTS: dict                       default parameters
    GRID: dict[str, list]                parameter values to try when optimising
    compute(df, **params) -> DataFrame   the indicator lines (for plotting / Pine parity checks)
    signal(df, **params)  -> Series      target position after each bar close (1, 0, -1)

To add one: create lab/indicators/<name>.py with those four things and add it to REGISTRY.
"""
from . import sma_cross

REGISTRY = {
    "sma_cross": sma_cross,   # example/template — replace with your own indicators
}


def get(name: str):
    try:
        return REGISTRY[name]
    except KeyError:
        raise KeyError(f"Unknown indicator '{name}'. Available: {list(REGISTRY)}") from None
