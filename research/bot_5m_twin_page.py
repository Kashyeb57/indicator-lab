"""Local chart of every option trade of the last 5 trading days: today's paper bot (3m signal) next to the 5-minute
two-colour entry with 3m exits and with 5m exits (Joyeb 2026-12-19). Same trades and pricing as research/bot_5m_twin.py
(1 contract, take profit $150 SPY / $300 MU, real Alpaca prints, market = modelled half spread each side).
Writes data/twin_page/ (git-ignored). Usage: python research/bot_5m_twin_page.py [days, default 5]
Serve: python -m http.server 8612 --directory data/twin_page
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

import bot_5m_twin as T
import bot_filters as BF
from lab import optreal as OR
from lab.forward import _Ctx
from sats_options_page import CT, LOOK, ts

OUT = ROOT / "data" / "twin_page"
NOW = pd.Timestamp.now(tz="America/New_York").tz_localize(None).normalize()
BF.TODAY = T.TODAY = NOW                    # contract lists and option bars up to today (the backtest stopped 2026-12-15)
RUNS = [("Today's bot: 3m signal", "3m", 9 * 60 + 35, 3), ("5m two-colour, 3m exits", "5m", 570, 3),
        ("5m two-colour, 5m exits", "5m", 570, 5)]


def main(n=5):
    client, cache, trades = OR.Client(), {}, []
    OUT.mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / "live" / "static" / "lwc.js", OUT / "lwc.js")
    shutil.copy(Path(__file__).with_name("bot_5m_twin_page.html"), OUT / "index.html")
    for sym in ("SPY", "MU"):
        d = BF.load(sym, "2023-11-01")
        lo = pd.Timestamp(sorted(set(d.index.normalize()))[-int(n)])
        c3, c5 = _Ctx(sym, d, T.LO), BF.TfCtx(d, 5)
        sig = {"3m": [(c3.b.index[j] + pd.Timedelta(minutes=3), s, None) for j, s in c3.scalp_signals(0, 24 * 60)],
               "5m": T.five_min_signals(c5)[0]}
        for name, src, start, xtf in RUNS:
            tr = T.simulate(sym, d, c3 if xtf == 3 else c5, [x for x in sig[src] if x[0] >= lo], start,
                            T.CUT["options"], xtf)
            for t in tr.to_dict("records"):
                p = T.price(client, t, cache)
                if p is None:
                    continue
                seg = p["bars"].loc[t["entry_time"]:p["t_out"]]
                if seg.empty:                       # no print inside the hold: the prints used for the fills
                    seg = p["bars"].loc[t["entry_time"] - LOOK:p["t_out"] + LOOK]
                trades.append(dict(run=name, sym=sym, day=f"{t['day']:%Y-%m-%d}", kind="CALL" if t["side"] > 0 else "PUT",
                                   occ=p["occ"], strike=float(p["occ"][-8:]) / 1000, exp=p["exp"],
                                   dte=(pd.Timestamp(p["exp"]) - t["day"]).days, why=p["opt_why"],
                                   vol="" if t["high_vol"] is None else ("vol above avg" if t["high_vol"] else "vol below avg"),
                                   t_in=f"{t['entry_time'] - CT:%H:%M}", t_out=f"{p['t_out'] - CT:%H:%M}",
                                   s_in=t["entry"], p_in=p["p_in"], p_out=p["p_out"],
                                   net=round(p["market"]), mid=round(p["mid"]),
                                   bars=[[ts(x), v.o, v.h, v.l, v.c] for x, v in seg.iterrows()]))
            print(sym, name, sum(x["run"] == name and x["sym"] == sym for x in trades), "of", len(tr), "priced", flush=True)
    (OUT / "trades.json").write_text(json.dumps(trades), encoding="utf-8")


if __name__ == "__main__":
    main(*sys.argv[1:2])
