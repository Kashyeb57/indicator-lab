"""Breakdown of opening_continuation trades by symbol / year / side. Usage: python research/oc_breakdown.py dev|holdout"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
period = sys.argv[1] if len(sys.argv) > 1 else "dev"
T = pd.read_csv(ROOT / "research" / f"opening_continuation_{period}_trades.csv")
for rule, ex in [("CONT gap>=2%", "TD: stop 1st-candle extreme, hold to 15:55"), ("CONT gap>=2%", "C: 1 ATR stop, 30 min"),
                 ("CONT gap>=1%", "C: 1 ATR stop, 30 min")]:
    g = T[(T.rule == rule) & (T.exit == ex)]
    print(f"\n=== {rule} | {ex} | n={len(g)} exp R {g.R.mean():+.3f} opt {g.opt.mean():+.2f}")
    print(g.groupby("sym").agg(n=("R", "size"), win=("R", lambda x: (x > 0).mean()), expR=("R", "mean"),
                               opt=("opt", "mean")).round(3).to_string())
    print(g.groupby("year").agg(n=("R", "size"), expR=("R", "mean"), opt=("opt", "mean")).round(3).to_string())
    top = g.opt.sort_values(ascending=False)
    print(f"  top 3 trades = {top.head(3).sum():+.0f} USD of total {g.opt.sum():+.0f}; without top 3: {top.iloc[3:].mean():+.2f}/trade")
