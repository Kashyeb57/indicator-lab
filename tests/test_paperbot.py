"""paperbot: the live signal equals the research rule, orders follow the limits, exits fire, P&L is right.
No network: a fake broker and a fake website stand in for Alpaca and the site."""
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

from lab.forward import TfCtx
from paperbot import bot

NOW = datetime(2026, 12, 14, 15, 30, 10, tzinfo=timezone.utc)          # 10:30:10 New York
END = pd.Timestamp("2026-12-14 10:30")                                    # 5m signal candle 10:25-10:30


class FakeApi:
    dry = False
    close = "2026-12-14T16:00:00-05:00"

    def __init__(self, positions=(), orders=(), fills=()):
        self.positions, self.orders, self.fills = list(positions), list(orders), list(fills)
        self.posts, self.deletes = [], []

    def get(self, path, **p):
        if path == "/clock":
            return {"is_open": True, "next_close": self.close}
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
                {"symbol": f"{p['underlying_symbols']}261214C00{k}000", "expiration_date": "2026-12-14", "strike_price": str(k)}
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
    c5 = TfCtx(d, 5)
    sigs = [(f, s) for f, s in c5.twin_signals() if c5.b.index[f] >= days[-1]]
    assert sigs, "the random walk should give at least one two-colour signal on the last day"
    assert len(sigs) < len([1 for f, _ in c5.scalp_signals(0, 24 * 60) if c5.b.index[f] >= days[-1]])
    f, s = sigs[0]
    end = c5.b.index[f] + pd.Timedelta(minutes=5)
    got = bot.last_signal("SPY", d, end + pd.Timedelta(seconds=70))        # d still holds the rest of the day
    assert got == (s, pytest.approx(c5.A3[f]), end)
    assert bot.last_signal("SPY", d, end + pd.Timedelta(minutes=5, seconds=10)) != got


def test_stock_entry_once_at_market_with_its_stop_kept_by_the_bot(long_signal):
    api, site, state = FakeApi(), FakeSite({"stock": True}), {}
    bot.cycle(api, site, state, NOW, bars=bars_at())
    assert len(api.posts) == 1
    o = api.posts[0]
    assert o["symbol"] == "SPY" and o["side"] == "buy" and o["qty"] == "1"
    assert o["type"] == "market" and "order_class" not in o and "stop_loss" not in o     # no broker stop: a touch must not exit
    assert o["client_order_id"] == "pb-stock-SPY-" + str(int(END.tz_localize(bot.NY).timestamp()))
    t = state["trades"]["stock:SPY"]
    assert t["due"] == "2026-12-14T15:55:00-05:00" and t["stop"] == 704.5          # no 30 min limit: the cutoff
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


def five_min(rows):
    """Completed 5m candles after the 10:25-10:30 signal candle: (start, low, close, trend)."""
    return pd.DataFrame([{"low": lo, "close": c, "trend": tr} for _, lo, c, tr in rows],
                        index=pd.DatetimeIndex([pd.Timestamp(f"2026-12-14 {t}") for t, *_ in rows]))


def test_option_entry_and_stop_on_a_5m_close_only(monkeypatch):
    monkeypatch.setattr(bot, "last_signal", lambda sym, d1, now_ny: (1, 0.5, END) if sym == "MU" else None)
    api, site, state = FakeApi(), FakeSite({"mu_opt": True}), {}
    bot.cycle(api, site, state, NOW, bars=bars_at())
    o = api.posts[0]
    assert o["symbol"] == "MU261214C00705000" and o["side"] == "buy" and o["qty"] == "1" and o["type"] == "market"
    t = state["trades"]["mu_opt:MU"]
    assert t["stop"] == 704.5 and t["due"] == "2026-12-14T15:20:00-05:00"
    api.positions.append({"symbol": t["asset"], "qty": "2", "avg_entry_price": "1.6", "current_price": "1.2", "unrealized_pl": "-80"})
    later = datetime(2026, 12, 14, 15, 36, 10, tzinfo=timezone.utc)
    monkeypatch.setattr(bot, "bars5", lambda sym, d1, now_ny: five_min([("10:30", 704.0, 704.6, 1)]))
    bot.cycle(api, site, state, later, bars=bars_at())
    assert api.deletes == [] and "mu_opt:MU" in state["trades"]            # wick to 704.0, close 704.6: no exit
    monkeypatch.setattr(bot, "bars5", lambda sym, d1, now_ny: five_min([("10:30", 704.0, 704.6, 1), ("10:35", 704.3, 704.4, 1)]))
    bot.cycle(api, site, state, later, bars=bars_at())
    assert api.deletes == ["/positions/MU261214C00705000"] and "mu_opt:MU" not in state["trades"]
    assert any("5m candle closed" in e["m"] for e in state["events"])


@pytest.mark.parametrize("end, stock, opt", [("09:35", True, True), ("15:15", True, True), ("15:20", True, False),
                                             ("15:55", False, False)])
