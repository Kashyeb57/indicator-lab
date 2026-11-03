"""0DTE option pricing model (Black-Scholes) for scoring scalp signals in option P&L.

This is a MODEL, not real option prices:
- Implied vol is estimated as iv_mult x recent realized volatility (no look-ahead), clipped.
  Real 0DTE IV has a smile/skew and moves intraday; we hold IV constant during a trade.
- Time to expiry counts trading minutes left until 16:00 (theta accelerates into the close).
- Costs: half the bid-ask spread on each side + commission per contract.
Use it to compare signals fairly; confirm with paper trading before trusting the dollar numbers.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.special import ndtr

MIN_PER_YEAR = 390 * 252

# typical 0DTE ATM half-spreads ($ per share) + commission ($0.65/contract = $0.0065/share)
COSTS = {"SPY": 0.01, "QQQ": 0.01, "IWM": 0.015}
COMMISSION = 0.0065


def bs_price(S, K, minutes_left, iv, call: bool):
    """Black-Scholes price per share (r = 0). Works on scalars or numpy arrays."""
    S = np.asarray(S, float); K = np.asarray(K, float)
    T = np.maximum(np.asarray(minutes_left, float), 0.5) / MIN_PER_YEAR   # floor: 30 seconds
    v = np.maximum(np.asarray(iv, float), 1e-4) * np.sqrt(T)
    d1 = (np.log(S / K) + 0.5 * v * v) / v
    d2 = d1 - v
    if call:
        return S * ndtr(d1) - K * ndtr(d2)
    return K * ndtr(-d2) - S * ndtr(-d1)


def minutes_to_close(ts: pd.Timestamp) -> float:
    close = ts.normalize() + pd.Timedelta(hours=16)
    return max((close - ts).total_seconds() / 60.0, 0.0)


def realized_iv(close_1m: pd.Series, lookback_min: int = 390 * 5, iv_mult: float = 1.15,
                floor: float = 0.08, cap: float = 1.0) -> pd.Series:
    """IV proxy per minute: iv_mult x annualized realized vol of the PREVIOUS lookback minutes."""
    r = np.log(close_1m).diff()
    # ignore overnight gaps (first bar of each day)
    first = close_1m.index.normalize() != pd.Series(close_1m.index.normalize(), index=close_1m.index).shift(1)
    r[first] = np.nan
    rv = r.rolling(lookback_min, min_periods=lookback_min // 3).std().shift(1) * np.sqrt(MIN_PER_YEAR)
    return (iv_mult * rv).clip(floor, cap)


def atm_strike(S: float, step: float = 1.0, otm: int = 0, call: bool = True) -> float:
    k = round(S / step) * step
    return k + otm * step if call else k - otm * step


def auto_strike_step(S: float) -> float:
    """Typical listed strike spacing near the money for single stocks."""
    return 0.5 if S < 25 else 1.0 if S < 200 else 2.5 if S < 500 else 5.0


def minutes_left_array(index: pd.DatetimeIndex, expiry: str = "0dte") -> np.ndarray:
    """Trading minutes until expiry for each bar. '0dte' = today's 16:00.
    'weekly' = this week's Friday 16:00 (holidays ignored; no decay counted over weekends)."""
    day = index.normalize()
    today = ((day + pd.Timedelta(hours=16)) - index).total_seconds().to_numpy() / 60.0
    if expiry == "0dte":
        return today
    if expiry == "weekly":
        days_after = np.clip(4 - index.weekday.to_numpy(), 0, 4)
        return today + 390.0 * days_after
    raise ValueError(expiry)
