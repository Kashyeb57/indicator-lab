"""Local 5-minute chart of every trade of the new paper bot rule, 2024-02-01 to now (Joyeb 2026-12-19).

Rule (research/bot_5m_twin.py, "5m exits, no time limit, no TP"): enter on the 5m two-colour SATS-SS triangle from
8:30 CT; exit when a 5m candle closes past the 1 ATR stop (ATR of the 5m signal candle), the 5m SATS trend turns
against the trade, or the cutoff (options 2:20 CT, stock 2:55 CT). No time limit, no take profit.
Chart: the stock's 5m candles and SATS line (green up / red down), a triangle on each signal candle, an exit dot on
the candle of the exit fill. MU options: 1 contract on real Alpaca prints (net = the lab's half spread each side);
stock: 1 share, SPY and MU. Chicago time.
Writes data/bot5m_page/ (git-ignored). Usage: python research/bot_5m_chart_page.py
Serve: python -m http.server 8613 --directory data/bot5m_page
"noise" (Joyeb, same day): only the trades the #6 noise-area filter of research/bot_5m_papers.py keeps, with the
upper / lower noise-area boundary drawn (value at each 5m candle's last minute), to data/noise_page/, port 8614.
The band is drawn on the all-trades page too, as a reference line only: the bot's rule does not use it.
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
from lab.forward import TfCtx
from lab.indicators import sats
from sats_options_page import CT, ts
import bot_5m_papers as P

OUT = ROOT / "data" / "bot5m_page"
BF.TODAY = T.TODAY = pd.Timestamp.now(tz="America/New_York").tz_localize(None).normalize()
FIVE = pd.Timedelta(minutes=5)


def rows(sym, d, c5, sig, cut, client=None, cache=None):
    out = []
    for t in T.simulate(sym, d, c5, sig, 570, cut, 5, None).to_dict("records"):
        r = dict(day=f"{t['day']:%Y-%m-%d}", side=int(t["side"]), sig=ts(t["entry_time"] - FIVE),
                 out=ts(t["exit_time"].floor("5min")), t_in=f"{t['entry_time'] - CT:%H:%M}",
                 t_out=f"{t['exit_time'] - CT:%H:%M}", s_in=t["entry"], s_out=t["exit"], why=t["why"],
                 net=round(t["side"] * (t["exit"] - t["entry"]), 2))
        if client:
            p = T.price(client, t, cache, tp=False)
            r.update(net=None, mid=None)
            if p:
                r.update(occ=p["occ"], strike=float(p["occ"][-8:]) / 1000, exp=p["exp"], p_in=p["p_in"],
                         p_out=p["p_out"], net=round(p["market"]), mid=round(p["mid"]))
        out.append(r)
    return out


def bands(d, b):
    """[[time, upper, lower]] at each regular-hours 5m candle (the page hides the segment joining two days)."""
    ub, lb = P.noise_bands(P.rth(d))
    k = b.index + pd.Timedelta(minutes=4)
    ok = k.isin(ub.index)
    u, l = ub.reindex(k[ok]).to_numpy(), lb.reindex(k[ok]).to_numpy()
    return [[ts(x), round(float(a), 2), round(float(c), 2)] for x, a, c in zip(b.index[ok], u, l) if pd.notna(a)]


def main(noise=False):
    global OUT
    if noise:
        OUT = ROOT / "data" / "noise_page"
    client, cache = OR.Client(), {}
    OUT.mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / "live" / "static" / "lwc.js", OUT / "lwc.js")
    shutil.copy(Path(__file__).with_name("bot_5m_chart_page.html"), OUT / "index.html")
    for sym in ("MU", "SPY"):
        d = BF.load(sym, "2023-11-01")
        c5 = TfCtx(d, 5)
        r = sats._run(c5.b, tf_minutes=5)
        sig = P.filtered(d, c5)["#6 noise area breakout"] if noise else T.five_min_signals(c5)[0]
        keep = c5.b.index >= T.LO
        b, line = c5.b[keep], r[keep]
        data = {"bars": [[ts(x), v.open, v.high, v.low, v.close] for x, v in b.iterrows()],
                "line": [[ts(x), round(float(v.st_line), 2), int(v.trend)] for x, v in line.iterrows()
                         if pd.notna(v.st_line)],
                "stock": rows(sym, d, c5, sig, T.CUT["stock"])}
        data["bands"] = bands(d, b)                                      # drawn on both pages (Joyeb), filter only in noise
        if noise:
            data["title"] = "Noise-area filter (#6 Beat the Market): only trades that broke out of the band"
        if sym == "MU":
            data["options"] = rows(sym, d, c5, sig, T.CUT["options"], client, cache)
        assert all(t["sig"] < t["out"] for t in data["stock"] + data.get("options", []))   # exit after the signal candle
        (OUT / f"{sym}.json").write_text(json.dumps(data), encoding="utf-8")
        print(sym, len(data["bars"]), "candles,", len(data["stock"]), "stock trades,",
              len(data.get("options", [])), "option trades | api calls", client.calls, flush=True)


if __name__ == "__main__":
    main(noise="noise" in sys.argv[1:])
