"""'Stocks in play' opening-range test on our symbols (DEV 2019-2023 only).

Idea (Zarattini, Barbon & Aziz, opening-range breakout on 'stocks in play'): trade the direction
of the first 5-minute candle, but only on days when that candle's volume is unusually high
relative to the same candle on previous days (RVOL).

RVOL(day) = volume of 09:30-09:35 / average of the same 5-minute window over the previous 14 sessions.
Signal at 09:35: first candle up -> long/call, down -> short/put (doji days skipped).
Two ways to trade it:
  A) paper-style shares: enter 09:35 open, stop = 10% of 14-day daily ATR, exit at 15:59 close,
     6 bps round-trip cost.
  B) Joyeb's style: buy the option (0DTE SPY/QQQ/IWM, weekly for stocks), 30-minute scalp,
     target 1.5x / stop 1x the 5m ATR (lab.scalp model).
Compared by RVOL bucket, and against the SAME days with a random direction.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd

from lab import options as opt
from lab.odte import atr, resample
from lab.scalp import ScalpRules, simulate, summary

DATA = Path(os.environ.get("ODATA", ROOT / "data" / "alpaca"))
SYMS = ["SPY", "QQQ", "IWM", "MU", "AMD", "META"]
END = "2024-01-01"
COST = 6 / 1e4


def day_table(df1):
    day = df1.index.normalize()
    first = df1[(df1.index.hour == 9) & (df1.index.minute < 35) & (df1.index.minute >= 30)]
    g = first.groupby(first.index.normalize())
    fb = pd.DataFrame({"o": g["open"].first(), "c": g["close"].last(), "v": g["volume"].sum()})
    fb["rvol"] = fb["v"] / fb["v"].rolling(14).mean().shift(1)
    d = df1.groupby(day).agg(h=("high", "max"), l=("low", "min"), c=("close", "last"))
    pc = d["c"].shift(1)
    tr = pd.concat([d.h - d.l, (d.h - pc).abs(), (d.l - pc).abs()], axis=1).max(axis=1)
    fb["datr"] = tr.rolling(14).mean().shift(1)
    fb["side"] = np.sign(fb["c"] - fb["o"])
    return fb.dropna()


def shares_trade(df1, d, side, datr):
    seg = df1[(df1.index >= d + pd.Timedelta(hours=9, minutes=35)) & (df1.index <= d + pd.Timedelta(hours=15, minutes=59))]
    if seg.empty:
        return np.nan
    e = seg["open"].iloc[0]; stop = e - side * 0.10 * datr
    hit = (seg["low"] <= stop) if side > 0 else (seg["high"] >= stop)
    if hit.any():
        first = seg.index[hit.to_numpy().argmax()]
        o = seg.loc[first, "open"]
        x = o if ((o < stop) if side > 0 else (o > stop)) and first != seg.index[0] else stop
    else:
        x = seg["close"].iloc[-1]
    return side * (x / e - 1) - COST


if __name__ == "__main__":
    pd.set_option("display.width", 220)
    rng = np.random.default_rng(0)
    rows, opt_rows = [], []
    for sym in SYMS:
        df1 = pd.read_csv(DATA / f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
        df1 = df1[df1.index < END]
        t = day_table(df1)
        t = t[(t.side != 0) & (t.index >= "2019-02-01")]
        t["rand_side"] = rng.choice([-1, 1], len(t))
        t["ret"] = [shares_trade(df1, d, s, a) for d, s, a in zip(t.index, t.side, t.datr)]
        t["ret_rand"] = [shares_trade(df1, d, s, a) for d, s, a in zip(t.index, t.rand_side, t.datr)]
        t["sym"] = sym
        rows.append(t)
        # option scalp version
        b5 = resample(df1, 5); a5 = atr(b5)
        iv = opt.realized_iv(df1["close"])
        etf = sym in ["SPY", "QQQ", "IWM"]
        rules = ScalpRules(tgt_atr=1.5, stop_atr=1.0, max_minutes=30, first_entry="09:35",
                           **({} if etf else dict(expiry="weekly", half_spread_pct=0.015, strike_step=None)))
        for bucket, sel in [("all days", t), ("RVOL >= 1.5", t[t.rvol >= 1.5]), ("RVOL >= 2", t[t.rvol >= 2]),
                            ("RVOL >= 3", t[t.rvol >= 3])]:
            for dir_name, col in [("first-candle direction", "side"), ("random direction", "rand_side")]:
                ev = pd.DataFrame({"time": sel.index + pd.Timedelta(hours=9, minutes=35), "side": sel[col].to_numpy(),
                                   "atr": a5.reindex(sel.index + pd.Timedelta(hours=9, minutes=30)).to_numpy()})
                tr = simulate(df1, ev.dropna(), sym, rules, iv)
                m = summary(tr)
                opt_rows.append(dict(sym=sym, bucket=bucket, direction=dir_name, trades=m.get("trades", 0),
                                     avg_ret_pct=m.get("avg_ret", np.nan), avg_pnl=m.get("avg_pnl", np.nan),
                                     pf=m.get("profit_factor", np.nan)))
        print(sym, "done", flush=True)

    t = pd.concat(rows)
    t.to_csv(ROOT / "research" / "rvol_orb_days_dev.csv")
    print("\n=== A) Shares, paper-style (enter 09:35, stop 10% daily ATR, hold to close), 2019-2023, after 6 bps ===")
    out = []
    for name, m in [("all days", t.rvol > 0), ("RVOL < 1", t.rvol < 1), ("RVOL 1-1.5", (t.rvol >= 1) & (t.rvol < 1.5)),
                    ("RVOL >= 1.5", t.rvol >= 1.5), ("RVOL >= 2", t.rvol >= 2), ("RVOL >= 3", t.rvol >= 3)]:
        g = t[m]
        yr = g.groupby(g.index.year)["ret"].mean()
        out.append(dict(bucket=name, days=len(g), avg_bps=1e4 * g.ret.mean(), win=100 * (g.ret > 0).mean(),
                        random_dir_bps=1e4 * g.ret_rand.mean(), years_pos=f"{(yr > 0).sum()}/{len(yr)}",
                        syms_pos=f"{(g.groupby('sym').ret.mean() > 0).sum()}/{g.sym.nunique()}"))
    print(pd.DataFrame(out).round(2).to_string(index=False))
    print("\nper symbol, RVOL >= 2 (avg bps):", (1e4 * t[t.rvol >= 2].groupby("sym").ret.mean()).round(1).to_dict())

    o = pd.DataFrame(opt_rows)
    o.to_csv(ROOT / "research" / "rvol_orb_options_dev.csv", index=False)
    print("\n=== B) Option scalp (30 min, 1.5/1 ATR), median across 6 symbols ===")
    print(o.groupby(["bucket", "direction"])[["trades", "avg_ret_pct", "avg_pnl", "pf"]].median().round(2).to_string())
