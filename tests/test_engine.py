"""Sanity tests for the engine. Run with:  python -m pytest -q"""
import numpy as np
import pandas as pd
import pytest

from lab import backtest, metrics
from lab.indicators import REGISTRY


def fake_bars(n=600, seed=0):
    rng = np.random.default_rng(seed)
    close = 100 * np.exp(np.cumsum(rng.normal(0.0003, 0.01, n)))
    open_ = np.r_[close[0], close[:-1]] * (1 + rng.normal(0, 0.002, n))
    idx = pd.date_range("2020-01-01", periods=n, freq="B")
    return pd.DataFrame({"open": open_, "high": np.maximum(open_, close) * 1.003,
                         "low": np.minimum(open_, close) * 0.997, "close": close,
                         "volume": 1e6}, index=idx)


def test_trades_next_bar_open():
    df = fake_bars(10)
    sig = pd.Series(0.0, index=df.index); sig.iloc[3] = 1.0      # signal on bar 3's close
    res = backtest.run(df, sig, fee_bps=0, slippage_bps=0)
    assert res.position.iloc[3] == 0 and res.position.iloc[4] == 1  # filled at bar 4's open
    assert res.trades.iloc[0]["entry_price"] == df["open"].iloc[4]


def test_buy_and_hold_matches_price():
    df = fake_bars()
    res = backtest.buy_and_hold(df, fee_bps=0, slippage_bps=0)
    # first signal is bar 0's close, so the fill is bar 1's open
    expected = df["open"].iloc[-1] / df["open"].iloc[1] - 1
    assert metrics.scorecard(res)["total_return_%"] == pytest.approx(100 * expected, rel=1e-9)


def test_costs_reduce_returns():
    df = fake_bars()
    ind = REGISTRY["sma_cross"]
    sig = ind.signal(df, **ind.DEFAULTS)
    free = metrics.scorecard(backtest.run(df, sig, fee_bps=0, slippage_bps=0))
    paid = metrics.scorecard(backtest.run(df, sig, fee_bps=5, slippage_bps=5))
    assert paid["total_return_%"] < free["total_return_%"]


@pytest.mark.parametrize("name", list(REGISTRY))
def test_no_lookahead(name):
    """Changing FUTURE prices must not change PAST signals."""
    ind = REGISTRY[name]
    df = fake_bars()
    cut = 400
    altered = df.copy()
    altered.iloc[cut:] *= 1.5
    a = ind.signal(df, **ind.DEFAULTS).iloc[:cut]
    b = ind.signal(altered, **ind.DEFAULTS).iloc[:cut]
    pd.testing.assert_series_equal(a, b, check_names=False)
