"""0DTE scalp signal generators (calls = +1, puts = -1) on 1-minute data.

Every generator takes a 1-minute OHLCV frame (regular session, many days) and returns events:
    time  = DECISION time = the moment the signal bar has closed (entry at that minute's open)
    side  = +1 call / -1 put
    atr   = ATR of the signal timeframe (for stop/target distances)
Bars of timeframe tf are labeled by their START, so a bar starting at 10:00 on 3m closes at 10:03.
No look-ahead: everything uses data up to the signal bar's close.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .indicators import sats


# ---------------------------------------------------------------- helpers
def resample(df1: pd.DataFrame, tf: int) -> pd.DataFrame:
    if tf == 1:
        return df1.copy()
    g = df1.groupby(df1.index.normalize())
    parts = []
    for _, d in g:
        r = d.resample(f"{tf}min", origin=d.index[0].normalize() + pd.Timedelta(hours=9, minutes=30)).agg(
            {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()
        parts.append(r)
    return pd.concat(parts)


def atr(df, n=14):
    pc = df["close"].shift(1)
    tr = pd.concat([df["high"] - df["low"], (df["high"] - pc).abs(), (df["low"] - pc).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False).mean()


def vwap(df):
    day = df.index.normalize()
    tp = (df["high"] + df["low"] + df["close"]) / 3
    pv = (tp * df["volume"]).groupby(day).cumsum()
    vv = df["volume"].groupby(day).cumsum().replace(0, np.nan)
    return pv / vv


def _events(bars, mask_long, mask_short, tf, a):
    t = bars.index + pd.Timedelta(minutes=tf)
    ev = pd.DataFrame({"time": t, "side": 0, "atr": a.to_numpy()}, index=bars.index)
    ev.loc[mask_long.fillna(False).to_numpy(), "side"] = 1
    ev.loc[mask_short.fillna(False).to_numpy(), "side"] = -1
    ev = ev[ev["side"] != 0]
    # don't use a signal bar that closes after 15:59 (bar would end in the next session)
    ev = ev[ev["time"].dt.normalize() == ev.index.normalize()]
    return ev.reset_index(drop=True)


def _filters(bars, longs, shorts, vwap_side=False, trend_len=0):
    if vwap_side:
        vw = vwap(bars)
        longs &= bars["close"] > vw
        shorts &= bars["close"] < vw
    if trend_len:
        e = bars["close"].ewm(span=trend_len, adjust=False).mean()
        longs &= bars["close"] > e
        shorts &= bars["close"] < e
    return longs, shorts


# ---------------------------------------------------------------- strategies
def sats_flips(df1, tf=3, pro=False, vwap_side=False, trend_len=0):
    """SATS flips: BUY -> call, SELL -> put. pro=True uses the SATS Pro band fixes (1.5x, no chop shrink)."""
    bars = resample(df1, tf)
    kw = dict(band_scale=1.5, fix_no_chop_shrink=True) if pro else {}
    r = sats._run(bars, tf_minutes=tf, **kw)
    flip = (r["trend"] != r["trend"].shift(1)) & r["warm"]
    longs = flip & (r["trend"] == 1)
    shorts = flip & (r["trend"] == -1)
    longs, shorts = _filters(bars, longs, shorts, vwap_side, trend_len)
    return _events(bars, longs, shorts, tf, atr(bars))


def orb(df1, range_min=15, tf=1, vwap_side=True):
    """Opening-range breakout: first close above the opening-range high -> call, below the low -> put.
    At most one call and one put per day."""
    bars = resample(df1, tf)
    day = bars.index.normalize()
    start = day + pd.Timedelta(hours=9, minutes=30)
    in_range = bars.index < start + pd.Timedelta(minutes=range_min)
    hi = bars["high"].where(in_range).groupby(day).transform("max")
    lo = bars["low"].where(in_range).groupby(day).transform("min")
    after = ~in_range
    up = after & (bars["close"] > hi)
    dn = after & (bars["close"] < lo)
    first_up = up & (up.groupby(day).cumsum() == 1)
    first_dn = dn & (dn.groupby(day).cumsum() == 1)
    first_up, first_dn = _filters(bars, first_up, first_dn, vwap_side, 0)
    # ATR: opening range height is the natural unit for ORB targets
    a = (hi - lo).clip(lower=atr(bars) * 0.5)
    return _events(bars, first_up, first_dn, tf, a)


def vwap_pullback(df1, tf=3, ema_fast=9, ema_slow=20, slope_min=30):
    """Trend pullback: price above a RISING VWAP and above EMA20; bar dips to/below EMA20 then closes
    back above EMA9 -> call. Mirror for puts."""
    bars = resample(df1, tf)
    vw = vwap(bars)
    day = bars.index.normalize()
    n = max(slope_min // tf, 1)
    vslope = vw - vw.groupby(day).shift(n)
    ef = bars["close"].ewm(span=ema_fast, adjust=False).mean()
    es = bars["close"].ewm(span=ema_slow, adjust=False).mean()
    up_trend = (bars["close"] > vw) & (vslope > 0) & (ef > es)
    dn_trend = (bars["close"] < vw) & (vslope < 0) & (ef < es)
    longs = up_trend & (bars["low"] <= es) & (bars["close"] > ef) & (bars["close"] > bars["open"])
    shorts = dn_trend & (bars["high"] >= es) & (bars["close"] < ef) & (bars["close"] < bars["open"])
    return _events(bars, longs, shorts, tf, atr(bars))


def momentum_breakout(df1, tf=3, lookback=20, vol_z=1.0):
    """New `lookback`-bar closing high with above-normal volume, on the right side of VWAP -> call; mirror."""
    bars = resample(df1, tf)
    vw = vwap(bars)
    hh = bars["high"].rolling(lookback).max().shift(1)
    ll = bars["low"].rolling(lookback).min().shift(1)
    v = bars["volume"]
    z = (v - v.rolling(50).mean()) / v.rolling(50).std()
    longs = (bars["close"] > hh) & (z > vol_z) & (bars["close"] > vw)
    shorts = (bars["close"] < ll) & (z > vol_z) & (bars["close"] < vw)
    return _events(bars, longs, shorts, tf, atr(bars))


STRATEGIES = {
    "sats_orig_3m":        lambda d: sats_flips(d, 3),
    "sats_orig_3m_vwap":   lambda d: sats_flips(d, 3, vwap_side=True),
    "sats_pro_3m":         lambda d: sats_flips(d, 3, pro=True),
    "sats_pro_3m_vwap":    lambda d: sats_flips(d, 3, pro=True, vwap_side=True),
    "sats_pro_5m_vwap":    lambda d: sats_flips(d, 5, pro=True, vwap_side=True),
    "orb15":               lambda d: orb(d, 15),
    "orb30":               lambda d: orb(d, 30),
    "orb15_novwap":        lambda d: orb(d, 15, vwap_side=False),
    "vwap_pullback_3m":    lambda d: vwap_pullback(d, 3),
    "vwap_pullback_5m":    lambda d: vwap_pullback(d, 5),
    "momo_breakout_3m":    lambda d: momentum_breakout(d, 3),
    "momo_breakout_5m":    lambda d: momentum_breakout(d, 5),
}
