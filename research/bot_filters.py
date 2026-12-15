"""Three ideas for the paper bot's OPTIONS sleeves, each tested separately against the bot's own rule (Joyeb 2026-12-14,
after a down day where calls and the midday chop lost money).

The rule is copied from paperbot/bot.py, not re-invented:
  signal   lab.forward._Ctx.scalp_signals (SATS flip kept by SuperSmoother 12/26), signal bar CLOSE 09:35-15:20 NY
  entry    at the signal bar's close (market order; filled at that minute's open here), one trade per symbol at a time;
           an exit and a new entry can happen in the same minute (the bot exits first)
  stop     1 ATR(3m) from the last 1-min close; only a completed 3m CLOSE past it counts
  exits    stop | SATS trend != side on a completed 3m bar (grey FLAT / opposite) | 30 min after the signal | 15:20
  option   SPY same-day / MU nearest expiry, strike nearest the price, 2 contracts, priced from real Alpaca trade prints
Ideas (each alone, all chosen BEFORE looking at results):
  1 trend   a) VWAP: calls only above the session VWAP, puts only below
            b) 15m SATS: only with the trend of the last COMPLETED 15-minute SATS bar
  2 chop    a) cool-down: after a losing exit, no new entry on that symbol for 15 minutes
            b) whipsaw: skip a signal when SATS flipped 2+ times in the 30 minutes before it (lab's earlier chop test)
  3 fills   market orders pay half the bid/ask each side (the lab's spread model; Alpaca has no historical quotes);
            a limit at the mid is scored as print-to-print with NO spread. That is the best case: it assumes every
            limit order fills, which real limit orders do not.
Period: 2026-09-14 -> 2026-12-14 with option prints (Alpaca 1m SIP for the stock). Also 2024-01 -> 2026-12 stock-only R
(no option prices) as a bigger sample. Exposure: 2024+ was partly seen before (PROGRESS.md log); evaluation only.
Read-only: market data and contract lists. Keys from .env, never printed. Usage: python research/bot_filters.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd

from lab import optreal as OR
from lab import filters as F
from lab.forward import _Ctx, half_spread
from lab.indicators import sats
from lab.odte import atr, resample

FROM, CUT = 9 * 60 + 35, 15 * 60 + 20          # options sleeve: signal bar close window / cutoff (NY minutes)
HOLD = pd.Timedelta(minutes=30)
QTY = 2
OPT_LO = pd.Timestamp("2026-09-14")
TODAY = pd.Timestamp("2026-12-15")
VARIANTS = ["base", "1a trend VWAP", "1b trend 15m SATS", "2a cool-down 15m", "2b whipsaw skip",
            "4 EMA7 exit", "1b trend 15m SATS + EMA7 exit", "5 VWAP exit", "1a trend VWAP + VWAP exit"]
# 4 (Joyeb 2026-12-15, fixed before the run): one more exit, a completed 3m candle CLOSING on the wrong side of the
#   7 EMA of 3m closes (at or below it for a call, at or above it for a put). The other exits stay.
# 5 (Joyeb 2026-12-15, fixed before the run): the same with the session VWAP instead of the 7 EMA.


def load(sym, lo):
    parts = []
    main = ROOT / "data" / "alpaca" / f"{sym}_1m.csv.gz"
    rec = ROOT / "data" / "alpaca" / f"{sym}_1m_recent.csv.gz"
    for p in (main, rec):
        d = pd.read_csv(p, index_col=0, parse_dates=True)
        parts.append(d[d.index >= pd.Timestamp(lo) - pd.Timedelta(days=60)])
    d = pd.concat(parts)
    return d[~d.index.duplicated(keep="last")].sort_index()[["open", "high", "low", "close", "volume"]]


class TfCtx:
    """The chart rule's signal on other candle sizes (Joyeb 2026-12-15: 5-minute). Same steps as lab.forward._Ctx:
    SATS flip kept by a SuperSmoother 12/26 turn on the flip bar or 1 before, ATR of the same candles."""
    scalp_signals = _Ctx.scalp_signals

    def __init__(self, d, tf):
        t = d.index.hour * 60 + d.index.minute
        self.b = b = resample(d[(t >= 570) & (t < 960)], tf)
        r = sats._run(b, tf_minutes=tf)
        self.raw_trend = r["trend"].to_numpy()
        flip = ((r["trend"] != r["trend"].shift(1)) & r["warm"]).to_numpy().copy()
        flip[:300] = False
        self.flip = flip
        self.A3 = atr(b).to_numpy()
        o_ = np.asarray(F.osc(b["close"], "ss", 12, 26), float)
        sl = np.diff(o_, prepend=o_[0])
        self.turn_up = (sl > 0) & (np.roll(sl, 1) <= 0)
        self.turn_dn = (sl < 0) & (np.roll(sl, 1) >= 0)
        self.m3 = np.asarray(b.index.hour * 60 + b.index.minute)


def simulate(sym, d, lo, variant, tf=3):
    ctx = _Ctx(sym, d, lo) if tf == 3 else TfCtx(d, tf)
    bar = pd.Timedelta(minutes=tf)
    hold = pd.Timedelta(minutes=50) if "hold 50m" in variant else HOLD
    b, trend, A3 = ctx.b, ctx.raw_trend, ctx.A3
    C3 = b["close"].to_numpy(float)
    E7 = b["close"].ewm(span=7, adjust=False).mean().to_numpy(float)
    ema_exit = "EMA7" in variant
    vwap_exit = "VWAP exit" in variant
    t_full = d.index.hour * 60 + d.index.minute
    b15 = resample(d[(t_full >= 570) & (t_full < 960)], 15)          # all history, so SATS is warmed up
    t15 = pd.Series(sats._run(b15, tf_minutes=15)["trend"].to_numpy(), index=b15.index + pd.Timedelta(minutes=15))
    d = d[(d.index >= pd.Timestamp(lo)) & (d.index.hour * 60 + d.index.minute >= 570) & (d.index.hour * 60 + d.index.minute < 960)]
    O1, C1 = d["open"], d["close"]
    day = d.index.normalize()
    pv = ((d["high"] + d["low"] + d["close"]) / 3 * d["volume"]).groupby(day).cumsum()
    vwap = pv / d["volume"].groupby(day).cumsum()                     # through each minute's close
    flips = pd.Series((trend != np.roll(trend, 1)).astype(float)).shift(1).rolling(10, min_periods=1).sum().to_numpy()

    out, busy_until, cool_until = [], pd.Timestamp.min, pd.Timestamp.min
    for j, s in ctx.scalp_signals(0, 24 * 60):
        E = b.index[j] + bar                                         # signal bar close = the bot's decision minute
        if E < pd.Timestamp(lo) or not (FROM <= E.hour * 60 + E.minute < CUT) or not (A3[j] > 0):
            continue
        if E < busy_until or E < cool_until:                       # a trade is still open (or cooling down)
            continue
        if E not in O1.index:
            continue
        px = float(C1[C1.index < E].iloc[-1])                     # the bot's "near" price: last 1-min close
        if variant.startswith("1a"):
            v = float(vwap[vwap.index < E].iloc[-1])
            if s * (px - v) <= 0:
                continue
        elif variant.startswith("1b"):
            done = t15[t15.index <= E]
            if not len(done) or done.iloc[-1] != s:                # last completed 15m bar (carries overnight)
                continue
        elif variant == "2b whipsaw skip" and flips[j] >= 2:
            continue
        stop = px - s * A3[j]
        due = min(E + hold, E.normalize() + pd.Timedelta(minutes=CUT))
        ex, why = due, "time" if due < E.normalize() + pd.Timedelta(minutes=CUT) else "cutoff"
        q = j + 1
        while q < len(b) and b.index[q].normalize() == E.normalize():
            T = b.index[q] + bar
            if T >= due:
                break
            if s * (C3[q] - stop) <= 0:
                ex, why = T, "stop"
                break
            if trend[q] != s:
                ex, why = T, "flip"
                break
            if ema_exit and s * (C3[q] - E7[q]) <= 0:
                ex, why = T, "ema7"
                break
            if vwap_exit and s * (C3[q] - float(vwap.asof(T - pd.Timedelta(minutes=1)))) <= 0:
                ex, why = T, "vwap"
                break
            q += 1
        if ex not in O1.index:
            ex = O1.index[O1.index.searchsorted(ex) - 1]
        S0, S1 = float(O1[E]), float(O1[ex])
        out.append(dict(sym=sym, day=E.normalize(), side=s, entry_time=E, exit_time=ex, entry=S0, exit=S1, why=why,
                        R=s * (S1 - S0) / A3[j]))
        busy_until = ex                                            # same-minute re-entry allowed (bot exits first)
        if variant == "2a cool-down 15m" and s * (S1 - S0) < 0:
            cool_until = ex + pd.Timedelta(minutes=15)
    return pd.DataFrame(out)


def contract(client, tr, cache):
    """The bot's contract for one trade: SPY same-day, MU nearest expiry, strike nearest the price. (occ, expiry) or None."""
    sym, day, call = tr["sym"], tr["day"], tr["side"] > 0
    key = (sym, day, call)
    if key not in cache:
        cache[key] = OR._contracts_for_day(client, sym, day, call, float(tr["entry"]), TODAY)
    cs = [c for c in cache[key] if pd.Timestamp(c[0]) >= day and (sym != "SPY" or pd.Timestamp(c[0]) == day)]
    if not cs:
        return None
    exp = min(c[0] for c in cs)
    return min((c for c in cs if c[0] == exp), key=lambda c: (abs(c[1] - tr["entry"]), c[1]))[2], exp


