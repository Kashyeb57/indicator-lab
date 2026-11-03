"""Stage 3: FINAL EXAM — run once. Finalists were fixed in PROGRESS.md before this ran.

A) 10 HOLDOUT symbols, full history (never used in development)
B) 10 DEV symbols, last 25% of history (time period never used in development)
"Edge ratio" = average return per bar while in a trade / average return per bar of buy & hold.
>1 means the strategy's time in the market is better than an average bar (real timing skill).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "research"))
import numpy as np
import pandas as pd

import sats_pro_research as R
from lab import backtest, metrics
from lab.exits import simulate
from lab.indicators import sats, sats_pro

ORIG_EXITS = dict(tp_r=(1.0, 2.0, 3.0), breakeven_after_tp1=False, timeout_bars=100)


def evaluate(df, tf):
    ppy = R.PPY[tf]
    out = {}
    bh = backtest.buy_and_hold(df, **R.COST)
    bar_mean = bh.returns.mean()
    out["Buy & hold"] = (bh, None)
    out["Original SATS (flip)"] = (backtest.run(df, sats.signal(df), **R.COST), None)
    r = sats._run(df)
    ev = R.events_from(df, r, "none", 0.0)
    out["Original SATS (own exits)"] = (simulate(df, ev, R.ExitRules(**ORIG_EXITS, **R.COST)), None)
    out["SATS Pro (primary)"] = (simulate(df, sats_pro.events(df), sats_pro.exit_rules(**R.COST)), None)
    out["SATS Pro Core"] = (simulate(df, sats_pro.events(df, mode="core"), sats_pro.exit_rules(**R.COST)), None)
    rows = []
    for name, (res, _) in out.items():
        s = metrics.scorecard(res, ppy)
        inmkt = res.returns[res.position != 0] if name != "Buy & hold" else res.returns
        edge = inmkt.mean() / bar_mean if bar_mean > 0 and len(inmkt) else np.nan
        rows.append(dict(strategy=name, sharpe=s["sharpe"], ret=s["total_return_%"], maxdd=s["max_drawdown_%"],
                         trades=s["trades"], exposure=s["exposure_%"], edge=edge,
                         avgR=res.trades["R"].mean() if "R" in res.trades and len(res.trades) else np.nan))
    return rows


def run(label, syms, part):
    rows = []
    for tf in ["1d", "1h", "15m", "5m"]:
        for s in syms:
            df = R.load(tf, s, part)
            for row in evaluate(df, tf):
                rows.append(dict(set=label, tf=tf, sym=s, **row))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    pd.set_option("display.width", 220)
    res = pd.concat([run("A: holdout symbols", R.HOLDOUT, "all"), run("B: dev symbols, unseen last 25%", R.DEV, "test")])
    res.to_csv(ROOT / "research" / "stage3_holdout.csv", index=False)
    order = ["Buy & hold", "Original SATS (flip)", "Original SATS (own exits)", "SATS Pro (primary)", "SATS Pro Core"]
    for (st, tf), g in res.groupby(["set", "tf"], sort=False):
        t = g.groupby("strategy").agg(med_sharpe=("sharpe", "median"), sharpe_pos=("sharpe", lambda x: f"{(x>0).sum()}/{len(x)}"),
                                      med_ret=("ret", "median"), med_maxdd=("maxdd", "median"), trades=("trades", "sum"),
                                      exposure=("exposure", "median"), avgR=("avgR", "median"),
                                      edge=("edge", "median")).reindex(order)
        print(f"\n===== {st} | {tf} =====")
        print(t.round(2).to_string())
