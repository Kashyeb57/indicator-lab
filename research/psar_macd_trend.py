"""Joyeb's TradingView indicator "PSAR+EMA+MACD Trend" as an options rule for the paper bot (Joyeb 2026-12-15).

Indicator = the site port src/components/Terminal/tvStudies.mjs psarTrend() + oneMinuteTrend() (ported from his Pine
2026-12-11, matched to his TV marks on MU 3m), with the settings in his screenshots of 2026-12-15:
  SAR .02/.02/.2, slow EMA 200, fast EMA 7, MACD 12/26/9, ADX 14 > 20, EMA-slope filter on, one entry per trend leg,
  "EL/ES on every SAR flip" off, MACD-event filter off, strict 1m exit filter (1m EMA 7/21, angle lookback 1, min 0.3).
  Long  : SAR below close, close > EMA200, MACD > signal, ADX > 20, EMA200 > EMA200[2], EMA7 > EMA200; first bar of
          that state, once per stretch above the 200 EMA.  Short: mirror.
  Exit Long mark : SAR flips above close AND the last 1m bar in the candle is bearish (EMA7 <= EMA21, 1-bar EMA7 change
          / ATR14 <= -0.3) AND close still > EMA200.  Exit Short: mirror.
Trade rule (fixed before the run): signal candle CLOSE 09:35-15:20 NY (the bot's options window), filled at that
minute's open, one trade per symbol at a time, 2 ATM contracts (SPY same-day, MU nearest expiry), real Alpaca prints.
  A own exits : the indicator's Exit mark | the opposite entry mark | 15:20 NY cutoff
  B A + bot   : A plus the bot's 1 ATR stop (a candle CLOSE past it) and 30 min after entry
  C SAR flip  : any SAR flip against the trade | the opposite entry mark | cutoff (no 1m filter, no EMA side)
Bars: RTH only (09:30-16:00 NY), continuous across days, Alpaca SIP. TradingView may use other session settings.
Read-only market data. Keys from .env, never printed. Usage: python research/psar_macd_trend.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))
import numpy as np
import pandas as pd

from bot_filters import CUT, FROM, OPT_LO, load, price, summary
from lab import optreal as OR
from lab.indicators.psar_ema200 import adx, psar
from lab.odte import atr, resample

HOLD = pd.Timedelta(minutes=30)
VARIANTS = ["A own exits", "B own exits + bot stop/30m", "C any SAR flip"]


def pine_ema(x, n):
    """ta.ema: seeded with the simple mean of the first n values."""
    v = np.asarray(x, float); out = np.full(len(v), np.nan)
    if len(v) >= n:
        out[n - 1] = v[:n].mean(); a = 2 / (n + 1)
        for i in range(n, len(v)):
            out[i] = a * v[i] + (1 - a) * out[i - 1]
    return out


def rth(d):
    t = d.index.hour * 60 + d.index.minute
    return d[(t >= 570) & (t < 960)]


def indicator(d1, tf):
    """Candles plus the indicator's marks, same steps as tvStudies.mjs psarTrend()."""
    b = resample(d1, tf)
    c = b["close"].to_numpy(float)
    sar, _ = psar(b["high"], b["low"], c, 0.02, 0.02, 0.2)
    slow, fast = pine_ema(c, 200), pine_ema(c, 7)
    line = pine_ema(c, 12) - pine_ema(c, 26)
    sig = np.full(len(c), np.nan); ok = ~np.isnan(line)
    sig[ok] = pine_ema(line[ok], 9)
    dx = adx(b, 14, 14).to_numpy(float)
    # 1m filter: the last 1m bar inside each candle
    c1 = d1["close"].to_numpy(float)
    f7, s21, a1 = pine_ema(c1, 7), pine_ema(c1, 21), atr(d1, 14).to_numpy(float)
    ang = np.r_[np.nan, np.diff(f7)] / a1
    m = d1.index.hour * 60 + d1.index.minute
    key = d1.index.normalize() + pd.to_timedelta(570 + (m - 570) // tf * tf, unit="min")
    one = pd.DataFrame({"bull": (f7 >= s21) & (ang >= 0.3), "bear": (f7 <= s21) & (ang <= -0.3)}, index=d1.index)
    one = one.groupby(key).last().reindex(b.index).fillna(False)
    m_bull, m_bear = one["bull"].to_numpy(bool), one["bear"].to_numpy(bool)

    n = len(b)
    L, S, XL, XS, FU, FD = (np.zeros(n, bool) for _ in range(6))
    took_l = took_s = prev_l = prev_s = False
    with np.errstate(invalid="ignore"):
        for i in range(2, n):
            bull, bear = c[i] > slow[i], c[i] < slow[i]
            if bull and not c[i - 1] > slow[i - 1]: took_s = False
            if bear and not c[i - 1] < slow[i - 1]: took_l = False
            sb, sr = sar[i] < c[i], sar[i] > c[i]
            lr = sb and bull and line[i] > sig[i] and dx[i] > 20 and slow[i] > slow[i - 2] and fast[i] > slow[i]
            sh = sr and bear and line[i] < sig[i] and dx[i] > 20 and slow[i] < slow[i - 2] and fast[i] < slow[i]
            L[i] = lr and not prev_l and not took_l
            S[i] = sh and not prev_s and not took_s
            took_l |= L[i]; took_s |= S[i]; prev_l, prev_s = lr, sh
            FU[i] = sb and sar[i - 1] >= c[i - 1]
            FD[i] = sr and sar[i - 1] <= c[i - 1]
            XL[i] = FD[i] and m_bear[i] and bull
            XS[i] = FU[i] and m_bull[i] and bear
    return b, dict(L=L, S=S, XL=XL, XS=XS, FU=FU, FD=FD, A=atr(b).to_numpy(float))


def simulate(sym, d, lo, variant, tf):
    d1 = rth(d)
    b, k = indicator(d1, tf)
    bar = pd.Timedelta(minutes=tf)
    C, A = b["close"].to_numpy(float), k["A"]
    O1, C1 = d1["open"], d1["close"]
    out, busy = [], pd.Timestamp.min
    for j in np.flatnonzero(k["L"] | k["S"]):
        s = 1 if k["L"][j] else -1
        E = b.index[j] + bar
        if E < pd.Timestamp(lo) or not (FROM <= E.hour * 60 + E.minute < CUT) or E < busy or E not in O1.index:
            continue
        stop = float(C1[C1.index < E].iloc[-1]) - s * A[j]
        cut = E.normalize() + pd.Timedelta(minutes=CUT)
        due = min(E + HOLD, cut) if variant.startswith("B") else cut
        ex, why = due, "time" if due < cut else "cutoff"
        own = k["XL"] if s > 0 else k["XS"]
        flip = k["FD"] if s > 0 else k["FU"]
        opp = k["S"] if s > 0 else k["L"]
        q = j + 1
        while q < len(b) and b.index[q].normalize() == E.normalize():
            T = b.index[q] + bar
            if T >= due:
                break
            if variant.startswith("B") and s * (C[q] - stop) <= 0:
                ex, why = T, "stop"; break
            if (flip if variant.startswith("C") else own)[q]:
                ex, why = T, "sar flip" if variant.startswith("C") else "exit mark"; break
            if opp[q]:
                ex, why = T, "opposite"; break
            q += 1
        if ex not in O1.index:
            ex = O1.index[O1.index.searchsorted(ex) - 1]
        S0, S1 = float(O1[E]), float(O1[ex])
        out.append(dict(sym=sym, day=E.normalize(), side=s, entry_time=E, exit_time=ex, entry=S0, exit=S1, why=why,
                        R=s * (S1 - S0) / A[j]))
        busy = ex
    return pd.DataFrame(out)


def main():
    client = OR.Client()
    data = {s: load(s, "2023-11-01") for s in ("SPY", "MU")}
    cache, rows, big = {}, [], []
    for tf in (3, 5):
        for v in VARIANTS:
            name = f"{tf}m {v}"
            tr = pd.concat([simulate(s, data[s], OPT_LO, v, tf) for s in ("SPY", "MU")], ignore_index=True)
            pr = [price(client, r, cache) for r in tr.to_dict("records")]
            ok = [p is not None for p in pr]
            print(name, "unpriced:", len(ok) - sum(ok))
            tr = tr[ok].assign(market=[p[1] for p in pr if p], mid=[p[0] for p in pr if p])
            for fill in ("market", "mid"):
                for sym in ("SPY", "MU", "both"):
                    t = tr if sym == "both" else tr[tr.sym == sym]
                    rows.append({"test": name, "fills": fill, "sym": sym, **summary(t, fill)})
            print("  exits ($, market):", tr.groupby("why")["market"].agg(["count", "sum"]).round(0).to_dict("index"))
            print("  calls/puts ($, market):", tr.groupby(np.where(tr.side > 0, "call", "put"))["market"].agg(["count", "sum"]).round(0).to_dict("index"))
            print("  hold minutes (median):", float(((tr.exit_time - tr.entry_time).dt.total_seconds() / 60).median()) if len(tr) else None)
            tb = pd.concat([simulate(s, data[s], "2024-01-02", v, tf) for s in ("SPY", "MU")], ignore_index=True)
            for sym in ("SPY", "MU"):
                t = tb[tb.sym == sym]
                yr = t.groupby(t.day.dt.year)["R"].mean()
                big.append({"test": name, "sym": sym, "trades": len(t), "win%": f"{100 * (t.R > 0).mean():.0f}%",
                            "avg R": f"{t.R.mean():+.3f}", "avg R 2024/25/26": " ".join(f"{x:+.3f}" for x in yr)})
    pd.set_option("display.width", 220)
    print("\n== Options with real prints, 2026-09-14 -> 2026-12-14, 2 contracts ==")
    print(pd.DataFrame(rows).to_string(index=False))
    print("\n== Stock move only, 2024-01-02 -> 2026-12-14 (R = move / ATR14 of that candle size) ==")
    print(pd.DataFrame(big).to_string(index=False))


def main_long(lo="2024-02-01"):
    """Joyeb 2026-12-15: score the long period on OPTION prices, not the stock move (theta, IV and spread decide
    the option P&L). Real Alpaca prints from Feb 2024 (their first month). Written to psar_macd_trend_long.txt."""
    client = OR.Client()
    data = {s: load(s, "2023-11-01") for s in ("SPY", "MU")}
    cache, rows = {}, []
    for tf in (3, 5):
        for v in VARIANTS:
            name = f"{tf}m {v}"
            tr = pd.concat([simulate(s, data[s], lo, v, tf) for s in ("SPY", "MU")], ignore_index=True)
            pr = [price(client, r, cache) for r in tr.to_dict("records")]
            ok = [p is not None for p in pr]
            print(name, "trades", len(tr), "unpriced", len(ok) - sum(ok), "api calls so far", client.calls, flush=True)
            tr = tr[ok].assign(market=[p[1] for p in pr if p], mid=[p[0] for p in pr if p])
            tr["year"] = tr.day.dt.year.astype(str)
            for sym in ("SPY", "MU"):
                for yr, t in [("all", tr[tr.sym == sym])] + list(tr[tr.sym == sym].groupby("year")):
                    x = t["market"]
                    rows.append({"test": name, "sym": sym, "year": yr, "trades": len(t),
                                 "win%": f"{100 * (x > 0).mean():.0f}%", "market $": f"{x.sum():+,.0f}",
                                 "mid $": f"{t['mid'].sum():+,.0f}",
                                 "PF": f"{x[x > 0].sum() / -x[x < 0].sum():.2f}" if (x < 0).any() else "inf",
                                 "stock right, option lost": f"{100 * ((t.R > 0) & (x <= 0)).sum() / max((t.R > 0).sum(), 1):.0f}%"})
    pd.set_option("display.width", 220)
    print(f"\n== Options with real prints, {lo} -> 2026-12-14, 2 contracts, market = minus modelled half spread each side ==")
    print("'stock right, option lost' = share of trades where the stock moved the right way but the option still lost")
    print(pd.DataFrame(rows).to_string(index=False))


def mu_prices(client, tr, cache):
    """Entry/exit option prints and days to expiry for each trade (same contract choice as price())."""
    rows = []
    for r in tr.to_dict("records"):
        day, call = r["day"], r["side"] > 0
        key = ("MU", day, call)
        if key not in cache:
            cache[key] = OR._contracts_for_day(client, "MU", day, call, float(r["entry"]), pd.Timestamp("2026-12-15"))
        cs = [c for c in cache[key] if pd.Timestamp(c[0]) >= day]
        if not cs:
            continue
        exp = min(c[0] for c in cs)
        occ = min((c for c in cs if c[0] == exp), key=lambda c: (abs(c[1] - r["entry"]), c[1]))[2]
        bars = OR._day_bars(client, occ, day, pd.Timestamp("2026-12-15"))
        p_in, _ = OR.price_at(bars, r["entry_time"], "o")
        p_out, _ = OR.price_at(bars, r["exit_time"], "o")
        if p_in is not None and p_out is not None:
            rows.append({**r, "occ": occ, "p_in": p_in, "p_out": p_out, "dte": (pd.Timestamp(exp) - day).days})
    return pd.DataFrame(rows)


def pnl(t, k):
    """2 contracts; k = half spread as a share of the option price each side (lab model: 1.5%, floor $0.02 + fee)."""
    if k == 0:
        return 200 * (t.p_out - t.p_in)
    hs = lambda p: np.maximum(0.02, k * p) + 0.0065
    return 200 * (np.maximum(t.p_out - hs(t.p_out), 0) - (t.p_in + hs(t.p_in)))


def main_mu(lo="2024-02-01"):
    """Joyeb 2026-12-15: Micron only. MU's result turns on the bid/ask cost, so show it across spread sizes."""
    client = OR.Client()
    d = load("MU", "2023-11-01")
    cache, rows, ks = {}, [], (0, 0.005, 0.01, 0.015)
    pd.set_option("display.width", 220)
    for tf in (3, 5):
        for v in VARIANTS:
            name = f"{tf}m {v}"
            t = mu_prices(client, simulate("MU", d, lo, v, tf), cache)
            t["year"] = t.day.dt.year
            grid = np.arange(0, 0.0301, 0.0005)
            tot = [pnl(t, k).sum() for k in grid]
            be = next((f"{100 * k:.2f}%" for k, x in zip(grid, tot) if x < 0), ">3%")
            row = {"test": name, "trades": len(t), "avg option $": f"{t.p_in.mean():.2f}"}
            for k in ks:
                row[f"half spread {100 * k:g}%"] = f"{pnl(t, k).sum():+,.0f}"
            row["breaks even at"] = be
            rows.append(row)
            if v.startswith("A"):
                t = t.assign(model=pnl(t, 0.015), mid=pnl(t, 0), half=pnl(t, 0.005))
                print(f"\n-- {name}: by year / days to expiry / side ($; mid, 0.5%, 1.5% model) --")
                for col, lab in (("year", "year"), (pd.cut(t.dte, [-1, 0, 1, 3, 99], labels=["0", "1", "2-3", "4+"]), "DTE"),
                                 (np.where(t.side > 0, "call", "put"), "side")):
                    g = t.groupby(col, observed=True)[["mid", "half", "model"]].agg(["sum"]).round(0)
                    g.columns = ["mid", "0.5%", "1.5% model"]
                    g.insert(0, "trades", t.groupby(col, observed=True).size())
                    print(g.to_string(), "\n")
                eq = t.sort_values("exit_time")["half"].cumsum()
                print("max drawdown at 0.5% half spread: $", f"{(eq - eq.cummax()).min():,.0f}",
                      "| worst day:", f"{t.groupby('day')['half'].sum().min():,.0f}")
    print(f"\n== MU options, real prints {lo} -> 2026-12-14, 2 contracts. Columns = total $ at each half spread "
          "(share of the option price paid on each side; lab model 1.5%) ==")
    print(pd.DataFrame(rows).to_string(index=False))


if __name__ == "__main__":
    {"long": main_long, "mu": main_mu}.get((sys.argv[1:] or [""])[0], main)()
