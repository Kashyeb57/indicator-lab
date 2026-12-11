"""SATS + Ultimate Smoother (Ehlers 2024) instead of the SuperSmoother - same rules as sats_ehlers_b1 (Joyeb, 2026-11-10).
DEV test (research/ehlers_lowlag.py): US 12/26 b1 34.2% hit +0.001R vs SuperSmoother 34.8% +0.016R. For viewing/comparison.
Original b1 notes:
Same as 'sats_ehlers' (default unchanged) but also keeps a SATS signal when the SuperSmoother 12/26 slope turned
the same way on the bar just before it (e.g. MU 2026-11-04 10:21 SELL: SS/MACD turned at 10:18).
Research: research/ss_window.py ('1 bar before or same'): DEV hit 34.8% vs 35.0% same bar.
"""
from . import sats_ehlers as _base

DISPLAY_NAME = "SATS + Ultimate Smoother (same bar or 1 before)"
DEFAULTS = {**_base.DEFAULTS, "before": 1, "open_cont": 0, "day_start": 1, "kind": "us"}   # fresh start each day (Joyeb 11-05)
GRID = {}
PANE = _base.PANE
PANE_SPLIT = _base.PANE_SPLIT
LINE_PANES = _base.LINE_PANES
LINE_TYPES = _base.LINE_TYPES
LINE_STYLES = _base.LINE_STYLES
LINE_WIDTHS = _base.LINE_WIDTHS
COLORS = _base.COLORS
NOTE = ("ULTIMATE SMOOTHER version (Ehlers 2024, less lag). SATS BUY/SELL shown when the Ultimate Smoother turns the same way on that bar OR 1 bar before. Grey dot = SATS "
        "flipped but the filter dropped it (signal goes FLAT if it was against your position). 'SELL day' / 'BUY day' = "
        "fresh start each day: SATS direction from yesterday + first of the first 2 candles whose colour agrees + SuperSmoother "
        "pointing the same way (held 2024+ on price, NOT on options). "
        "Lower pane = Ultimate Smoother 12/26 oscillator, thin yellow line = its slope turn.")


def compute(df, **params):
    return _base.compute(df, **{**DEFAULTS, **params})


def signal(df, **params):
    return _base.signal(df, **{**DEFAULTS, **params})


def markers(df, **params):
    return _base.markers(df, **{**DEFAULTS, **params})