def test_sleeve_hours(monkeypatch, end, stock, opt):
    """5m signal candle closes: stock and options from 8:30 CT, stock to 2:55, options to 2:20 (New York = CT + 1 h)."""
    e = pd.Timestamp(f"2026-12-14 {end}")
    monkeypatch.setattr(bot, "last_signal", lambda sym, d1, now_ny: (1, 0.5, e) if sym == "MU" else None)
    api = FakeApi()
    now = (e + pd.Timedelta(seconds=10)).tz_localize(bot.NY).to_pydatetime()
    bot.cycle(api, FakeSite({"stock": True, "mu_opt": True}), {}, now, bars=bars_at())
    assert [o["symbol"] for o in api.posts] == ["MU"] * stock + ["MU261214C00705000"] * opt


@pytest.mark.parametrize("end, stock, opt", [("12:15", True, True), ("12:20", True, False), ("12:55", False, False)])
def test_half_day_cutoffs_move_with_the_close(monkeypatch, end, stock, opt):
    """Dec 24 2026 closes 13:00 New York (12:00 CT): options out by 12:20, stock by 12:55, and no entry after that."""
    e = pd.Timestamp(f"2026-12-24 {end}")
    monkeypatch.setattr(bot, "last_signal", lambda sym, d1, now_ny: (1, 0.5, e) if sym == "MU" else None)
    api, site, state = FakeApi(), FakeSite({"stock": True, "mu_opt": True}), {}
    api.close = "2026-12-24T13:00:00-05:00"
    at = lambda t: (t + pd.Timedelta(seconds=10)).tz_localize(bot.NY).to_pydatetime()
    bot.cycle(api, site, state, at(e), bars=bars_at())
    due = {k: t["due"] for k, t in state["trades"].items()}
    assert due == {**({"stock:MU": "2026-12-24T12:55:00-05:00"} if stock else {}),
                   **({"mu_opt:MU": "2026-12-24T12:20:00-05:00"} if opt else {})}
    api.positions = [{"symbol": t["asset"], "qty": "1", "avg_entry_price": "1", "current_price": "1", "unrealized_pl": "0"}
                     for t in state["trades"].values()]
    monkeypatch.setattr(bot, "last_signal", lambda *a: None)
    bot.cycle(api, site, state, at(pd.Timestamp("2026-12-24 12:55")), bars=bars_at())
    assert state["trades"] == {} and len(api.deletes) == stock + opt       # everything closed before 13:00


def test_spy_options_are_gone(long_signal):
    """SPY options removed (Joyeb 2026-12-19): an old spy_opt switch left on opens nothing."""
    api = FakeApi()
    bot.cycle(api, FakeSite({"spy_opt": True}), {}, NOW, bars=bars_at())
    assert api.posts == [] and "spy_opt" not in bot.SLEEVES


def test_sats_flip_against_the_trade_exits(monkeypatch):
    tr = five_min([("10:20", 706, 706, -1), ("10:25", 706, 706, 1), ("10:30", 706, 706, 1)])
    monkeypatch.setattr(bot, "bars5", lambda sym, d1, now_ny: tr)
    api = FakeApi(positions=[{"symbol": "SPY", "qty": "14", "avg_entry_price": "705", "current_price": "706", "unrealized_pl": "14"}])
    state = {"trades": {"stock:SPY": {"asset": "SPY", "side": 1, "qty": 14, "stop": 704.5, "cid": "c",
                                      "entry_time": "2026-12-14T15:30:10+00:00", "due": "2026-12-14T11:00:00-05:00",
                                      "signal_end": "2026-12-14T10:30:00-05:00"}}}
    bot.cycle(api, FakeSite({}), state, NOW, bars=bars_at())
    assert api.deletes == [] and "stock:SPY" in state["trades"]          # the red bar is before the signal
    tr.loc[tr.index[-1], "trend"] = -1                                     # a bar after the signal turns red
    bot.cycle(api, FakeSite({}), state, NOW, bars=bars_at())
    assert api.deletes == ["/positions/SPY"] and state["trades"] == {}
    assert any("SATS flipped" in e["m"] for e in state["events"])


@pytest.mark.parametrize("sleeve, asset, upl, out", [("mu_opt", "MU261216C00760000", 300, False),
                                                     ("mu_opt", "MU261216C00760000", 5000, False),
                                                     ("stock", "SPY", 5000, False)])
def test_options_take_profit(monkeypatch, sleeve, asset, upl, out):
    """Take profit off for now (Joyeb 2026-12-19): an option far up stays in while the trend holds."""
    monkeypatch.setattr(bot, "bars5", lambda sym, d1, now_ny: five_min([("10:30", 706, 706, 1)]))
    sym = "MU" if asset.startswith("MU") else "SPY"
    api = FakeApi(positions=[{"symbol": asset, "qty": "1", "avg_entry_price": "1", "current_price": "1", "unrealized_pl": str(upl)}])
    state = {"trades": {f"{sleeve}:{sym}": {"asset": asset, "side": 1, "qty": 1, "stop": 1.0, "cid": "c",
                                            "entry_time": "2026-12-14T15:30:10+00:00", "due": "2026-12-14T11:00:00-05:00",
                                            "signal_end": "2026-12-14T10:30:00-05:00"}}}
    bot.cycle(api, FakeSite({}), state, NOW, bars=bars_at())
    assert (api.deletes == [f"/positions/{asset}"]) is out
    assert any("take profit" in e["m"] for e in state["events"]) is out
