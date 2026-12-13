"""paperbot: the live signal equals the research rule, orders follow the limits, exits fire, P&L is right.
No network: a fake broker and a fake website stand in for Alpaca and the site."""
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

from lab.forward import _Ctx
from paperbot import bot

NOW = datetime(2026, 12, 14, 15, 30, 10, tzinfo=timezone.utc)          # 10:30:10 New York
END = pd.Timestamp("2026-12-14 10:30")                                    # signal bar 10:27-10:30


class FakeApi:
    dry = False

    def __init__(self, positions=(), orders=(), fills=()):
        self.positions, self.orders, self.fills = list(positions), list(orders), list(fills)
        self.posts, self.deletes = [], []

    def get(self, path, **p):
        if path == "/clock":
            return {"is_open": True}
        if path == "/account":
            return {"equity": "100000", "last_equity": "100000", "cash": "100000", "options_buying_power": "100000"}
        if path == "/positions":
            return self.positions
        if path == "/orders":
            return [o for o in self.orders if not p.get("symbols") or o["symbol"] == p["symbols"]]
        if path == "/account/activities/FILL":
            return self.fills
        if path == "/options/contracts":
            return {"option_contracts": [
                {"symbol": f"SPY261214C00{k}000", "expiration_date": "2026-12-14", "strike_price": str(k)}
                for k in (700, 705, 710)]}
        raise AssertionError(path)

    def data(self, path, **p):
        assert path == "/v1beta1/options/quotes/latest"
        return {"quotes": {p["symbols"]: {"ap": 1.6, "bp": 1.5}}}

    def post(self, path, body):
        self.posts.append(body)
        return {"id": "o1"}

    def delete(self, path):
        self.deletes.append(path)
        self.orders = [o for o in self.orders if f"/orders/{o['id']}" != path]
        return {}


class FakeSite:
    def __init__(self, control):
        self._c, self.reports = control, []

    def control(self):
        return self._c

    def gex(self, sym):
        return []

    def publish(self, report):
        self.reports.append(report)


def bars_at(price=705.0, low=None):
    idx = pd.date_range("2026-12-14 09:30", "2026-12-14 10:29", freq="1min")
    lo = np.full(len(idx), price - 0.1)
    if low is not None:
        lo[-1] = low
    d = pd.DataFrame({"open": price, "high": price + 0.1, "low": lo, "close": price, "volume": 1000.0}, index=idx)
    return {"SPY": d, "MU": d.copy()}


@pytest.fixture
def long_signal(monkeypatch):
    monkeypatch.setattr(bot, "last_signal", lambda sym, d1, now_ny: (1, 0.5, END) if sym == "SPY" else None)


def test_net_gamma_matches_the_site_formula():
    rows = [{"k": k, "coi": c, "poi": p} for k, c, p in
            zip([95, 98, 100, 102, 105], [100, 300, 800, 500, 200], [400, 600, 700, 200, 50])]
    assert bot.net_gamma(rows, 100.7, 150, 0.45) == pytest.approx(552398.9088229799, abs=1e-6)


def test_round_trips_stock_short_and_options():
    f = lambda i, t, s, side, q, px: {"id": str(i), "transaction_time": t, "symbol": s, "side": side,
                                      "qty": str(q), "price": str(px)}
    fills = [f(1, "2026-12-14T15:00:00Z", "SPY", "buy", 6, 100), f(2, "2026-12-14T15:00:01Z", "SPY", "buy", 4, 100),
             f(3, "2026-12-14T15:20:00Z", "SPY", "sell", 10, 101),
             f(4, "2026-12-14T15:05:00Z", "MU", "sell_short", 5, 50), f(5, "2026-12-14T15:30:00Z", "MU", "buy", 5, 49),
             f(6, "2026-12-14T15:10:00Z", "SPY261214C00705000", "buy", 2, 1.5),
             f(7, "2026-12-14T15:40:00Z", "SPY261214C00705000", "sell", 2, 1.0)]
    done = {t["asset"]: t for t in bot.round_trips(fills)}
    assert done["SPY"]["pnl"] == 10 and done["SPY"]["qty"] == 10
    assert done["MU"]["pnl"] == 5 and done["MU"]["side"] == -1
    assert done["SPY261214C00705000"]["pnl"] == -100 and done["SPY261214C00705000"]["sleeve"] == "spy_opt"
    st = bot.sleeve_stats(list(done.values()), "2026-12-14")
    assert st["stock"] == {"n": 2, "wins": 2, "total": 15.0, "today": 15.0}


