"""ONE-TIME holdout run for the pre-registered noise-area test (research/noise_area_PREREG.md)."""
import os, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "research"))
import numpy as np, pandas as pd
import noise_area as N
from lab import options as opt

START, END = "2024-05-01", "2026-11-01"
rows, orows = [], []
for sym in ["SPY", "QQQ", "AMD"]:
    df1 = pd.read_csv(N.DATA / f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
    df1 = df1[(df1.index >= "2024-03-01") & (df1.index < END)]        # 2 months of warm-up history
    d = N.noise_frame(df1)
    d = d[d.index >= START]
    daily, ntr = N.strategy_returns(d)
    pieces = {"2024 May-Dec": daily[daily.index.year == 2024], "2025": daily[daily.index.year == 2025],
              "2026 Jan-Oct": daily[daily.index.year == 2026]}
    piece_ret = {k: 100 * v.sum() for k, v in pieces.items()}
    sharpe = daily.mean() / daily.std() * np.sqrt(252)
    bh = d.groupby(d.index.normalize())["close"].last().pct_change().dropna()
    passed = sharpe >= 0.5 and sum(v > 0 for v in piece_ret.values()) >= 2
    rows.append(dict(sym=sym, days=len(daily), ann_ret_pct=100 * daily.mean() * 252, sharpe=sharpe,
                     maxdd_pct=100 * ((1 + daily).cumprod() / (1 + daily).cumprod().cummax() - 1).min(),
                     **{k: round(v, 1) for k, v in piece_ret.items()}, bh_sharpe=bh.mean() / bh.std() * np.sqrt(252),
                     PASS=passed))
    o = N.option_pnl(d, N.segments(d), sym, opt.realized_iv(df1["close"]))
    orows.append(dict(sym=sym, trades=len(o), win=100 * (o.ret > 0).mean(), avg_ret_pct=100 * o.ret.mean(),
                      avg_pnl=o.pnl.mean(), pf=o.pnl[o.pnl > 0].sum() / -o.pnl[o.pnl < 0].sum()))
    daily.to_csv(ROOT / "research" / f"noise_area_holdout_daily_{sym}.csv")
pd.set_option("display.width", 220)
print(f"HOLDOUT {START} -> 2026-10-31, shares, after costs, 1x size")
print(pd.DataFrame(rows).round(2).to_string(index=False))
print("\nOption version (reported, not part of pass rule):")
print(pd.DataFrame(orows).round(2).to_string(index=False))
