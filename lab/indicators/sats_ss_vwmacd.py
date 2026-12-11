"""SATS + SuperSmoother + Volume-Weighted MACD (Joyeb, 2026-11-04: 'price can be manipulated, volume can't').

A SATS BUY/SELL is shown only when, on the SATS bar or the bar before:
  1. the SuperSmoother 12/26 price oscillator turns the same way (as in sats_ehlers_b1), AND
  2. the Volume-Weighted MACD turns the same way: VWMA(12) - VWMA(26), where VWMA = sum(close*vol)/sum(vol).
     Bars with big volume pull it more, so a turn needs volume behind it, not just a price wiggle.
Lower pane: VW-MACD (teal) + thin teal lines at its turns; SuperSmoother (purple) + thin purple lines at its turns.
Research: research/volume_flow.py (DEV 2019-2023): best of OBV, A/D, VW-MACD, CMF, Force.
"""
import numpy as np
import pandas as pd

from . import sats, sats_ehlers

DISPLAY_NAME = "SATS + SuperSmoother + volume-weighted MACD"
DEFAULTS = {"ss_fast": 12, "ss_slow": 26, "vw_fast": 12, "vw_slow": 26, "before": 1}
GRID = {}
PANE = "price"
PANE_SPLIT = 0.58
LINE_PANES = {k: "lower" for k in ("zero", "ss_turn", "vw_turn", "ss_osc", "vwmacd")}
LINE_TYPES = {"ss_turn": "vline", "vw_turn": "vline"}
LINE_STYLES = {"zero": 2}
LINE_WIDTHS = {"zero": 1}
COLORS = {**sats.COLORS, "zero": "rgba(120,123,134,0.5)", "ss_osc": "#B388FF", "ss_turn": "#B388FF",
          "vwmacd": "#26C6DA", "vw_turn": "#26C6DA"}
NOTE = ("SATS BUY/SELL only when the SuperSmoother (purple) AND the volume-weighted MACD (teal) both turn the same way "
        "on that bar or 1 bar before. Volume must back the turn.")


def _vwmacd(df, p):
    c, v = df["close"], df["volume"].astype(float)
    vwma = lambda n: (c * v).rolling(n, min_periods=1).sum() / v.rolling(n, min_periods=1).sum().replace(0, np.nan)
    return (vwma(p["vw_fast"]) - vwma(p["vw_slow"])).ffill()


def _turns(o):
    sl = o.diff()
    return ((sl > 0) & (sl.shift(1) <= 0)).fillna(False), ((sl < 0) & (sl.shift(1) >= 0)).fillna(False)


def compute(df: pd.DataFrame, **params) -> pd.DataFrame:
    p = {**DEFAULTS, **params}
    out = sats.compute(df)
    so, su, sd = sats_ehlers._turns(df, kind="ss", fast=p["ss_fast"], slow=p["ss_slow"])
    vw = _vwmacd(df, p); vu, vd = _turns(vw)
    out["zero"] = 0.0
    out["ss_turn"] = so.where(su | sd)
    out["vw_turn"] = vw.where(vu | vd)
    out["ss_osc"] = so
    out["vwmacd"] = vw
    return out


def _kept_events(df, **params):
    p = {**DEFAULTS, **params}
    r, ev = sats._signals(df)
    if not len(ev):
        return ev
    _, su, sd = sats_ehlers._turns(df, kind="ss", fast=p["ss_fast"], slow=p["ss_slow"])
    vu, vd = _turns(_vwmacd(df, p))
    k = int(p["before"]) + 1
    win = lambda s: (s.astype(float).rolling(k, min_periods=1).max() > 0).reindex(ev.index).fillna(False).to_numpy()
    t = ev["trend"].to_numpy()
    ok = np.where(t == 1, win(su) & win(vu), win(sd) & win(vd))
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
