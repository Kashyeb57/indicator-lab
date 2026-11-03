"""Parameter search and walk-forward testing.

grid_search  : try every parameter combo on one data slice (in-sample).
walk_forward : repeatedly tune on a training window, then trade the NEXT unseen
               window with the winning params. Stitching those unseen windows together
               gives an honest out-of-sample result — the number to trust.
"""
from __future__ import annotations

import itertools

import pandas as pd

from . import backtest
from .metrics import scorecard


def _combos(grid: dict) -> list[dict]:
    keys = list(grid)
    return [dict(zip(keys, vals)) for vals in itertools.product(*grid.values())]


def grid_search(df, indicator, grid=None, objective="sharpe", periods_per_year=252,
                base_params=None, **bt_kw) -> pd.DataFrame:
    grid = grid or indicator.GRID
    rows = []
    for combo in _combos(grid):
        params = {**indicator.DEFAULTS, **(base_params or {}), **combo}
        res = backtest.run(df, indicator.signal(df, **params), params=params, **bt_kw)
        rows.append({**combo, **scorecard(res, periods_per_year)})
    return pd.DataFrame(rows).sort_values(objective, ascending=False, ignore_index=True)


def walk_forward(df, indicator, train_bars=756, test_bars=252, grid=None,
                 objective="sharpe", periods_per_year=252, min_trades=3, **bt_kw):
    """Returns (out_of_sample_Result, table_of_chosen_params_per_window)."""
    windows, oos_returns, oos_pos = [], [], []
    start = 0
    while start + train_bars + test_bars <= len(df):
        train = df.iloc[start:start + train_bars]
        table = grid_search(train, indicator, grid, objective, periods_per_year, **bt_kw)
        ok = table[table["trades"] >= min_trades]
        best = (ok if len(ok) else table).iloc[0]
        params = {**indicator.DEFAULTS, **{k: best[k] for k in (grid or indicator.GRID)}}
        params = {k: (int(v) if isinstance(v, float) and v.is_integer() else v) for k, v in params.items()}

        # Compute the signal with history included (indicators need warm-up), then trade only the test slice.
        hist = df.iloc[:start + train_bars + test_bars]
        sig = indicator.signal(hist, **params)
        test_idx = df.index[start + train_bars:start + train_bars + test_bars]
        res = backtest.run(hist, sig, **bt_kw)
        oos_returns.append(res.returns.loc[test_idx])
        oos_pos.append(res.position.loc[test_idx])
        windows.append({"test_start": test_idx[0], "test_end": test_idx[-1],
                        "train_" + objective: best[objective],
                        "test_" + objective: scorecard(_slice(res, test_idx), periods_per_year)[objective],
                        **{k: params[k] for k in (grid or indicator.GRID)}})
        start += test_bars

    if not oos_returns:
        raise ValueError("Not enough bars for one train+test window; lower train_bars/test_bars.")
    r = pd.concat(oos_returns)
    pos = pd.concat(oos_pos)
    eq = bt_kw.get("initial_capital", 10_000.0) * (1 + r).cumprod()
    trades = backtest._trades(pos, df["open"].loc[pos.index],
                              bt_kw.get("fee_bps", 1.0) + bt_kw.get("slippage_bps", 2.0))
    return backtest.Result(eq, r, pos, trades), pd.DataFrame(windows)


def _slice(res, idx):
    r = res.returns.loc[idx]
    pos = res.position.loc[idx]
    return backtest.Result((1 + r).cumprod(), r, pos,
                           res.trades[(res.trades.entry_time >= idx[0]) & (res.trades.entry_time <= idx[-1])])
