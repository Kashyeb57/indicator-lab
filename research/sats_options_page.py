"""Local chart of every trade of the paper bot's options rule (main SATS-SS signal), MU and SPY (Joyeb 2026-12-15).

Rule = research/bot_filters.py "base", copied from paperbot/bot.py: SATS flip kept by a SuperSmoother 12/26 turn, 3m,
signal close 08:35-14:20 CT, 1 ATR close stop / SATS against / 30 min / cutoff, 2 contracts, SPY same-day expiry,
MU nearest expiry, strike nearest the price. Each trade day: 3m candles with the SATS line (green up, red down), the
bot's kept signals (white BUY/SELL) and the flips it skipped (grey dots), every option bought with its strike and
EXPIRY, the sell with $, and the contract's own 1-minute chart. Real Alpaca prints; net = after the lab's spread model.
SIP bars (the bot reads IEX, so a few trades differ). Chicago time. Today's open trades are priced at the last print.
Writes data/sats_page/ (git-ignored). Usage: python research/sats_options_page.py [start, default 2024-02-01]
Serve: python -m http.server 8611 --directory data/sats_page
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))
import numpy as np
import pandas as pd

from bot_filters import QTY, TODAY, contract, load, simulate
from lab import optreal as OR
from lab.forward import _Ctx, half_spread
from lab.indicators import sats

OUT = ROOT / "data" / "sats_page"
CT = pd.Timedelta(hours=1)                      # New York -> Chicago, always one hour


def ts(t):
    """Chicago clock time as chart seconds."""
    return int((pd.Timestamp(t) - CT - pd.Timestamp("1970-01-01")) // pd.Timedelta(seconds=1))


def main(lo="2024-02-01"):
    client = OR.Client()
    OUT.mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / "live" / "static" / "lwc.js", OUT / "lwc.js")
    shutil.copy(Path(__file__).with_name("sats_options_page.html"), OUT / "index.html")
    trades, cache = [], {}
    for sym in ("MU", "SPY"):
        d = load(sym, "2023-11-01")
        end = d.index.max()
        tr = simulate(sym, d, lo, "base")
        ctx = _Ctx(sym, d, lo)
        b = ctx.b
        r = sats._run(b, tf_minutes=3)
        line, trend = r["st_line"].to_numpy(float), r["trend"].to_numpy()
        kept = {j for j, _ in ctx.scalp_signals(0, 24 * 60)}
        days = b.index.normalize()
        for day, g in tr.groupby("day"):
            rows, opts = [], {}
            for t in g.to_dict("records"):
                c = contract(client, t, cache)
                if c is None:
                    continue
                occ, exp = c
                bars = OR._day_bars(client, occ, day, TODAY)
                p_in, _ = OR.price_at(bars, t["entry_time"], "o")
                p_out, _ = OR.price_at(bars, t["exit_time"], "o")
                if p_in is None or p_out is None:
                    continue
                opts.setdefault(occ, [dict(time=ts(x), open=v.o, high=v.h, low=v.l, close=v.c) for x, v in bars.iterrows()])
                open_now = day == end.normalize() and t["exit_time"] >= end and t["why"] in ("time", "cutoff")
                rows.append(dict(sym=sym, day=f"{day:%Y-%m-%d}", kind="CALL" if t["side"] > 0 else "PUT", occ=occ,
                                 strike=float(occ[-8:]) / 1000, exp=exp, dte=(pd.Timestamp(exp) - day).days,
                                 why="open, last print" if open_now else t["why"],
                                 sig=ts(t["entry_time"] - pd.Timedelta(minutes=3)),
                                 sig_out=ts(t["exit_time"] - pd.Timedelta(minutes=3)),
                                 tin=ts(t["entry_time"]), tout=ts(t["exit_time"]),
                                 t_in=f"{t['entry_time'] - CT:%H:%M}", t_out=f"{t['exit_time'] - CT:%H:%M}",
                                 s_in=t["entry"], s_out=t["exit"], p_in=p_in, p_out=p_out,
                                 net=round(100 * QTY * (max(p_out - half_spread(sym, p_out), 0) - (p_in + half_spread(sym, p_in)))),
                                 mid=round(100 * QTY * (p_out - p_in))))
            if not rows:
                continue
            sel = np.flatnonzero(days == day)
            T = [ts(x) for x in b.index[sel]]
            marks = []
            for n, i in enumerate(sel):
                if ctx.flip[i]:
                    up = trend[i] > 0
                    marks.append(dict(time=T[n], position="belowBar" if up else "aboveBar", kept=bool(i in kept),
                                      shape=("arrowUp" if up else "arrowDown") if i in kept else "circle",
                                      text=("BUY" if up else "SELL") if i in kept else ""))
            page = dict(candles=[dict(time=T[n], open=v.open, high=v.high, low=v.low, close=v.close)
                                 for n, v in enumerate(b.iloc[sel].itertuples())],
                        line=[dict(time=T[n], value=round(float(line[i]), 4), color="#00E676" if trend[i] > 0 else "#FF5252")
                              for n, i in enumerate(sel) if np.isfinite(line[i])],
                        marks=marks, opts=opts)
            (OUT / f"{sym}_{day:%Y%m%d}.json").write_text(json.dumps(page), encoding="utf-8")
            trades += rows
        print(sym, sum(t["sym"] == sym for t in trades), "trades priced of", len(tr), "| api calls", client.calls, flush=True)
    (OUT / "trades.json").write_text(json.dumps(trades), encoding="utf-8")


if __name__ == "__main__":
    main(*sys.argv[1:2])
