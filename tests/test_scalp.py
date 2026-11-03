import numpy as np
import pandas as pd
import pytest

from lab import options as opt
from lab.scalp import ScalpRules, simulate


def test_put_call_parity_and_theta():
    S, K, iv = 500.0, 500.0, 0.15
    c = opt.bs_price(S, K, 120, iv, True); p = opt.bs_price(S, K, 120, iv, False)
    assert c == pytest.approx(p, abs=1e-9)              # ATM, r=0 -> call == put
    assert opt.bs_price(S, K, 30, iv, True) < c          # less time -> cheaper (theta)
    assert opt.bs_price(S + 1, K, 120, iv, True) > c     # positive delta
    # ATM 0DTE SPY-like premium with 2h left is around $1-1.5
    assert 0.8 < c < 2.0


def day_bars(path):
    idx = pd.date_range("2026-03-02 09:30", periods=len(path), freq="1min")
    p = np.array(path, float)
    o = np.r_[p[0], p[:-1]]
    return pd.DataFrame({"open": o, "high": np.maximum(o, p) + 0.02, "low": np.minimum(o, p) - 0.02,
                         "close": p, "volume": 1.0}, index=idx)


def test_call_target_and_put_stop():
    path = [500] * 10 + list(np.linspace(500, 503, 20)) + [503] * 40
    df = day_bars(path)
    iv = pd.Series(0.15, index=df.index)
    ev = pd.DataFrame({"time": [df.index[9]], "side": [1], "atr": [1.0]})
    t = simulate(df, ev, "SPY", ScalpRules(tgt_atr=1.5, stop_atr=1.0, first_entry="09:30"), iv).iloc[0]
    assert t["reason"] == "target" and t["S1"] == pytest.approx(t["S0"] + 1.5)
    assert t["ret"] > 0
    ev2 = ev.assign(side=-1)
    t2 = simulate(df, ev2, "SPY", ScalpRules(tgt_atr=1.5, stop_atr=1.0, first_entry="09:30"), iv).iloc[0]
    assert t2["side"] == "PUT" and t2["reason"] == "stop" and t2["ret"] < 0


def test_time_stop_loses_theta_when_flat():
    df = day_bars([500.0] * 120)
    iv = pd.Series(0.15, index=df.index)
    ev = pd.DataFrame({"time": [df.index[5]], "side": [1], "atr": [1.0]})
    t = simulate(df, ev, "SPY", ScalpRules(max_minutes=30, first_entry="09:30"), iv).iloc[0]
    assert t["reason"] == "time" and t["minutes"] == 30
    assert t["ret"] < 0          # flat price + spread + theta = loss


def test_one_trade_at_a_time():
    df = day_bars([500.0] * 120)
    iv = pd.Series(0.15, index=df.index)
    ev = pd.DataFrame({"time": df.index[[5, 10, 50]], "side": [1, -1, 1], "atr": [1.0] * 3})
    t = simulate(df, ev, "SPY", ScalpRules(max_minutes=30, first_entry="09:30"), iv)
    assert list(t["entry_time"]) == [df.index[5], df.index[50]]


@pytest.mark.parametrize("name", ["sats_orig_3m", "sats_pro_3m_vwap", "orb15", "vwap_pullback_3m", "momo_breakout_3m", "intraday_mom_confirm"])
def test_odte_strategies_no_lookahead(name):
    """Changing prices after a cutoff must not change earlier decisions."""
    from lab.odte import STRATEGIES
    rng = np.random.default_rng(3)
    days = pd.bdate_range("2026-01-05", periods=12)
    idx = pd.DatetimeIndex([d + pd.Timedelta(hours=9, minutes=30) + pd.Timedelta(minutes=m) for d in days for m in range(390)])
    p = 500 * np.exp(np.cumsum(rng.normal(0, 0.0008, len(idx))))
    o = np.r_[p[0], p[:-1]]
    df = pd.DataFrame({"open": o, "high": np.maximum(o, p) * 1.0003, "low": np.minimum(o, p) * 0.9997,
                       "close": p, "volume": rng.integers(1000, 5000, len(idx)).astype(float)}, index=idx)
    cut = idx[390 * 8 + 200]
    a = STRATEGIES[name](df)
    df2 = df.copy(); df2.loc[df2.index >= cut] *= 1.02
    b = STRATEGIES[name](df2)
    a = a[a.time < cut].reset_index(drop=True); b = b[b.time < cut].reset_index(drop=True)
    pd.testing.assert_frame_equal(a[["time", "side"]], b[["time", "side"]])
    assert len(a) > 0


def test_weekly_expiry_has_less_theta_than_0dte():
    from lab import options as opt
    idx = pd.DatetimeIndex(["2026-03-02 11:00"])            # a Monday
    assert opt.minutes_left_array(idx, "weekly")[0] == pytest.approx(300 + 4 * 390)
    idx_fri = pd.DatetimeIndex(["2026-03-06 11:00"])        # Friday -> same as 0DTE
    assert opt.minutes_left_array(idx_fri, "weekly")[0] == opt.minutes_left_array(idx_fri, "0dte")[0]
    df = day_bars([500.0] * 120)                             # flat Monday morning
    iv = pd.Series(0.40, index=df.index)
    ev = pd.DataFrame({"time": [df.index[5]], "side": [1], "atr": [1.0]})
    r = dict(max_minutes=30, first_entry="09:30", strike_step=None, half_spread_pct=0.01)
    t0 = simulate(df, ev, "MU", ScalpRules(expiry="0dte", **r), iv).iloc[0]
    tw = simulate(df, ev, "MU", ScalpRules(expiry="weekly", **r), iv).iloc[0]
    assert tw["ret"] > t0["ret"]          # weekly loses less to theta in 30 flat minutes
    assert t0["K"] % 5 == 0               # $500 stock -> $5 strikes
