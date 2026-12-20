"""Paper bot: enter on the 5-minute TWO-COLOUR triangle instead of the 3-minute SATS-SS signal (Joyeb 2026-12-17).
Everything else stays as paperbot/bot.py has it. Fixed before the run:
  entry   SATS flip on 5m candles kept by the SuperSmoother 12/26 turn on the flip candle or 1 before (the bot's rule,
          on 5m) AND the Ultimate Smoother 12/26 turned the same way on that candle or 1 before: the chart's
          green/red + purple triangle (sats-brain overlay 'both'). Signal candle close from 9:30 NY (8:30 CT).
  volume  signal candle volume vs the mean of the 20 five-minute candles before it: above / at or below.
  exits   unchanged: 1 ATR stop (ATR of the last completed 3m candle at entry, from the last 1m close), only a
          completed 3m candle CLOSE past it | 3m SATS trend against the trade | 30 min after the signal | cutoff
          15:20 NY options, 15:55 stock. Options also take profit once up $150 (SPY) / $300 (MU) a contract on a 1m
          print (the bot reads the position each minute), sold at the next minute's open.
  size    1 contract (SPY same-day, MU nearest expiry, strike nearest the price) / 1 share.
  compare today's bot: 3m signal, options from 9:35 NY (8:35 CT), same exits and take profit.
  5m exits (Joyeb 2026-12-18, second run): the same entries, but the stop is 1 ATR of the 5m signal candle checked on
          completed 5m closes and the SATS-against exit uses the 5m trend; 30 min, cutoffs and take profit unchanged.
Real Alpaca option prints 2024-02-01 -> 2026-12-15. market = the lab's half-spread model each side, mid = print to print.
No 30-minute limit (Joyeb 2026-12-19, third run, "when trend is on my side, why should I get out"): the same 5m
          entries and exits without the 30 min one, so a trade runs until the stop, SATS against, take profit or cutoff;
          and without the take profit too (Joyeb, same day): only the stop, SATS against and the cutoff.
Usage: python research/bot_5m_twin.py            -> research/bot_5m_twin.txt
       python research/bot_5m_twin.py nohold     -> research/bot_5m_twin_nohold.txt
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))
import numpy as np
import pandas as pd

import bot_filters as BF
from bot_filters import TODAY, TfCtx, contract, load, summary
from lab import optreal as OR
from lab.forward import _Ctx, half_spread

LO = pd.Timestamp("2024-02-01")
HOLD = pd.Timedelta(minutes=30)
CUT = {"options": 15 * 60 + 20, "stock": 15 * 60 + 55}
TP = {"SPY": 150, "MU": 300}
ONE = pd.Timedelta(minutes=1)


def five_min_signals(ctx):
    """(signal close time, side, volume above its 20-candle mean) of every 5m two-colour triangle."""
    b = ctx.b
    vol = b["volume"].to_numpy(float)
    avg = pd.Series(vol).rolling(20).mean().shift(1).to_numpy()
    out = [(b.index[j] + pd.Timedelta(minutes=5), s, bool(vol[j] > avg[j])) for j, s in ctx.twin_signals() if avg[j] > 0]
    return out, len(ctx.scalp_signals(0, 24 * 60))


def simulate(sym, d, c3, signals, start, cut, tf=3, hold=HOLD, touch=False):
    """The bot's trades for these signals: one at a time, exits on c3's candles. hold=None: no time limit.
    touch=True (Joyeb 2026-12-19, comparison only): the stop fires when any 1m low (long) / high (short) reaches it,
    out at the next minute's open (a bot checking each minute), instead of on a candle CLOSE past it."""
    b, trend, A3, C3 = c3.b, c3.raw_trend, c3.A3, c3.b["close"].to_numpy(float)
    close3 = b.index + pd.Timedelta(minutes=tf)
    t = d.index.hour * 60 + d.index.minute
    d = d[(d.index >= LO) & (t >= 570) & (t < 960)]
    O1, C1 = d["open"], d["close"]
    X1 = {1: d["low"].to_numpy(float), -1: d["high"].to_numpy(float)}
    out, busy = [], pd.Timestamp.min
    for E, s, hv in signals:
        if E < LO or not (start <= E.hour * 60 + E.minute < cut) or E < busy or E not in O1.index:
            continue
        k = close3.searchsorted(E, side="right") - 1                 # last exit-size candle closed by the entry
        if k < 0 or not (A3[k] > 0):
            continue
        px = float(C1.iloc[C1.index.searchsorted(E) - 1])            # the bot's "near" price: last 1m close
        stop, day = px - s * A3[k], E.normalize()
        end = day + pd.Timedelta(minutes=cut)
        due = end if hold is None else min(E + hold, end)
        ex, why = due, "time" if due < end else "cutoff"
        q = b.index.searchsorted(E)                                  # candles starting at/after the signal end
        while q < len(b) and b.index[q].normalize() == day:
            T = close3[q]
            if T >= due:
                break
            if not touch and s * (C3[q] - stop) <= 0:
                ex, why = T, "stop"
                break
            if trend[q] != s:
                ex, why = T, "flip"
                break
            q += 1
        if touch:
            i0, i1 = O1.index.searchsorted(E), O1.index.searchsorted(ex)
            hit = np.flatnonzero(s * (X1[s][i0:i1] - stop) <= 0)
            if len(hit):
                ex, why = O1.index[i0 + hit[0]] + ONE, "stop (touch)"
        if ex not in O1.index:
            ex = O1.index[O1.index.searchsorted(ex) - 1]
        out.append(dict(sym=sym, day=day, side=s, high_vol=hv, entry_time=E, exit_time=ex,
                        entry=float(O1[E]), exit=float(O1[ex]), why=why))
        busy = ex                                                    # same-minute re-entry allowed (bot exits first)
    return pd.DataFrame(out)


