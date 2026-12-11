"""Noise-area intraday momentum ("Beat the Market", Zarattini, Aziz & Barbon 2024).

Rules as in the authors' published code (research/noise_area.py has the 1-minute research version):
  sigma(slot) = average |close/day_open - 1| at that time of day over the previous 14 sessions
  UB = max(day_open, prev_close) * (1 + sigma);  LB = min(day_open, prev_close) * (1 - sigma)
  Every 30 minutes from the open: LONG if close > UB and close > VWAP, SHORT if close < LB and
  close < VWAP, otherwise FLAT. Flat at the close.
Research status (research/noise_area_RESULT.md): QQQ passed a pre-registered 2024-2026 holdout in
SHARES (Sharpe 1.26); SPY and AMD did not; the option version lost on all three.

Works on any intraday bar size (1m-30m) with >= 15 sessions of history. The live chart computes it
from 30 days of 5-minute bars (SOURCE_TF) and draws it on whatever timeframe is shown.
"""
import numpy as np
import pandas as pd

DEFAULTS = {"lookback": 14, "band_mult": 1.0, "check_every": 30}
GRID = {"band_mult": [1.0]}
PANE = "price"
SOURCE_TF = "5m"
COLORS = {"upper_band": "#7E57C2", "lower_band": "#7E57C2", "vwap": "#FF9800"}


def compute_all(df: pd.DataFrame, lookback: int = 14, band_mult: float = 1.0, check_every: int = 30, **_) -> pd.DataFrame:
    idx = df.index
    day = idx.normalize()
    out = pd.DataFrame(index=idx, columns=["upper_band", "lower_band", "vwap", "signal"], dtype=float)
    if len(df) < 3 or (idx - day).max() == pd.Timedelta(0):      # daily or tiny data: not applicable
        out["signal"] = 0.0
        return out
    step = int(pd.Series(idx).diff().dropna().dt.total_seconds().median() // 60) or 1
    slot = (idx.hour * 60 + idx.minute - 570).to_numpy()
    d = df[["open", "high", "low", "close", "volume"]].astype(float).copy()
    d["slot"] = slot
    d["day_open"] = d.groupby(day)["open"].transform("first")
    d["move"] = (d["close"] / d["day_open"] - 1).abs()
    piv = d.pivot_table(index=day, columns="slot", values="move")
    sig = piv.rolling(lookback, min_periods=lookback - 1).mean().shift(1)     # previous sessions only
    sigma = sig.stack().reindex(pd.MultiIndex.from_arrays([day, d["slot"]])).to_numpy()
    prev_close = d.groupby(day)["close"].last().shift(1).reindex(day).to_numpy()
    up = np.maximum(d["day_open"].to_numpy(), prev_close) * (1 + band_mult * sigma)
    lo = np.minimum(d["day_open"].to_numpy(), prev_close) * (1 - band_mult * sigma)
    tp = (d["high"] + d["low"] + d["close"]) / 3
    vw = ((tp * d["volume"]).groupby(day).cumsum() / d["volume"].groupby(day).cumsum().replace(0, np.nan)).to_numpy()
    c = d["close"].to_numpy()
    raw = np.where((c > up) & (c > vw), 1.0, np.where((c < lo) & (c < vw), -1.0, 0.0))
    raw[np.isnan(up)] = 0.0
    check = ((slot + step) % check_every == 0)                     # bar that ENDS on a 30-minute mark
    s = pd.Series(np.where(check, raw, np.nan), index=idx)
    first = pd.Series(slot, index=idx) == pd.Series(slot, index=idx).groupby(day).transform("min")
    s[first & ~check] = 0.0
    s = s.groupby(day).ffill().fillna(0.0)
    last = pd.Series(slot, index=idx) == pd.Series(slot, index=idx).groupby(day).transform("max")
    s[last] = 0.0                                                  # flat into the close
    out["upper_band"], out["lower_band"], out["vwap"], out["signal"] = up, lo, vw, s.to_numpy()
    return out


def compute(df, **params):
    r = compute_all(df, **params)[["upper_band", "lower_band", "vwap"]]
    # live chart: hide the segment that would join one day's band to the next day's
    first = pd.Series(r.index.normalize(), index=r.index).diff().ne(pd.Timedelta(0)).to_numpy()
    for c in ["upper_band", "lower_band", "vwap"]:
        r[c + "_color"] = np.where(first, "rgba(0,0,0,0)", COLORS[c])
    return r


def signal(df, **params):
    return compute_all(df, **params)["signal"].astype(float)


def markers(df, **params):
    s = signal(df, **params)
    chg = s.diff().fillna(s)
    rows = []
    for t, new in s[chg != 0].items():
        prev = s.shift(1).get(t, 0.0)
        if new > 0:
            rows.append((t, "buy", "LONG"))
        elif new < 0:
            rows.append((t, "sell", "SHORT"))
        else:
            rows.append((t, "sell" if prev > 0 else "buy", "EXIT"))
    return pd.DataFrame(rows, columns=["time", "side", "text"])
