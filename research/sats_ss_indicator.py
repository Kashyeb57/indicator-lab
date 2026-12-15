"""The SATS-SS INDICATOR's own trades on options, not the paper bot's rule (Joyeb 2026-12-15).

Indicator = lab/indicators/sats_ehlers_b1 (his TradingView "SATS-SS" was ported from it), default settings:
SATS flip kept when the SuperSmoother 12/26 turns the same way on that 3m bar or 1 before; BUY day / SELL day fresh
start (first of the first 2 candles agreeing with yesterday's SATS trend + SuperSmoother slope); a skipped (grey) flip
against the position -> FLAT. Trade rule (fixed before the run), no bot filters, stop, 30-min cap or hours window:
  BUY / BUY day  -> buy 2 ATM calls     SELL / SELL day -> buy 2 ATM puts     (SPY same-day, MU nearest expiry)
  exit: the opposite signal (reverse in the same minute) | FLAT | 15:55 NY (the indicator's end-of-day exit)
  entry and exit at the 3m candle close (filled at that minute's open), entries 09:33-15:55 NY. Real Alpaca prints.
Usage: python research/sats_ss_indicator.py  -> research/sats_ss_indicator.txt
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))
import numpy as np
import pandas as pd

from bot_filters import load, price
from lab import optreal as OR
from lab.indicators import sats_ehlers as base
from lab.indicators import sats_ehlers_b1 as IND
from lab.odte import atr, resample

BAR = pd.Timedelta(minutes=3)
START, EOD = 9 * 60 + 33, 15 * 60 + 55


def trades(sym, d, lo):
    """Every trade of the indicator's own signals from `lo` on."""
    t = d.index.hour * 60 + d.index.minute
    d1 = d[(t >= 570) & (t < 960)]
    b = resample(d1, 3)
    p = IND.DEFAULTS
    ev = base._all_events(b, **p)
    items = sorted([(x, int(s), bool(k), "flip") for x, s, k in zip(ev.index, ev["trend"], ev["kept"])]
                   + [(x, int(s), True, "day start") for x, s in base._day_start_events(b, **p)], key=lambda x: x[0])
    A = atr(b)
    O1 = d1["open"]
    fill = lambda T: T if T in O1.index else O1.index[O1.index.searchsorted(T) - 1]     # else the last minute before
    out, cur = [], None
    lo = pd.Timestamp(lo)

    def close(T, why):
        x = fill(T)
        out.append({**cur, "exit_time": x, "exit": float(O1[x]), "why": why,
                    "R": cur["side"] * (float(O1[x]) - cur["entry"]) / cur["atr"]})

    for t0, s, kept, src in items:
        T = t0 + BAR                                               # the candle's close = decision minute
        if cur is not None and T > cur["eod"]:
            close(cur["eod"], "end of day"); cur = None
        if cur is not None and s != cur["side"]:
            close(T, "opposite" if kept else "flat"); cur = None
        m = T.hour * 60 + T.minute
        if kept and cur is None and T >= lo and START <= m < EOD and T in O1.index:
            cur = dict(sym=sym, day=T.normalize(), side=s, entry_time=T, entry=float(O1[T]), atr=float(A[t0]),
                       eod=T.normalize() + pd.Timedelta(minutes=EOD), signal=src)
    if cur is not None:
        close(min(cur["eod"], d1.index[-1]), "end of day" if cur["eod"] <= d1.index[-1] else "open, last print")
    return pd.DataFrame(out).drop(columns=["eod", "atr"])


def main(lo="2024-02-01"):
    client = OR.Client()
    cache, rows = {}, []
    pd.set_option("display.width", 220)
    for sym in ("MU", "SPY"):
        tr = trades(sym, load(sym, "2023-11-01"), lo)
        pr = [price(client, r, cache) for r in tr.to_dict("records")]
        ok = [x is not None for x in pr]
        tr = tr[ok].assign(market=[x[1] for x in pr if x], mid=[x[0] for x in pr if x])
        hold = (tr.exit_time - tr.entry_time).dt.total_seconds() / 60
        print(f"{sym}: {len(tr)} trades ({len(ok) - sum(ok)} unpriced), median hold {hold.median():.0f} min, "
              f"exits {tr.why.value_counts().to_dict()}, api calls {client.calls}")
        print("  by exit ($ market):", tr.groupby("why")["market"].agg(["count", "sum"]).round(0).to_dict("index"))
        print("  by signal ($ market):", tr.groupby("signal")["market"].agg(["count", "sum"]).round(0).to_dict("index"))
        for yr, t in [("all", tr)] + list(tr.groupby(tr.day.dt.year)):
            x = t["market"]
            for side, u in (("both", t), ("calls", t[t.side > 0]), ("puts", t[t.side < 0])):
                rows.append({"sym": sym, "year": yr, "side": side, "trades": len(u), "win%": f"{100 * (u.market > 0).mean():.0f}%",
                             "market $": f"{u.market.sum():+,.0f}", "mid $": f"{u['mid'].sum():+,.0f}",
                             "stock R avg": f"{u.R.mean():+.3f}",
                             "PF": f"{u.market[u.market > 0].sum() / -u.market[u.market < 0].sum():.2f}" if (u.market < 0).any() else "inf"})
    print(f"\n== SATS-SS indicator's own trades on options, real prints {lo} -> today, 2 contracts; "
          "market = modelled half spread each side ==")
    print(pd.DataFrame(rows).to_string(index=False))


if __name__ == "__main__":
    main(*sys.argv[1:2])