def price(client, tr, cache):
    """Real option prints for one trade, bot's contract choice. Returns (gross $, net $) for 2 contracts or None."""
    c = contract(client, tr, cache)
    if c is None:
        return None
    sym = tr["sym"]
    bars = OR._day_bars(client, c[0], tr["day"], TODAY)
    p_in, _ = OR.price_at(bars, tr["entry_time"], "o")
    p_out, _ = OR.price_at(bars, tr["exit_time"], "o")
    if p_in is None or p_out is None:
        return None
    gross = 100 * QTY * (p_out - p_in)
    net = 100 * QTY * (max(p_out - half_spread(sym, p_out), 0) - (p_in + half_spread(sym, p_in)))
    return gross, net


def summary(df, col):
    if df.empty:
        return {}
    x = df[col]
    days = df.groupby("day")[col].sum()
    return {"trades": len(df), "win%": f"{100 * (x > 0).mean():.0f}%", "total $": f"{x.sum():+,.0f}",
            "avg $": f"{x.mean():+.0f}", "PF": f"{x[x > 0].sum() / -x[x < 0].sum():.2f}" if (x < 0).any() else "inf",
            "green days": f"{(days > 0).sum()}/{len(days)}", "worst day": f"{days.min():+,.0f}"}


def main_tf5():
    """3m vs 5m candles (Joyeb 2026-12-15), written to research/bot_filters_5m.txt."""
    client = OR.Client()
    data = {s: load(s, "2023-11-01") for s in ("SPY", "MU")}
    runs = [("3m current bot", "base", 3), ("3m VWAP entry + exit", "1a trend VWAP + VWAP exit", 3),
            ("5m A same rules", "base", 5), ("5m B hold 50 min", "base hold 50m", 5),
            ("5m C VWAP entry + exit", "1a trend VWAP + VWAP exit", 5)]
    cache, rows, big = {}, [], []
    for name, v, tf in runs:
        tr = pd.concat([simulate(s, data[s], OPT_LO, v, tf) for s in ("SPY", "MU")], ignore_index=True)
        pr = [price(client, r, cache) for r in tr.to_dict("records")]
        ok = [p is not None for p in pr]
        tr = tr[ok].assign(market=[p[1] for p in pr if p], mid=[p[0] for p in pr if p])
        for fill in ("market", "mid"):
            for sym in ("SPY", "MU", "both"):
                t = tr if sym == "both" else tr[tr.sym == sym]
                rows.append({"test": name, "fills": fill, "sym": sym, **summary(t, fill)})
        print(name, "exits ($, market):", tr.groupby("why")["market"].agg(["count", "sum"]).round(0).to_dict("index"))
        tb = pd.concat([simulate(s, data[s], "2024-01-02", v, tf) for s in ("SPY", "MU")], ignore_index=True)
        for sym in ("SPY", "MU"):
            t = tb[tb.sym == sym]
            yr = t.groupby(t.day.dt.year)["R"].mean()
            big.append({"test": name, "sym": sym, "trades": len(t), "win%": f"{100 * (t.R > 0).mean():.0f}%",
                        "avg R": f"{t.R.mean():+.3f}", "avg R 2024/25/26": " ".join(f"{x:+.3f}" for x in yr)})
    res = pd.DataFrame(rows)
    pd.set_option("display.width", 220)
    print("\n== Options with real prints, 2026-09-14 -> 2026-12-14, 2 contracts ==")
    print(res.to_string(index=False))
    print("\n== Stock move only, 2024-01-02 -> 2026-12-14 (R = move / ATR of that candle size) ==")
    print(pd.DataFrame(big).to_string(index=False))


