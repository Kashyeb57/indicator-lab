"""SATS Pro — improved Self-Aware Trend System (research: research/sats_pro_*.py, PROGRESS.md).

Built on the faithful SATS port (lab/indicators/sats.py). Changes, all chosen on DEV data only:
1. Long-only: SELL flips only exit longs (the original's shorts lost money in every test).
2. Bands 1.5x wider, and efficiency-weighted ATR may no longer SHRINK bands in chop
   (in the original, chop made bands narrower -> whipsaws).
3. mode="core" (DEFAULT): every BUY flip is taken. mode="pro" adds entry filters
   (close > EMA(100), efficiency ratio >= 0.2). "pro" was the pre-registered primary but did worse
   on the holdout test than "core" (the filters were overfit), so "core" is the default — a choice
   made AFTER the holdout, so its real test is future/paper-trading data.
4. Trade management (use lab.exits.simulate with EXIT_RULES): stop from SATS, take a third at
   1R/2R/3R, stop to breakeven after TP1, timeout 100 bars, exit on SELL flip.
The original 0-100 score is dropped: it had no predictive value (see PROGRESS.md).
Verified useful on 1h and daily only. Every version (original included) lost on 15m and 5m.
"""
import numpy as np
import pandas as pd

from . import sats
from ..exits import ExitRules

DEFAULTS = {"mode": "core", "trend_len": 100, "er_min": 0.2, "band_scale": 1.5, "fix_no_chop_shrink": True}
GRID = {"mode": ["core", "pro"]}
COLORS = {"st_line": "#00E676"}
PANE = "price"
EXIT_RULES = dict(tp_r=(1.0, 2.0, 3.0), breakeven_after_tp1=True, timeout_bars=100, long_only=True)


def _core(df, **params):
    p = {**DEFAULTS, **params}
    r = sats._run(df, band_scale=p["band_scale"], fix_no_chop_shrink=p["fix_no_chop_shrink"])
    return p, r


def events(df: pd.DataFrame, **params) -> pd.DataFrame:
    """SATS flips with stop prices and an 'enter' flag (False = exit-only). Feed to lab.exits.simulate."""
    p, r = _core(df, **params)
    flip = (r["trend"] != r["trend"].shift(1)) & r["warm"]
    flip.iloc[0] = False
    ev = pd.DataFrame({"side": r["trend"][flip], "sl": r["sl"][flip]})
    enter = ev["side"] > 0
    if p["mode"] == "pro":
        ema = df["close"].ewm(span=p["trend_len"], adjust=False).mean()
        enter &= (df["close"] > ema)[ev.index] & (r["er"][ev.index] >= p["er_min"])
    ev["enter"] = enter.astype(bool)
    return ev


def exit_rules(**kw) -> ExitRules:
    return ExitRules(**{**EXIT_RULES, **kw})


def compute(df, **params):
    p, r = _core(df, **params)
    line = r["st_line"].where(r["warm"])
    return pd.DataFrame({"st_line": line,
                         "st_line_color": np.where(r["trend"] == 1, sats.COLORS["st_bull"], sats.COLORS["st_bear"])},
                        index=df.index)


def signal(df, **params):
    """Approximate position for the simple engine (long from an entered BUY until the SELL flip;
    ignores the TP/breakeven management — use lab.exits for the full model)."""
    ev = events(df, **params)
    pos = pd.Series(np.nan, index=df.index)
    pos.loc[ev.index[ev["side"] < 0]] = 0.0
    pos.loc[ev.index[(ev["side"] > 0) & ev["enter"]]] = 1.0
    return pos.ffill().fillna(0.0)


def markers(df, **params):
    ev = events(df, **params)
    rows = []
    in_trade = False
    for t, e in ev.iterrows():
        if e["side"] > 0 and e["enter"] and not in_trade:
            rows.append((t, "buy", "BUY")); in_trade = True
        elif e["side"] < 0 and in_trade:
            rows.append((t, "sell", "EXIT")); in_trade = False
    return pd.DataFrame(rows, columns=["time", "side", "text"])