def price(client, tr, cache, tp=True):
    """1 contract on real prints, with the take profit unless tp=False. dict(mid, market, why) or None."""
    c = contract(client, tr, cache)
    if c is None:
        return None
    sym = tr["sym"]
    bars = OR._day_bars(client, c[0], tr["day"], TODAY)
    p_in, _ = OR.price_at(bars, tr["entry_time"], "o")
    if p_in is None:
        return None
    paid = p_in + half_spread(sym, p_in)
    ex, why = tr["exit_time"], tr["why"]
    seen = bars[(bars.index >= tr["entry_time"]) & (bars.index + ONE <= ex)]   # prints the bot sees before the exit
    hit = seen.index[100 * (seen["c"] - paid) >= TP[sym]]
    if tp and len(hit):
        ex, why = hit[0] + ONE, "take profit"
    p_out, _ = OR.price_at(bars, ex, "o")
    if p_out is None:
        return None
    return {"mid": 100 * (p_out - p_in), "market": 100 * (max(p_out - half_spread(sym, p_out), 0) - paid), "opt_why": why,
            "occ": c[0], "exp": c[1], "p_in": p_in, "p_out": p_out, "t_out": ex,
            "bars": bars}                                            # the day's prints, for bot_5m_twin_page.py


def main(nohold=False):
    global TODAY
    TODAY = BF.TODAY = pd.Timestamp.now(tz="America/New_York").tz_localize(None).normalize()   # data to the last session
    client, cache, rows, stock = OR.Client(), {}, [], []
    runs = [("today: 3m signal", "3m", None, 9 * 60 + 35, 3, HOLD, True)] + [
        (f"5m two-colour{v}, {x}m exits", "5m", hv, 570, x, HOLD, True) for x in (3, 5)
        for v, hv in (("", None), (" vol above avg", True), (" vol below avg", False))]
    if nohold:
        runs = [(f"5m two-colour, {x}m exits, {n}", "5m", None, 570, x, h, tp) for x in (3, 5)
                for n, h, tp in (("30 min + TP", HOLD, True), ("no time limit + TP", None, True),
                                 ("no time limit, no TP", None, False))]
    for sym in ("SPY", "MU"):
        d = load(sym, "2023-11-01")
        c3, c5 = _Ctx(sym, d, LO), TfCtx(d, 5)
        five, n5 = five_min_signals(c5)
        assert sum(x[2] for x in five) + sum(not x[2] for x in five) == len(five) <= n5
        print(f"{sym}: 5m kept signals {n5}, two-colour {len(five)} "
              f"(vol above avg {sum(x[2] for x in five)}, below {sum(not x[2] for x in five)})", flush=True)
        sig = {"3m": [(c3.b.index[j] + pd.Timedelta(minutes=3), s, None) for j, s in c3.scalp_signals(0, 24 * 60)],
               "5m": five}
        for name, src, hv, start, xtf, hold, tp in runs:
            chosen = [x for x in sig[src] if hv is None or x[2] == hv]
            cx = c3 if xtf == 3 else c5
            tr = simulate(sym, d, cx, chosen, start, CUT["options"], xtf, hold)
            pr = [price(client, r, cache, tp) for r in tr.to_dict("records")]
            ok = [p is not None for p in pr]
            tr = tr[ok].assign(**{k: [p[k] for p in pr if p] for k in ("mid", "market", "opt_why")})
            yr = tr.groupby(tr.day.dt.year)["market"].sum()
            rows.append({"test": name, "sym": sym, **summary(tr, "market"), "mid $": f"{tr['mid'].sum():+,.0f}",
                         "exits": " ".join(f"{k}:{v}" for k, v in tr.opt_why.value_counts().items()),
                         "TP hits": int((tr.opt_why == "take profit").sum()), "unpriced": len(ok) - sum(ok),
                         "market $ 2024/25/26": " ".join(f"{yr.get(y, 0):+,.0f}" for y in (2024, 2025, 2026))})
            st = simulate(sym, d, cx, chosen, 570, CUT["stock"], xtf, hold)
            pnl = st.side * (st.exit - st.entry)
            stock.append({"test": name, "sym": sym, "trades": len(st), "win%": f"{100 * (pnl > 0).mean():.0f}%",
                          "$ (1 share)": f"{pnl.sum():+,.0f}", "avg $": f"{pnl.mean():+.2f}",
                          "avg hold min": f"{((st.exit_time - st.entry_time).dt.total_seconds() / 60).mean():.0f}",
                          "exits": " ".join(f"{k}:{v}" for k, v in st.why.value_counts().items())})
            print(f"  {name}: {len(tr)} option trades priced, api calls {client.calls}", flush=True)
    pd.set_option("display.width", 250)
    print(f"\n== Options, 1 contract, take profit $150 SPY / $300 MU, real prints {LO:%Y-%m-%d} -> {TODAY:%Y-%m-%d} "
          "(market = modelled half spread each side) ==")
    print(pd.DataFrame(rows).to_string(index=False))
    print("\n== Stock sleeve, 1 share, same entries (from 8:30 CT, cutoff 2:55 CT) ==")
    print(pd.DataFrame(stock).to_string(index=False))


if __name__ == "__main__":
    main("nohold" in sys.argv[1:])
