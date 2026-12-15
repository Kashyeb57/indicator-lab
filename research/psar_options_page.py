"""Local chart of the Micron option buys from research/psar_macd_trend.py (Joyeb 2026-12-15).

Writes data/psar_page/ (git-ignored): index.html, lwc.js, trades.json and one JSON per trade day. Each day shows MU
candles with the indicator (EMA 7, EMA 200, SAR dots, its Long/Short/Exit marks) and every option bought, and under
it the bought contract's own 1-minute chart with the buy and sell. Version "own exits" (A), 5m and 3m, Feb 2024 on.
Times are shown in Chicago time. Net = after the lab's spread model (1.5% each side); mid = print to print.
Option bars come from the disk cache filled by the backtest. Serve: python -m http.server 8610 --directory data/psar_page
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

from bot_filters import load
from lab import optreal as OR
from lab.indicators.psar_ema200 import psar
from psar_macd_trend import VARIANTS, indicator, mu_prices, pine_ema, pnl, rth, simulate

OUT = ROOT / "data" / "psar_page"
TODAY = pd.Timestamp("2026-12-15")
CT = pd.Timedelta(hours=1)                      # New York -> Chicago, always one hour


def ts(t):
    """Chicago clock time as chart seconds."""
    return int((pd.Timestamp(t) - CT - pd.Timestamp("1970-01-01")) // pd.Timedelta(seconds=1))


def r2(x):
    return None if not np.isfinite(x) else round(float(x), 4)


def main():
    client = OR.Client()
    d = load("MU", "2023-11-01")
    d1 = rth(d)
    OUT.mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / "live" / "static" / "lwc.js", OUT / "lwc.js")
    shutil.copy(Path(__file__).with_name("psar_options_page.html"), OUT / "index.html")
    trades, cache = [], {}
    for tf in (5, 3):
        bar = pd.Timedelta(minutes=tf)
        t = mu_prices(client, simulate("MU", d, "2024-02-01", VARIANTS[0], tf), cache)
        t = t.assign(net=pnl(t, 0.015), mid=pnl(t, 0))
        b, k = indicator(d1, tf)
        c = b["close"].to_numpy(float)
        e7, e200 = pine_ema(c, 7), pine_ema(c, 200)
        sar, _ = psar(b["high"], b["low"], c, 0.02, 0.02, 0.2)
        days = b.index.normalize()
        for day, g in t.groupby("day"):
            sel = np.flatnonzero(days == day)
            T = [ts(x) for x in b.index[sel]]
            marks = []
            for key, pos, shape, text in (("L", "belowBar", "arrowUp", "Long"), ("S", "aboveBar", "arrowDown", "Short"),
                                          ("XL", "aboveBar", "arrowDown", "Exit L"), ("XS", "belowBar", "arrowUp", "Exit S")):
                marks += [dict(time=T[n], position=pos, shape=shape, text=text) for n, i in enumerate(sel) if k[key][i]]
            opts = {}
            for occ in g["occ"].unique():
                ob = OR._day_bars(client, occ, day, TODAY)
                opts[occ] = [dict(time=ts(x), open=r.o, high=r.h, low=r.l, close=r.c) for x, r in ob.iterrows()]
            page = dict(candles=[dict(time=T[n], open=r.open, high=r.high, low=r.low, close=r.close)
                                 for n, r in enumerate(b.iloc[sel].itertuples())],
                        e7=[dict(time=T[n], value=r2(e7[i])) for n, i in enumerate(sel) if np.isfinite(e7[i])],
                        e200=[dict(time=T[n], value=r2(e200[i])) for n, i in enumerate(sel) if np.isfinite(e200[i])],
                        sar=[dict(time=T[n], value=r2(sar[i])) for n, i in enumerate(sel) if np.isfinite(sar[i])],
                        marks=marks, opts=opts)
            (OUT / f"{tf}m_{day:%Y%m%d}.json").write_text(json.dumps(page), encoding="utf-8")
            for r in g.itertuples():
                last = b.index[sel][b.index[sel] <= r.exit_time - pd.Timedelta(minutes=1)]
                trades.append(dict(tf=tf, day=f"{day:%Y-%m-%d}", kind="CALL" if r.side > 0 else "PUT", occ=r.occ,
                                   strike=float(r.occ[-8:]) / 1000, dte=int(r.dte), why=r.why,
                                   sig=ts(r.entry_time - bar), sig_out=ts(last[-1]) if len(last) else ts(r.exit_time),
                                   tin=ts(r.entry_time), tout=ts(r.exit_time),
                                   t_in=f"{r.entry_time - CT:%H:%M}", t_out=f"{r.exit_time - CT:%H:%M}",
                                   s_in=r.entry, s_out=r.exit, p_in=r.p_in, p_out=r.p_out,
                                   net=round(float(r.net)), mid=round(float(r.mid))))
        print(f"{tf}m: {len(t)} trades on {t.day.nunique()} days")
    (OUT / "trades.json").write_text(json.dumps(trades), encoding="utf-8")


if __name__ == "__main__":
    main()