def main():
    client = OR.Client()
    data = {s: load(s, "2023-11-01") for s in ("SPY", "MU")}
    cache, rows = {}, []
    print("== Option P&L with real prints, 2026-09-14 -> 2026-12-14, 2 contracts a trade ==")
    for v in VARIANTS:
        tr = pd.concat([simulate(s, data[s], OPT_LO, v) for s in ("SPY", "MU")], ignore_index=True)
        pr = [price(client, r, cache) for r in tr.to_dict("records")]
        ok = [p is not None for p in pr]
        tr = tr[ok].assign(market=[p[1] for p in pr if p], mid=[p[0] for p in pr if p])
        for fill in ("market", "mid"):
            for sym in ("SPY", "MU", "both"):
                t = tr if sym == "both" else tr[tr.sym == sym]
                rows.append({"idea": v, "fills": fill, "sym": sym, **summary(t, fill)})
        if v in ("base", "4 EMA7 exit", "5 VWAP exit"):
            print("--", v)
            print("unpriced (no print near entry/exit):", len(ok) - sum(ok))
            mon = tr.assign(m=tr.day.dt.strftime("%Y-%m")).groupby(["m", "sym"])["market"].sum().unstack().round(0)
            print("base by month, market fills ($):\n", mon.to_string(), "\n")
            print("base by exit reason ($, market):\n", tr.groupby("why")["market"].agg(["count", "sum", "mean"]).round(0).to_string(), "\n")
            print("base calls vs puts ($, market):\n", tr.groupby(np.where(tr.side > 0, "call", "put"))["market"].agg(["count", "sum"]).round(0).to_string(), "\n")
    res = pd.DataFrame(rows)
    pd.set_option("display.width", 220)
    print(res[res.sym == "both"].drop(columns="sym").to_string(index=False))
    print()
    print(res[res.sym != "both"].to_string(index=False))

    print("\n== Bigger sample, stock move only (R = move / ATR, no option prices), 2024-01-02 -> 2026-12-14 ==")
    big = []
    for v in VARIANTS:
        tr = pd.concat([simulate(s, data[s], "2024-01-02", v) for s in ("SPY", "MU")], ignore_index=True)
        for sym in ("SPY", "MU"):
            t = tr[tr.sym == sym]
            yr = t.groupby(t.day.dt.year)["R"].mean()
            big.append({"idea": v, "sym": sym, "trades": len(t), "win%": f"{100 * (t.R > 0).mean():.0f}%",
                        "avg R": f"{t.R.mean():+.3f}", "avg R 2024/25/26": " ".join(f"{x:+.3f}" for x in yr)})
    print(pd.DataFrame(big).to_string(index=False))


if __name__ == "__main__":
    main_tf5() if sys.argv[1:] == ["tf5"] else main()
