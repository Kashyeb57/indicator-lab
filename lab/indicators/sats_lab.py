"""Experimental SATS chart comparison: best pooled DEV setting, not profitable.
Uses the existing WillyAlgoTrader SATS v1.12.0 Python port; no new parity claim.
"""
import numpy as np
import pandas as pd
from . import sats

DISPLAY_NAME = "SATS Lab (experimental)"
NOTE = ("Purple: tested SATS | Gray: original. ATR 21, band 2.25, "
        "efficiency ATR on, character flip on, 2-close confirmation. "
        "Tested on 3m; lost after assumed costs. Trend labels are not open trades.")
DEFAULTS = {**sats.DEFAULTS, "preset": "Custom", "atr_len": 21, "base_mult": 2.25,
            "er_len": 14, "rsi_len": 9, "sl_mult": 1.0, "confirm_bars": 2}
GRID = {}
PANE = "price"
COLORS = {"original": "#787b86", "tested": "#b388ff"}

def _params(params):
    return {**DEFAULTS, **params}

def _events(df, params):
    p = _params(params)
    r = sats._run(df, **p)
    tr = r.trend.to_numpy()
    flips = np.flatnonzero(np.r_[False, tr[1:] != tr[:-1]] & r.warm.to_numpy())
    duration = (pd.Timedelta(minutes=p['tf_minutes']) if p['tf_minutes']
                else df.index.to_series().diff().median())
    now = pd.Timestamp.now(tz='America/New_York')
    now = now.tz_localize(None) if df.index.tz is None else now.tz_convert(df.index.tz)
    positions = []
    for i in flips:
        j = i + int(p["confirm_bars"]) - 1
        if (j < len(tr) and df.index[j] + duration <= now
                and df.index[j].normalize() == df.index[i].normalize()
                and (tr[i:j+1] == tr[i]).all()
                and (p["min_score"] <= 0 or r.score.iloc[i] >= p["min_score"])):
            positions.append(j)
    return r, positions

def compute(df, **params):
    p = _params(params)
    base = sats._run(df)
    tested = sats._run(df, **p)
    return pd.DataFrame({"original": base.st_line.where(base.warm),
                         "tested": tested.st_line.where(tested.warm)}, index=df.index)

def signal(df, **params):
    r, positions = _events(df, params)
    out = pd.Series(np.nan, index=df.index)
    out.iloc[positions] = r.trend.iloc[positions].to_numpy()
    return out.ffill().fillna(0.0)

def markers(df, **params):
    r, positions = _events(df, params)
    directions = r.trend.iloc[positions].to_numpy()
    return pd.DataFrame({"time": df.index[positions],
                         "side": np.where(directions > 0, "buy", "sell"),
                         "text": np.where(directions > 0, "LAB BUY", "LAB SELL")})
