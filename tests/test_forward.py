import numpy as np
import pandas as pd
import pytest

from lab import forward, optreal


def _minutes(days=14, seed=11):
    """1-min regular-session bars over several days, with +/-3% overnight gaps."""
    rng = np.random.default_rng(seed); frames = []; px = 100.0
    for k, d in enumerate(pd.bdate_range("2024-03-04", periods=days)):
        px *= 1 + (0.03 if k % 2 else -0.03)
        idx = pd.date_range(d + pd.Timedelta(hours=9, minutes=30), periods=390, freq="1min")
        c = px + np.cumsum(rng.normal(0.004 if k % 2 else -0.004, 0.09, 390)); o = np.r_[px, c[:-1]]
        h = np.maximum(o, c) + rng.random(390) * 0.05; l = np.minimum(o, c) - rng.random(390) * 0.05
        frames.append(pd.DataFrame({"open": o, "high": h, "low": l, "close": c, "volume": 1000}, index=idx)); px = c[-1]
    return pd.concat(frames)


@pytest.fixture(scope="module")
def data():
    return _minutes()


@pytest.fixture(scope="module")
def trades(data):
    return forward.run_symbol("MU", data, data.index[0])


def test_every_arm_trades_and_rows_follow_the_rules(data, trades):
    t = trades
    assert set(t.arm) == set(forward.ARMS)
    assert (t.entry_time == t.signal_time + pd.Timedelta(minutes=3)).all()      # next 1-min open after the 3m close
    assert (t.exit_time >= t.entry_time).all()
    assert (t.exit_time.dt.normalize() == t.entry_time.dt.normalize()).all()    # never held overnight
    assert (t.exit_time.dt.hour * 60 + t.exit_time.dt.minute <= 955).all()      # out by 15:55
    assert np.allclose(t.R, t.side * (t.exit - t.entry) / t.atr)
    assert np.allclose(t.entry, data.open.reindex(t.entry_time).to_numpy())     # filled at that minute's open

    s = t[t.arm == "scalp"]
    assert (s.minutes <= 30).all() and np.allclose(s.stop, s.entry - s.side * s.atr)
    stopped = s[s.exit_reason == "stop"]
    assert (stopped.side * (stopped.exit - stopped.stop) <= 1e-9).all()         # a stop never fills better than the stop
    m = s.signal_time.dt.hour * 60 + s.signal_time.dt.minute
    assert ((m >= 9 * 60 + 42) & (m <= 15 * 60 + 22)).all()

    d = t[t.arm == "day_start"]
    assert d.day.is_unique
    assert set(d.signal_time.dt.strftime("%H:%M")) <= {"09:30", "09:33"}

    o = t[t.arm == "open_cont"]
    assert o.day.is_unique
    for r in o.itertuples():
        day = data[data.index.normalize() == r.day]
        prev = data[data.index < r.day].close.iloc[-1]
        gap = day.open.iloc[0] / prev - 1
        first = day.iloc[:3]
        assert abs(gap) >= 0.02 and np.sign(gap) == r.side
        assert r.stop == (first.high.max() if r.side < 0 else first.low.min())  # first candle's other extreme
        assert "09:33" <= r.signal_time.strftime("%H:%M") <= "10:30"


def test_no_lookahead(data, trades):
    """Cutting the data after a day must not change any trade of that day or earlier."""
    days = pd.unique(data.index.normalize())
    cut = days[9]
    part = forward.run_symbol("MU", data[data.index.normalize() <= cut], data.index[0])
    full = trades[trades.day <= cut].reset_index(drop=True)
    assert len(part) == len(full) > 0
    pd.testing.assert_frame_equal(part, full)


def test_lo_only_drops_earlier_trades(data, trades):
    days = pd.unique(data.index.normalize())
    late = forward.run_symbol("MU", data, days[8], arms=("scalp",))
    ref = trades[(trades.arm == "scalp") & (trades.day >= days[8])]
    assert len(late) == len(ref) and np.allclose(late.R, ref.R)


def _bars(rows):
    df = pd.DataFrame(rows, columns=["time", "o", "h", "l", "c", "v", "n", "vw"])
    return df.assign(time=pd.to_datetime(df.time)).set_index("time")


