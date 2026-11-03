"""Stage 1: rule-based improvements to SATS, evaluated on the DEV split only.

DEV  = 10 dev symbols x first 75% of each history. Holdout symbols / last 25% are NOT touched here.
Each config = signal filters + band settings + exit style. Ranked by median Sharpe across symbols.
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

from lab import backtest, metrics
from lab.exits import ExitRules, simulate
from lab.indicators import sats

DATA = Path(os.environ.get("RDATA", ROOT / "data" / "research"))
DEV = ["MU", "NVDA", "AMD", "TSLA", "AAPL", "META", "COIN", "SPY", "QQQ", "XOM"]
HOLDOUT = ["MSFT", "AMZN", "GOOGL", "AVGO", "JPM", "NFLX", "IWM", "SMH", "CAT", "UNH"]
PPY = {"5m": 252 * 78, "15m": 252 * 26, "1h": 252 * 7, "1d": 252}
TF_WEIGHT = {"5m": 0.5, "15m": 0.5, "1h": 1.0, "1d": 1.0}
DEV_FRAC = 0.75
COST = dict(fee_bps=1.0, slippage_bps=2.0)

EXITS = {
    "tp123":    dict(tp_r=(1.0, 2.0, 3.0), breakeven_after_tp1=False, timeout_bars=100),
    "tp123_be": dict(tp_r=(1.0, 2.0, 3.0), breakeven_after_tp1=True, timeout_bars=100),
    "trail":    dict(tp_r=(), breakeven_after_tp1=False, timeout_bars=10**9),
}
GRID = dict(trend=["none", "ema100", "ema200"], er_min=[0.0, 0.2, 0.3], band=[1.0, 1.5],
            chop_fix=[False, True], long_only=[False, True], exit=list(EXITS))


def load(tf, sym, part="dev"):
    df = pd.read_csv(DATA / tf / f"{sym}.csv", index_col=0, parse_dates=True)
    cut = int(len(df) * DEV_FRAC)
    return {"dev": df.iloc[:cut], "test": df.iloc[cut:], "all": df}[part]


def events_from(df, r, trend, er_min):
    flip = (r["trend"] != r["trend"].shift(1)) & r["warm"]
    flip.iloc[0] = False
    ev = pd.DataFrame({"side": r["trend"][flip], "sl": r["sl"][flip]})
    enter = pd.Series(True, index=ev.index)
    if trend != "none":
        ema = df["close"].ewm(span=int(trend[3:]), adjust=False).mean()
        up = (df["close"] > ema)[ev.index]
        enter &= np.where(ev["side"] > 0, up, ~up)
    if er_min > 0:
        enter &= (r["er"][ev.index] >= er_min)
    ev["enter"] = enter.astype(bool)
    return ev


def run_one(args):
    tf, sym, part, configs = args
    df = load(tf, sym, part)
    rows = []
    base = {}
    for band, chop in {(c["band"], c["chop_fix"]) for c in configs}:
        base[(band, chop)] = sats._run(df, band_scale=band, fix_no_chop_shrink=chop)
    ppy = PPY[tf]
    bh = metrics.scorecard(backtest.buy_and_hold(df, **COST), ppy)
    flip = metrics.scorecard(backtest.run(df, sats.signal(df), **COST), ppy)
    rows.append(dict(tf=tf, sym=sym, config="BUY&HOLD", **_m(bh)))
    rows.append(dict(tf=tf, sym=sym, config="ORIGINAL flip (stop&reverse)", **_m(flip)))
    for c in configs:
        r = base[(c["band"], c["chop_fix"])]
        ev = events_from(df, r, c["trend"], c["er_min"])
        res = simulate(df, ev, ExitRules(long_only=c["long_only"], **EXITS[c["exit"]], **COST))
        s = metrics.scorecard(res, ppy)
        rows.append(dict(tf=tf, sym=sym, config=key(c), avg_R=res.trades["R"].mean() if len(res.trades) else 0, **_m(s)))
    return rows


def _m(s):
    return dict(sharpe=s["sharpe"], ret=s["total_return_%"], maxdd=s["max_drawdown_%"], trades=s["trades"],
                win=s["win_rate_%"], exposure=s["exposure_%"])


def key(c):
    return f"trend={c['trend']} er>={c['er_min']} band={c['band']} chopfix={int(c['chop_fix'])} " \
           f"long_only={int(c['long_only'])} exit={c['exit']}"


def all_configs():
    keys = list(GRID)
    return [dict(zip(keys, v)) for v in itertools.product(*GRID.values())]


def summarize(df):
    g = df.groupby(["config", "tf"]).agg(med_sharpe=("sharpe", "median"), pos=("sharpe", lambda x: (x > 0).mean()),
                                        med_ret=("ret", "median"), med_dd=("maxdd", "median"),
                                        trades=("trades", "sum"), avg_R=("avg_R", "median"),
                                        exposure=("exposure", "median")).reset_index()
    w = g["tf"].map(TF_WEIGHT)
    score = (g.assign(ws=g["med_sharpe"] * w, w=w).groupby("config")[["ws", "w"]].sum())
    score = (score["ws"] / score["w"]).rename("score")
    return g, score.sort_values(ascending=False)


if __name__ == "__main__":
    part = sys.argv[1] if len(sys.argv) > 1 else "dev"
    syms = DEV if part != "holdout" else HOLDOUT
    configs = all_configs()
    jobs = [(tf, s, part if part != "holdout" else "all", configs) for tf in PPY for s in syms]
    with Pool(os.cpu_count()) as pool:
        out = [r for rows in pool.map(run_one, jobs) for r in rows]
    res = pd.DataFrame(out)
    res.to_csv(ROOT / "research" / f"stage1_{part}.csv", index=False)
    g, score = summarize(res)
    pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 90)
    print(f"{len(configs)} configs x {len(jobs)} symbol-timeframes ({part})\n")
    print("TOP 15 by weighted median Sharpe:")
    print(score.head(15).round(3).to_string())
    for ref in ["BUY&HOLD", "ORIGINAL flip (stop&reverse)",
                "trend=none er>=0.0 band=1.0 chopfix=0 long_only=0 exit=tp123"]:
        print(f"  {ref:70s} {score.get(ref, float('nan')):.3f}")
    best = score.index[0]
    print("\nPer-timeframe detail (best vs references):")
    sel = g[g.config.isin([best, "BUY&HOLD", "ORIGINAL flip (stop&reverse)",
                           "trend=none er>=0.0 band=1.0 chopfix=0 long_only=0 exit=tp123"])]
    print(sel.round(2).to_string(index=False))
