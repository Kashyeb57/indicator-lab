"""SATS + SuperSmoother + Adaptive MACD — all three on the SAME bar (Joyeb, 2026-11-04).

A SATS BUY/SELL is shown only when, on that same 3m bar:
  - the SuperSmoother 12/26 oscillator slope turns the same way, AND
  - Joyeb's Adaptive MACD (TradingView inputs: 12/26/9 EMA, inflection 0.065 ...) slope turns the same way.
Lower pane: his Adaptive MACD exactly as in 'sats_macd' (yellow lines = MACD slope turns, squares, dots,
cross triangles, histogram) + the SuperSmoother oscillator in purple with purple thin lines at its turns.
Research: research/ss_macd_combo.py (DEV 2019-2023).
"""
import numpy as np
import pandas as pd

from . import sats, sats_ehlers, sats_macd

DISPLAY_NAME = "SATS + SuperSmoother + Adaptive MACD"
DEFAULTS = {**sats_macd.DEFAULTS, "ss_fast": 12, "ss_slow": 26}
GRID = {}
PANE = "price"
PANE_SPLIT = sats_macd.PANE_SPLIT
LINE_PANES = {**sats_macd.LINE_PANES, "ss_turn": "lower", "ss_osc": "lower"}
LINE_SCALES = sats_macd.LINE_SCALES
LINE_TYPES = {**sats_macd.LINE_TYPES, "ss_turn": "vline"}
LINE_STYLES = sats_macd.LINE_STYLES
LINE_WIDTHS = sats_macd.LINE_WIDTHS
COLORS = {**sats_macd.COLORS, "ss_osc": "#B388FF", "ss_turn": "#B388FF"}
NOTE = ("SATS BUY/SELL only when SuperSmoother (purple) AND Adaptive MACD (yellow lines) both turn the same way "
        "on that same bar. Lower pane = your Adaptive MACD + SuperSmoother.")


def _macd_p(params):
    p = {**DEFAULTS, **params}
    return {k: v for k, v in p.items() if k in sats_macd.DEFAULTS}


def _ss_p(params):
    p = {**DEFAULTS, **params}
    return {"kind": "ss", "fast": p["ss_fast"], "slow": p["ss_slow"]}


def compute(df: pd.DataFrame, **params) -> pd.DataFrame:
    out = sats_macd.compute(df, **_macd_p(params))
    o, up, dn = sats_ehlers._turns(df, **_ss_p(params))
    out["ss_turn"] = o.where(up | dn)
    out["ss_osc"] = o
    return out


def _kept_events(df, **params):
    r, ev = sats._signals(df)
    if not len(ev):
        return ev
    _, su, sd = sats_ehlers._turns(df, **_ss_p(params))
    sl = sats_macd._macd(df, **_macd_p(params))["slope"]
    mu = (sl > 0) & (sl.shift(1) <= 0); md = (sl < 0) & (sl.shift(1) >= 0)
    t = ev["trend"].to_numpy()
    g = lambda s: s.reindex(ev.index).fillna(False).to_numpy().astype(bool)
    ok = np.where(t == 1, g(su) & g(mu), g(sd) & g(md))
    return ev[ok]


def signal(df: pd.DataFrame, **params) -> pd.Series:
    ev = _kept_events(df, **params)
    pos = pd.Series(np.nan, index=df.index)
    if len(ev):
        pos.loc[ev.index] = ev["trend"].astype(float).to_numpy()
    return pos.ffill().fillna(0.0)


def markers(df: pd.DataFrame, **params) -> pd.DataFrame:
    ev = _kept_events(df, **params)
    return pd.DataFrame({
        "time": ev.index,
        "side": np.where(ev["trend"] == 1, "buy", "sell"),
        "text": [("BUY " if t == 1 else "SELL ") + f"{s:.0f}" for t, s in zip(ev["trend"], ev["score"])],
    })


def osc_markers(df: pd.DataFrame, **params) -> pd.DataFrame:
    return sats_macd.osc_markers(df, **_macd_p(params))