def test_live_signal_is_the_research_signal_and_ignores_the_future():
    rng = np.random.default_rng(3)
    days = pd.bdate_range("2026-11-30", "2026-12-11")
    idx = pd.DatetimeIndex([d + pd.Timedelta(minutes=570 + i) for d in days for i in range(390)])
    c = 100 + np.cumsum(rng.normal(0, 0.05, len(idx)))
    d = pd.DataFrame({"open": c, "high": c + 0.03, "low": c - 0.03, "close": c, "volume": 1.0}, index=idx)
    ctx = _Ctx("SPY", d, days[-1])
    sigs = [(f, s) for f, s in ctx.scalp_signals(0, 24 * 60) if ctx.b.index[f] >= days[-1]]
    assert sigs, "the random walk should give at least one signal on the last day"
    f, s = sigs[0]
    end = ctx.b.index[f] + pd.Timedelta(minutes=3)
    got = bot.last_signal("SPY", d, end + pd.Timedelta(seconds=10))        # d still holds the rest of the day
    assert got == (s, pytest.approx(ctx.A3[f]), end)
    assert bot.last_signal("SPY", d, end + pd.Timedelta(minutes=3, seconds=10)) != got


def test_stock_entry_once_with_a_stop_leg(long_signal):
    api, site, state = FakeApi(), FakeSite({"stock": True}), {}
    bot.cycle(api, site, state, NOW, bars=bars_at())
    assert len(api.posts) == 1
    o = api.posts[0]
    assert o["symbol"] == "SPY" and o["side"] == "buy" and o["qty"] == str(10_000 // 705)
    assert o["order_class"] == "oto" and o["stop_loss"] == {"stop_price": "704.50"}
    assert o["client_order_id"] == "pb-stock-SPY-" + str(int(END.tz_localize(bot.NY).timestamp()))
    t = state["trades"]["stock:SPY"]
    assert t["due"] == "2026-12-14T11:00:00-05:00"
    api.orders.append({"id": "leg", "symbol": "SPY", "client_order_id": "x"})
    api.positions.append({"symbol": "SPY", "qty": "14", "avg_entry_price": "705", "current_price": "705", "unrealized_pl": "0"})
    bot.cycle(api, site, state, NOW, bars=bars_at())                        # rerun: no second order
    assert len(api.posts) == 1 and site.reports[-1]["open"][0]["key"] == "stock:SPY"


def test_switched_off_or_unknown_position_means_no_entry(long_signal):
    api = FakeApi()
    bot.cycle(api, FakeSite({"stock": False}), {}, NOW, bars=bars_at())
    api2 = FakeApi(positions=[{"symbol": "MU", "qty": "3", "avg_entry_price": "1", "current_price": "1", "unrealized_pl": "0"}])
    state = {}
    bot.cycle(api2, FakeSite({"stock": True}), state, NOW, bars=bars_at())
    assert api.posts == [] and api2.posts == []
    assert any("did not open" in e["m"] for e in state["events"])


def test_unreadable_switches_mean_no_entry(long_signal):
    class Down(FakeSite):
        def control(self):
            raise OSError("down")
    api, state = FakeApi(), {}
    bot.cycle(api, Down({}), state, NOW, bars=bars_at())
    assert api.posts == [] and state["control_ok"] is False


def test_time_exit_cancels_the_stop_leg_then_closes():
    api = FakeApi(positions=[{"symbol": "SPY", "qty": "14", "avg_entry_price": "705", "current_price": "706", "unrealized_pl": "14"}],
                  orders=[{"id": "leg", "symbol": "SPY", "client_order_id": "x"}])
    state = {"trades": {"stock:SPY": {"asset": "SPY", "side": 1, "qty": 14, "stop": 704.5, "cid": "c",
                                      "entry_time": "2026-12-14T15:00:10+00:00", "due": "2026-12-14T10:30:00-05:00"}}}
    bot.cycle(api, FakeSite({}), state, NOW, bars=bars_at())
    assert api.deletes == ["/orders/leg", "/positions/SPY"] and state["trades"] == {}


def test_option_entry_and_underlying_stop(long_signal):
    api, site, state = FakeApi(), FakeSite({"spy_opt": True}), {}
    bot.cycle(api, site, state, NOW, bars=bars_at())
    o = api.posts[0]
    assert o["symbol"] == "SPY261214C00705000" and o["side"] == "buy" and o["qty"] == "2"
    t = state["trades"]["spy_opt:SPY"]
    assert t["stop"] == 704.5 and t["due"] == "2026-12-14T11:00:00-05:00"
    api.positions.append({"symbol": t["asset"], "qty": "2", "avg_entry_price": "1.6", "current_price": "1.2", "unrealized_pl": "-80"})
    later = datetime(2026, 12, 14, 15, 32, 10, tzinfo=timezone.utc)
    b = bars_at()
    extra = pd.DataFrame({"open": 705.0, "high": 705.1, "low": [704.4], "close": 704.6, "volume": 1.0},
                         index=[pd.Timestamp("2026-12-14 10:31")])
    b["SPY"] = pd.concat([b["SPY"], extra])
    bot.cycle(api, site, state, later, bars=b)
    assert api.deletes == ["/positions/SPY261214C00705000"] and "spy_opt:SPY" not in state["trades"]



@pytest.mark.parametrize("end, stock, opt", [("09:33", True, False), ("09:36", True, True), ("15:18", True, True),
                                             ("15:21", True, False), ("15:55", False, False)])
def test_sleeve_hours(monkeypatch, end, stock, opt):
    """Signal bar closes: stock 8:30-2:55 CT, options 8:35-2:20 CT (New York = CT + 1 h)."""
    e = pd.Timestamp(f"2026-12-14 {end}")
    monkeypatch.setattr(bot, "last_signal", lambda sym, d1, now_ny: (1, 0.5, e) if sym == "SPY" else None)
    api = FakeApi()
    now = (e + pd.Timedelta(seconds=10)).tz_localize(bot.NY).to_pydatetime()
    bot.cycle(api, FakeSite({"stock": True, "spy_opt": True}), {}, now, bars=bars_at())
    assert [o["symbol"] for o in api.posts] == ["SPY"] * stock + ["SPY261214C00705000"] * opt


def test_sats_flip_against_the_trade_exits(monkeypatch):
    tr = pd.Series([-1, 1, 1], index=pd.date_range("2026-12-14 10:24", periods=3, freq="3min"))
    monkeypatch.setattr(bot, "sats_trend", lambda sym, d1, now_ny: tr)
    api = FakeApi(positions=[{"symbol": "SPY", "qty": "14", "avg_entry_price": "705", "current_price": "706", "unrealized_pl": "14"}])
    state = {"trades": {"stock:SPY": {"asset": "SPY", "side": 1, "qty": 14, "stop": 704.5, "cid": "c",
                                      "entry_time": "2026-12-14T15:30:10+00:00", "due": "2026-12-14T11:00:00-05:00",
                                      "signal_end": "2026-12-14T10:30:00-05:00"}}}
    bot.cycle(api, FakeSite({}), state, NOW, bars=bars_at())
    assert api.deletes == [] and "stock:SPY" in state["trades"]          # the red bar is before the signal
    tr.iloc[-1] = -1                                                       # a bar after the signal turns red
    bot.cycle(api, FakeSite({}), state, NOW, bars=bars_at())
    assert api.deletes == ["/positions/SPY"] and state["trades"] == {}
    assert any("SATS flipped" in e["m"] for e in state["events"])
