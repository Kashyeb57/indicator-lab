"""Why does SATS give signals that 'feel wrong'? Measure it across symbols.

For every counted signal: was it reversed within 3 bars (whipsaw)? What did price do
over the next 10 bars in the signal's direction (entry at next bar's open)?
Then compare the original script against variants, as a stop-and-reverse strategy.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import numpy as np
import pandas as pd
from live import feed
from lab import backtest, metrics
from lab.indicators import sats

SYMS = ["MU", "NVDA", "AMD", "TSLA", "AAPL", "META", "COIN", "SOXL", "SPY", "QQQ"]
TFS = {"5m": 252 * 78, "15m": 252 * 26, "1h": 252 * 6.5}
if len(sys.argv) > 1: TFS = {k: v for k, v in TFS.items() if k in sys.argv[1:]}
H = 10
BT = dict(fee_bps=1.0, slippage_bps=2.0)

VARIANTS = {
    "original":            {},
    "no_char_flip":        {"use_char_flip": False},
    "no_chop_shrink":      {"fix_no_chop_shrink": True},
    "confirm_2_bars":      {"confirm_bars": 2},
    "score_fixed>=40":     {"fix_score_direction": True, "min_score": 40},
    "combo":               {"use_char_flip": False, "fix_no_chop_shrink": True, "confirm_bars": 2},
}

rows, sig_rows, width_rows = [], [], []
for tf, ppy in TFS.items():
    for sym in SYMS:
        try:
            df = feed.bars(sym, tf)
        except Exception as e:
            print("skip", sym, tf, e); continue
        o = df["open"].to_numpy(); c = df["close"].to_numpy()
        # signal-level stats on the original
        for fixed in (False, True):
            r, ev = sats._signals(df, fix_score_direction=fixed)
            idx = [df.index.get_loc(t) for t in ev.index]
            for k, (t, e) in enumerate(ev.iterrows()):
                i = idx[k]
                if i + 1 + H >= len(df): continue
                fwd = (c[i + 1 + H] / o[i + 1] - 1) * e["trend"] * 1e4  # bps in signal direction
                nxt = idx[k + 1] if k + 1 < len(idx) else 10**9
                sig_rows.append(dict(tf=tf, sym=sym, fixed=fixed, score=e["score"], fwd_bps=fwd,
                                     whipsaw=(nxt - i) <= 3, char_flip=bool(r["char_flip"].iloc[i])))
        r = sats._run(df)
        er = r["er"]; w = r["band_atr"]
        width_rows.append(dict(tf=tf, sym=sym, width_chop=w[er < 0.25].median(), width_trend=w[er >= 0.5].median()))
        bh = metrics.scorecard(backtest.buy_and_hold(df, **BT), ppy)
        for name, prm in VARIANTS.items():
            res = backtest.run(df, sats.signal(df, **prm), **BT)
            s = metrics.scorecard(res, ppy)
            rows.append(dict(tf=tf, sym=sym, variant=name, ret=s["total_return_%"], sharpe=s["sharpe"],
                             trades=s["trades"], win=s["win_rate_%"], bh_ret=bh["total_return_%"]))

sig = pd.DataFrame(sig_rows); res = pd.DataFrame(rows); wd = pd.DataFrame(width_rows)
pd.set_option("display.width", 200)
orig = sig[~sig.fixed]
print("=== 1. SIGNAL QUALITY (original script) ===")
print(f"signals: {len(orig)}   reversed within 3 bars (whipsaw): {100*orig.whipsaw.mean():.0f}%   "
      f"avg next-{H}-bar move in signal direction: {orig.fwd_bps.mean():+.1f} bps   hit rate: {100*(orig.fwd_bps>0).mean():.0f}%")
cf = orig[orig.char_flip]
print(f"char-flip signals (fired without a price break): {len(cf)} ({100*len(cf)/len(orig):.0f}%), "
      f"avg move {cf.fwd_bps.mean():+.1f} bps, whipsaw {100*cf.whipsaw.mean():.0f}%")
print("\n=== 2. DOES THE SCORE PREDICT ANYTHING? (avg next-10-bar move, bps, by score bucket) ===")
for fixed, g in sig.groupby("fixed"):
    g = g.assign(bucket=pd.cut(g.score, [0, 20, 30, 40, 100]))
    t = g.groupby("bucket", observed=True).agg(n=("fwd_bps", "size"), avg_bps=("fwd_bps", "mean"),
                                              hit=("fwd_bps", lambda x: 100 * (x > 0).mean()),
                                              whipsaw=("whipsaw", lambda x: 100 * x.mean())).round(1)
    print(("FIXED score (momentum/break measured WITH the signal)" if fixed else "ORIGINAL score"))
    print(t.to_string()); print(f"  correlation(score, move): {g.score.corr(g.fwd_bps):+.3f}\n")
print("=== 3. BAND WIDTH (median, in raw ATRs): choppy (ER<0.25) vs trending (ER>=0.5) ===")
print(wd.groupby("tf")[["width_chop", "width_trend"]].median().round(2).to_string())
print("\n=== 4. STOP-AND-REVERSE BACKTEST, all symbols (fees+slippage 3bps/side) ===")
agg = res.groupby(["tf", "variant"]).agg(median_ret=("ret", "median"), median_sharpe=("sharpe", "median"),
                                         beats_original=("ret", "size"), trades=("trades", "sum"),
                                         win=("win", "median")).round(2)
base = res[res.variant == "original"].set_index(["tf", "sym"])["ret"]
better = res.set_index(["tf", "sym"]).assign(b=lambda x: x["ret"] > base.reindex(x.index).values)
agg["beats_original"] = better.groupby(["tf", "variant"])["b"].sum().astype(int).astype(str) + "/" + \
    better.groupby(["tf", "variant"])["b"].size().astype(str)
print(agg.to_string())
print("\nbuy&hold median return:", res.groupby("tf")["bh_ret"].median().round(2).to_dict())
span = {tf: f"{feed.bars('SPY', tf).index[0]:%Y-%m-%d} -> {feed.bars('SPY', tf).index[-1]:%Y-%m-%d}" for tf in TFS}
print("data spans:", span)
