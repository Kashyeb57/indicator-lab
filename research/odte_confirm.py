"""Run the pre-registered finalists (PROGRESS.md) on given symbols and period, nothing else."""
import os, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "research"))
import pandas as pd
import odte_research as R
from lab import options as opt
from lab.odte import STRATEGIES
from lab.scalp import ScalpRules, simulate, summary

FINALISTS = {"A: momo_breakout_5m_z2 (ITM2, 30-min time exit)": ("momo_breakout_5m_z2", "hold_to_1555_ITM2"),
             "B: momo_breakout_15m (ATM, tgt1.5/stop1.0, 30 min)": ("momo_breakout_15m", "tgt1.5_stop1.0_30min"),
             "baseline: SATS original 3m (ATM, tgt1.5/stop1.0)": ("sats_orig_3m", "tgt1.5_stop1.0_30min")}
EX = {"hold_to_1555_ITM2": dict(tgt_atr=99, stop_atr=99, max_minutes=30, otm_strikes=-2),
      "tgt1.5_stop1.0_30min": dict(tgt_atr=1.5, stop_atr=1.0, max_minutes=30)}

part = sys.argv[1]; syms = sys.argv[2:]
rows, alltr = [], []
for sym in syms:
    df = R.load(sym, part); iv = opt.realized_iv(df["close"])
    for label, (strat, ex) in FINALISTS.items():
        ev = STRATEGIES[strat](df)
        if part == "holdout":
            ev = ev[ev.time >= R.SPLIT]
        t = simulate(df, ev, sym, ScalpRules(**EX[ex]), iv)
        t["sym"], t["finalist"] = sym, label
        alltr.append(t)
        m = summary(t)
        yr = t.groupby(t.entry_time.dt.year)["pnl_per_contract"].mean()
        rows.append(dict(finalist=label, sym=sym, trades=m["trades"], per_day=m["trades_per_day"],
                         win=m["win_rate"], avg_pnl=m["avg_pnl"], pf=m["profit_factor"],
                         total=m["total_pnl"], sharpe=m["daily_sharpe"], max_dd=m["max_dd"],
                         years_pos=f"{(yr > 0).sum()}/{len(yr)}"))
pd.set_option("display.width", 220); pd.set_option("display.max_colwidth", 60)
print(f"== {part} | {', '.join(syms)} ==")
print(pd.DataFrame(rows).round(2).to_string(index=False))
pd.concat(alltr).to_csv(ROOT / "research" / f"odte_confirm_{part}_{'_'.join(syms)}.csv.gz", index=False, compression="gzip")