def test_price_at_uses_the_right_print():
    b = _bars([("2024-03-05 10:00", 2.0, 2.2, 1.9, 2.1, 5, 2, 2.05),
               ("2024-03-05 10:02", 2.4, 2.5, 2.3, 2.45, 5, 2, 2.4)])
    t = pd.Timestamp
    assert optreal.price_at(b, t("2024-03-05 10:00"), "o") == (2.0, 0)
    assert optreal.price_at(b, t("2024-03-05 10:00"), "c") == (2.1, 0)
    assert optreal.price_at(b, t("2024-03-05 10:00"), "vw") == (2.05, 0)
    assert optreal.price_at(b, t("2024-03-05 10:01"), "o") == (2.4, 1)      # entry: next print first
    assert optreal.price_at(b, t("2024-03-05 10:01"), "c") == (2.1, -1)     # exit: last print before first
    assert optreal.price_at(b, t("2024-03-05 10:30"), "c") == (None, None)  # too far: not guessed
    assert optreal.price_at(b.iloc[:0], t("2024-03-05 10:00"), "o") == (None, None)


def test_choose_contract():
    tue = pd.Timestamp("2024-03-05")
    cs = [[e, k, f"X{e}{k}"] for e in ("2024-03-05", "2024-03-06", "2024-03-08", "2024-03-15") for k in (95.0, 100.0, 105.0)]
    assert optreal.choose(cs, "SPY", tue, 101.0)[1:] == (pd.Timestamp("2024-03-05"), 100.0)     # ETF: same day
    assert optreal.choose(cs, "MU", tue, 103.0)[1:] == (pd.Timestamp("2024-03-08"), 105.0)      # stock: that Friday
    thu_only = [c for c in cs if c[0] != "2024-03-08"]
    assert optreal.choose(thu_only, "MU", tue, 100.0)[1] == pd.Timestamp("2024-03-06")          # Friday not listed
    assert optreal.choose([c for c in cs if c[0] == "2024-03-15"], "MU", tue, 100.0)[1] == pd.Timestamp("2024-03-15")
    assert optreal.choose([], "MU", tue, 100.0) is None


class _FakeClient:
    calls = 0

    def contracts(self, **p):
        self.calls += 1
        return [{"expiration_date": "2024-03-08", "strike_price": str(k), "symbol": f"MU240308C{k:08d}"} for k in (95, 100, 105)]

    def bars(self, occ, start, end):
        self.calls += 1
        assert start == "2024-03-05T14:30:00Z"          # 09:30 New York in March (UTC-5)
        return [{"t": "2024-03-05T15:00:00Z", "o": 3.0, "h": 3.1, "l": 2.9, "c": 3.05, "v": 4, "n": 2, "vw": 3.0},
                {"t": "2024-03-05T15:30:00Z", "o": 3.6, "h": 3.7, "l": 3.5, "c": 3.65, "v": 4, "n": 2, "vw": 3.6}]


def test_price_trade_with_a_fake_client(tmp_path, monkeypatch):
    monkeypatch.setattr(optreal, "CACHE", tmp_path)
    tr = {"sym": "MU", "day": pd.Timestamp("2024-03-05"), "side": 1, "entry": 101.0,
          "entry_time": pd.Timestamp("2024-03-05 10:00"), "exit_time": pd.Timestamp("2024-03-05 10:30"), "exit_px": "c"}
    c = _FakeClient()
    r = optreal.price_trade(c, tr, today="2024-06-01")
    assert (r["opt_status"], r["strike"], r["expiry"], r["dte"]) == ("ok", 100.0, "2024-03-08", 3)
    assert (r["opt_in"], r["opt_out"]) == (3.0, 3.65)
    assert r["opt_gross"] == pytest.approx(65.0)
    cost = forward.half_spread("MU", 3.0) + forward.half_spread("MU", 3.65)
    assert r["opt_net"] == pytest.approx(65.0 - 100 * cost)
    n = c.calls
    assert optreal.price_trade(c, tr, today="2024-06-01")["opt_net"] == r["opt_net"] and c.calls == n   # served from cache
    late = dict(tr, exit_time=pd.Timestamp("2024-03-05 12:00"))
    assert optreal.price_trade(c, late, today="2024-06-01")["opt_status"] == "no_print_exit"
