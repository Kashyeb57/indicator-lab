"""SATS + velocity/volume filter (research/qv3_combos.py, research/qv3_options.py).

Shows the original SATS line and signals, but only CONFIRMS a SATS BUY/SELL when, on the signal bar:
  1. EMA-9 velocity agrees and is strong: (EMA9 - EMA9[2]) / 2  >  0.3 x ATR(14)   (SELL: < -0.3 x ATR)
     (= Quant Velocity's "velocity", scaled by volatility instead of price ticks)
  2. volume > 20-bar average volume
  3. the signal bar closes between 09:45 and 15:25 (the window the research measured; opening-bell
     signals look "fast" only because of the overnight gap)
Signals that fail are drawn as small grey dots ("skipped").

Research (SATS 3m signals, SPY QQQ IWM MU AMD, 2019-2023): confirmed signals won 39.2% vs 34.1% for all
SATS signals (target 1.5 ATR before stop 1 ATR within 30 min), better on 5/5 symbols and 5/5 years,
but only ~1 signal per 3 days per symbol, and modeled 0DTE/weekly option scalps STILL LOST on every
symbol (about -$3.7 per contract vs -$5.4 unfiltered). Fewer, better trades, not a profitable system.
"""
import numpy as np
import pandas as pd

from . import sats

DISPLAY_NAME = "SATS + velocity/volume filter"
NOTE = ("✓ = SATS signal with strong EMA-9 velocity (>0.3 ATR), above-average volume, 09:45-15:25. Grey dot = skipped. "
        "Tested 2019-2023: 39% vs 34% win, but option scalps still lost.")
DEFAULTS = {"vel_atr_min": 0.3, "vol_len": 20, "atr_len": 14, "window": ("09:45", "15:25")}
GRID = {"vel_atr_min": [0.2, 0.3]}
PANE = "price"
COLORS = sats.COLORS
SKIP_COLOR = "#5d606b"


def _frame(df, vel_atr_min=0.3, vol_len=20, atr_len=14, window=("09:45", "15:25"), **_):
    r = sats._run(df)
    c = df["close"]
    e9 = c.ewm(span=9, adjust=False).mean()
    pc = c.shift(1)
    tr = pd.concat([df["high"] - df["low"], (df["high"] - pc).abs(), (df["low"] - pc).abs()], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1 / atr_len, adjust=False).mean()
    vel_atr = ((e9 - e9.shift(2)) / 2) / atr
    vol_ok = df["volume"] > df["volume"].rolling(vol_len).mean()
    flip = (r["trend"] != r["trend"].shift(1)) & r["warm"]
    flip.iloc[0] = False
    ok = flip & vol_ok & np.where(r["trend"] > 0, vel_atr > vel_atr_min, vel_atr < -vel_atr_min)
    step = pd.Series(df.index).diff().median()
    step = step if pd.notna(step) and step < pd.Timedelta(hours=1) else pd.Timedelta(0)
    closes = df.index + step                                  # decision time = bar close
    mins = closes.hour * 60 + closes.minute
    lo, hi = [int(a) * 60 + int(b) for a, b in (w.split(":") for w in window)]
    if step > pd.Timedelta(0):                                # intraday charts only
        ok &= (mins >= lo) & (mins <= hi)
    return r, flip, ok.astype(bool), vel_atr


def compute(df, **params):
    return sats.compute(df)


def signal(df, **params):
    """LONG/SHORT only while the current SATS trend started with a confirmed signal; otherwise flat."""
    r, flip, ok, _ = _frame(df, **{**DEFAULTS, **params})
    start_ok = pd.Series(np.where(flip, ok, np.nan), index=df.index).ffill().fillna(0).astype(bool)
    return (r["trend"].astype(float) * start_ok).where(r["warm"], 0.0)


def markers(df, **params):
    r, flip, ok, vel = _frame(df, **{**DEFAULTS, **params})
    rows = []
    for t in df.index[flip.to_numpy()]:
        buy = r.at[t, "trend"] > 0
        side = "buy" if buy else "sell"
        if ok.at[t]:
            rows.append((t, side, ("BUY " if buy else "SELL ") + f"{r.at[t, 'score']:.0f} ✓", None))
        else:
            rows.append((t, side, "", SKIP_COLOR))
    return pd.DataFrame(rows, columns=["time", "side", "text", "color"])
