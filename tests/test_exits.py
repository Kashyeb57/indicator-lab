import numpy as np
import pandas as pd
import pytest

from lab.exits import ExitRules, simulate

FREE = dict(fee_bps=0, slippage_bps=0)


def bars(rows):
    idx = pd.date_range("2026-01-05 09:30", periods=len(rows), freq="1h")
    return pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=idx).assign(volume=1.0)


def ev(df, i, side, sl):
    return pd.DataFrame({"side": [side], "sl": [sl]}, index=[df.index[i]])


def test_all_targets_hit_gives_2R():
    df = bars([(100, 100, 100, 100), (100, 101, 99.5, 101), (101, 102.1, 100.5, 102), (102, 103.5, 101.5, 103), (103, 103, 103, 103)])
    res = simulate(df, ev(df, 0, 1, 99.0), ExitRules(**FREE))     # entry 100 at bar1 open, risk 1
    t = res.trades.iloc[0]
    assert t["R"] == pytest.approx((1 + 2 + 3) / 3)
    assert t["reason"] == "target"


def test_stop_gives_minus_1R():
    df = bars([(100, 100, 100, 100), (100, 100.5, 98.8, 99), (99, 99, 99, 99)])
    t = simulate(df, ev(df, 0, 1, 99.0), ExitRules(**FREE)).trades.iloc[0]
    assert t["R"] == pytest.approx(-1.0) and t["reason"] == "stop"


def test_stop_wins_when_bar_touches_both():
    df = bars([(100, 100, 100, 100), (100, 101.5, 98.5, 100), (100, 100, 100, 100)])
    t = simulate(df, ev(df, 0, 1, 99.0), ExitRules(**FREE)).trades.iloc[0]
    assert t["R"] == pytest.approx(-1.0)


def test_gap_through_stop_fills_at_open():
    df = bars([(100, 100, 100, 100), (100, 100.2, 99.6, 100), (97, 97.5, 96, 97)])
    t = simulate(df, ev(df, 0, 1, 99.0), ExitRules(**FREE)).trades.iloc[0]
    assert t["exit_price"] == 97 and t["R"] == pytest.approx(-3.0)


def test_short_and_breakeven():
    df = bars([(100, 100, 100, 100), (100, 100.5, 98.9, 99), (99, 101.2, 98.5, 100), (100, 100, 100, 100)])
    t = simulate(df, ev(df, 0, -1, 101.0), ExitRules(breakeven_after_tp1=True, **FREE)).trades.iloc[0]
    # TP1 at 99 (1R) takes a third, then stop moved to 100 and hit: 1/3*1 + 2/3*0
    assert t["R"] == pytest.approx(1 / 3)


def test_opposite_signal_exits_at_next_open_and_reverses():
    df = bars([(100, 100, 100, 100), (100, 100.5, 99.5, 100), (100.2, 100.5, 99.8, 100.1), (100.4, 100.6, 100, 100.3), (100.3, 100.3, 100.3, 100.3)])
    e = pd.concat([ev(df, 0, 1, 95.0), ev(df, 2, -1, 105.0)])
    res = simulate(df, e, ExitRules(**FREE))
    first, second = res.trades.iloc[0], res.trades.iloc[1]
    assert first["reason"] == "opposite" and first["exit_price"] == 100.4
    assert second["side"] == "short" and second["entry_price"] == 100.4


def test_long_only_ignores_shorts_but_exits():
    df = bars([(100, 100, 100, 100), (100, 100.5, 99.5, 100), (100.2, 100.5, 99.8, 100.1), (100.4, 100.6, 100, 100.3)])
    e = pd.concat([ev(df, 0, 1, 95.0), ev(df, 2, -1, 105.0)])
    res = simulate(df, e, ExitRules(long_only=True, **FREE))
    assert len(res.trades) == 1 and res.trades.iloc[0]["reason"] == "opposite"


def test_no_lookahead_in_returns():
    """Changing prices after bar k must not change returns up to bar k-1."""
    rng = np.random.default_rng(1)
    p = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, 300)))
    rows = [(a, max(a, b) * 1.002, min(a, b) * 0.998, b) for a, b in zip(np.r_[p[0], p[:-1]], p)]
    df = bars(rows)
    e = pd.DataFrame({"side": [1, -1, 1], "sl": [p[10] * 0.97, p[100] * 1.03, p[200] * 0.97]},
                     index=df.index[[10, 100, 200]])
    a = simulate(df, e).returns
    df2 = df.copy(); df2.iloc[150:] *= 1.3
    b = simulate(df2, e).returns
    pd.testing.assert_series_equal(a.iloc[:149], b.iloc[:149])
