"""Local chart of every option trade of the paper bot's rule (main SATS-SS signal), last year (Joyeb 2026-12-15).

One options-only chart per symbol: the held contract's 1-minute prices from buy to exit, trade after trade, calls and
puts together, each labelled CALL/PUT with strike, expiry, price paid, exit price and $. No stock chart.
Rule = research/bot_filters.py "base", copied from paperbot/bot.py: SATS flip kept by a SuperSmoother 12/26 turn, 3m,
signal close 08:35-14:20 CT, 1 ATR close stop / SATS against / 30 min / cutoff, 2 contracts, SPY same-day expiry,
MU nearest expiry, strike nearest the price. Real Alpaca prints; net = after the lab's spread model; Chicago time.
SIP bars (the bot reads IEX, so a few trades differ). Today's open trades are priced at the last print.
Writes data/sats_page/ (git-ignored). Usage: python research/sats_options_page.py [start, default one year back]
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
import pandas as pd

from bot_filters import QTY, TODAY, contract, load, simulate
from lab import optreal as OR
from lab.forward import half_spread

OUT = ROOT / "data" / "sats_page"
CT = pd.Timedelta(hours=1)                      # New York -> Chicago, always one hour
LOOK = pd.Timedelta(minutes=OR.LOOK)


def ts(t):
    """Chicago clock time as chart seconds."""
    return int((pd.Timestamp(t) - CT - pd.Timestamp("1970-01-01")) // pd.Timedelta(seconds=1))


def main(lo=None):
    lo = lo or f"{TODAY - pd.DateOffset(years=1):%Y-%m-%d}"
    client = OR.Client()
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*_2*.json"):           # per-day files of the earlier two-chart page
        old.unlink()
    shutil.copy(ROOT / "live" / "static" / "lwc.js", OUT / "lwc.js")
    shutil.copy(Path(__file__).with_name("sats_options_page.html"), OUT / "index.html")
    trades, cache = [], {}
    for sym in ("MU", "SPY"):
        d = load(sym, "2023-11-01")
        end = d.index.max()
        tr = simulate(sym, d, lo, "base")
        n0 = len(trades)
        for t in tr.to_dict("records"):
            c = contract(client, t, cache)
            if c is None:
                continue
            occ, exp = c
            day = t["day"]
            bars = OR._day_bars(client, occ, day, TODAY)
            p_in, _ = OR.price_at(bars, t["entry_time"], "o")
            p_out, _ = OR.price_at(bars, t["exit_time"], "o")
            if p_in is None or p_out is None:
                continue
            seg = bars.loc[t["entry_time"]:t["exit_time"]]
            if seg.empty:                           # no print inside the hold: the prints used for the fills
                seg = bars.loc[t["entry_time"] - LOOK:t["exit_time"] + LOOK]
            open_now = day == end.normalize() and t["exit_time"] >= end and t["why"] in ("time", "cutoff")
            trades.append(dict(sym=sym, day=f"{day:%Y-%m-%d}", kind="CALL" if t["side"] > 0 else "PUT", occ=occ,
                               strike=float(occ[-8:]) / 1000, exp=exp, dte=(pd.Timestamp(exp) - day).days,
                               why="open, last print" if open_now else t["why"],
                               t_in=f"{t['entry_time'] - CT:%H:%M}", t_out=f"{t['exit_time'] - CT:%H:%M}",
                               s_in=t["entry"], s_out=t["exit"], p_in=p_in, p_out=p_out,
                               net=round(100 * QTY * (max(p_out - half_spread(sym, p_out), 0) - (p_in + half_spread(sym, p_in)))),
                               mid=round(100 * QTY * (p_out - p_in)),
                               bars=[[ts(x), v.o, v.h, v.l, v.c] for x, v in seg.iterrows()]))
        print(sym, len(trades) - n0, "trades priced of", len(tr), "| api calls", client.calls, flush=True)
    (OUT / "trades.json").write_text(json.dumps(trades), encoding="utf-8")


if __name__ == "__main__":
    main(*sys.argv[1:2])
