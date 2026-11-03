"""0DTE scalp research: every strategy x exit rule, scored in modeled option P&L.

Data: data/alpaca/<SYM>_1m.csv.gz (research/alpaca_download.py).
DEV = before 2024-01-01 (used to choose).  HOLDOUT = 2024-01-01 onward (final exam only).
Usage: python research/odte_research.py dev|holdout [STRATEGY ...]
"""
import itertools
import os
import sys
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd

from lab import options as opt
from lab.odte import STRATEGIES
from lab.scalp import ScalpRules, simulate, summary

DATA = Path(os.environ.get("ODATA", ROOT / "data" / "alpaca"))
SYMS = os.environ.get("SYMS", "SPY,QQQ,IWM").split(",")
SPLIT = pd.Timestamp("2024-01-01")
EXITS = {f"tgt{t}_stop{s}_{m}min": dict(tgt_atr=t, stop_atr=s, max_minutes=m)
         for (t, s), m in itertools.product([(1.0, 1.0), (1.5, 1.0), (2.0, 1.0), (1.0, 0.5)], [15, 30])}
EXITS["hold_to_1555"] = dict(tgt_atr=99, stop_atr=99, max_minutes=30)            # pure time exit
EXITS["hold_to_1555_ITM2"] = dict(tgt_atr=99, stop_atr=99, max_minutes=30, otm_strikes=-2)
EXITS["tgt1.5_stop1.0_30min_ITM2"] = dict(tgt_atr=1.5, stop_atr=1.0, max_minutes=30, otm_strikes=-2)
if os.environ.get("EXPIRY") == "weekly":   # single-stock weeklies: Friday expiry, % spreads, auto strikes
    _hs = float(os.environ.get("HS_PCT", "0.015"))
    EXITS = {k: {**v, "expiry": "weekly", "half_spread_pct": _hs, "strike_step": None} for k, v in EXITS.items()}
if os.environ.get("EXIT_SET") == "small":
    EXITS = {k: EXITS[k] for k in ["tgt1.5_stop1.0_30min", "tgt2.0_stop1.0_30min", "hold_to_1555",
                                    "hold_to_1555_ITM2", "tgt1.5_stop1.0_30min_ITM2"]}


def load(sym, part):
    df = pd.read_csv(DATA / f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
    # warm-up: dev starts after the first 20 days; holdout keeps 20 days of history before SPLIT for indicators
    if part == "dev":
        return df[df.index < SPLIT]
    return df[df.index >= SPLIT - pd.Timedelta(days=30)]


def job(args):
    sym, part, names = args
    df = load(sym, part)
    iv = opt.realized_iv(df["close"])
    out = []
    for name in names:
        ev = STRATEGIES[name](df)
        if part == "holdout":
            ev = ev[ev.time >= SPLIT]
        for ename, er in EXITS.items():
            t = simulate(df, ev, sym, ScalpRules(**er), iv)
            if len(t):
                t["sym"], t["strategy"], t["exit"] = sym, name, ename
                out.append(t)
    return pd.concat(out) if out else pd.DataFrame()


def report(trades, top=20):
    rows = []
    for (s, e), t in trades.groupby(["strategy", "exit"]):
        m = summary(t)
        per_sym = t.groupby("sym")["pnl_per_contract"].mean()
        m["syms_positive"] = f"{(per_sym > 0).sum()}/{len(per_sym)}"
        yr = t.groupby(t.entry_time.dt.year)["pnl_per_contract"].mean()
        m["years_positive"] = f"{(yr > 0).sum()}/{len(yr)}"
        rows.append(dict(strategy=s, exit=e, **m))
    r = pd.DataFrame(rows).sort_values("daily_sharpe", ascending=False)
    cols = ["strategy", "exit", "trades", "trades_per_day", "win_rate", "avg_ret", "avg_pnl", "profit_factor",
            "daily_sharpe", "max_dd", "syms_positive", "years_positive"]
    return r[cols]


if __name__ == "__main__":
    part = sys.argv[1] if len(sys.argv) > 1 else "dev"
    names = sys.argv[2:] or list(STRATEGIES)
    with Pool(min(len(SYMS), os.cpu_count())) as p:
        trades = pd.concat(p.map(job, [(s, part, names) for s in SYMS]))
    trades.to_csv(ROOT / "research" / f"odte_trades_{part}.csv.gz", index=False, compression="gzip")
    pd.set_option("display.width", 250)
    r = report(trades)
    r.to_csv(ROOT / "research" / f"odte_summary_{part}.csv", index=False)
    print(f"{part}: {trades.entry_time.min():%Y-%m-%d} -> {trades.entry_time.max():%Y-%m-%d}, "
          f"{len(trades):,} simulated option trades\n")
    print("TOP 20 (pnl in $ per 1 contract, after spread + commission):")
    print(r.head(20).round(2).to_string(index=False))
    print("\nBest exit per strategy:")
    print(r.groupby("strategy").head(1).round(2).to_string(index=False))
