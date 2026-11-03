"""Backtest engine.

Rule that prevents look-ahead bias:
    A signal computed on bar t's CLOSE is executed at bar t+1's OPEN.

`signal` is the target position after each bar closes: 1 = long, 0 = flat, -1 = short
(fractions like 0.5 are allowed for partial sizing).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd


@dataclass
class Result:
    equity: pd.Series            # account value over time
    returns: pd.Series           # per-bar strategy returns (after costs)
    position: pd.Series          # position held during each bar
    trades: pd.DataFrame         # one row per round trip
    params: dict = field(default_factory=dict)


def run(df: pd.DataFrame, signal: pd.Series, fee_bps: float = 1.0,
        slippage_bps: float = 2.0, initial_capital: float = 10_000.0,
        params: dict | None = None) -> Result:
    """Simulate trading `signal` on bars `df` (needs an 'open' column).

    fee_bps / slippage_bps are charged per unit of position change, in basis points
    (1 bp = 0.01%). Going long->short is 2 units of change, so it pays double.
    """
    signal = signal.reindex(df.index).fillna(0.0).astype(float)
    opens = df["open"].astype(float)

    # Position held during bar t was decided at the close of bar t-1, filled at open t.
    position = signal.shift(1).fillna(0.0)
    # Return earned while holding through bar t: open[t] -> open[t+1].
    bar_ret = (opens.shift(-1) / opens - 1.0).fillna(0.0)

    turnover = position.diff().abs().fillna(position.abs())
    cost = turnover * (fee_bps + slippage_bps) / 10_000.0

    strat_ret = position * bar_ret - cost
    equity = initial_capital * (1.0 + strat_ret).cumprod()

    return Result(equity=equity, returns=strat_ret, position=position,
                  trades=_trades(position, opens, fee_bps + slippage_bps),
                  params=params or {})


def _trades(position: pd.Series, opens: pd.Series, cost_bps: float) -> pd.DataFrame:
    """Turn the position series into a list of round-trip trades."""
    rows = []
    pos = position.to_numpy()
    px = opens.to_numpy()
    idx = position.index
    entry_i = None
    for i in range(len(pos)):
        prev = pos[i - 1] if i > 0 else 0.0
        if pos[i] != prev:
            if entry_i is not None and prev != 0:          # close the open trade
                rows.append(_trade_row(idx, px, entry_i, i, prev, cost_bps))
                entry_i = None
            if pos[i] != 0:                                 # open a new one
                entry_i = i
    if entry_i is not None:                                 # still open at the end
        rows.append(_trade_row(idx, px, entry_i, len(pos) - 1, pos[entry_i], cost_bps))
    cols = ["entry_time", "exit_time", "side", "entry_price", "exit_price", "bars", "return"]
    return pd.DataFrame(rows, columns=cols)


def _trade_row(idx, px, i0, i1, size, cost_bps):
    gross = (px[i1] / px[i0] - 1.0) * np.sign(size)
    net = gross - 2 * abs(size) * cost_bps / 10_000.0
    return [idx[i0], idx[i1], "long" if size > 0 else "short", px[i0], px[i1], i1 - i0, net]


def buy_and_hold(df: pd.DataFrame, **kw) -> Result:
    """Benchmark: be long from the first bar to the last."""
    return run(df, pd.Series(1.0, index=df.index), **kw)
