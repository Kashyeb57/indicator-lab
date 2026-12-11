"""Does lab/forward.py reproduce the research scripts trade for trade?

Compares its three arms with the trades those scripts saved for the 2024+ period
(ss_window_holdout_trades.csv.gz, open_color_holdout_trades.csv, opening_continuation_holdout_trades.csv).
This looks at no new data: the same local bars, the same already-reported results.
Usage: python research/forward_parity.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd

from lab import forward

LO, WARM = "2024-01-01", "2023-11-01"
R = ROOT / "research"
ssw = pd.read_csv(R / "ss_window_holdout_trades.csv.gz")
ssw = ssw[ssw.rule == "1 bar before or same"]
oc = pd.read_csv(R / "open_color_holdout_trades.csv", parse_dates=["day"])
oc = oc[(oc.wait == "up to 2 candles") & (oc.ss == "SS slope agrees") & (oc.exit == "SATS")]
cont = pd.read_csv(R / "opening_continuation_holdout_trades.csv", parse_dates=["day"])
cont = cont[(cont.rule == "CONT gap>=2%") & cont.exit.str.startswith("TD")]

ok = True
tot = {a: [] for a in forward.ARMS}
for sym in ["SPY", "QQQ", "IWM", "MU", "AMD"]:
    d = pd.read_csv(ROOT / "data" / "alpaca" / f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
    a = forward.run_symbol(sym, d[d.index >= LO], LO, arms=("scalp",), iv_from_lo=True)
    b = forward.run_symbol(sym, d[d.index >= WARM], LO, arms=("day_start", "open_cont"), iv_from_lo=True)
    ref = ssw[ssw.sym == sym]
    same = len(a) == len(ref) and np.allclose(a.R, ref.RC) and np.allclose(a.opt_model, ref.opt) \
        and np.allclose(a.hit15, ref.hit)
    print(f"{sym} scalp      {len(a):6d} vs {len(ref):6d} trades  {'MATCH' if same else 'DIFFERENT'}", flush=True)
    ok &= same
    tot["scalp"].append(a)
    for arm, ref_all in (("day_start", oc), ("open_cont", cont)):
        mine = b[b.arm == arm].set_index("day")
        ref = ref_all[ref_all.sym == sym].set_index("day")
        same = len(mine) == len(ref) and mine.index.equals(ref.index) \
            and np.allclose(mine.R, ref.R) and np.allclose(mine.opt_model, ref.opt)
        print(f"{sym} {arm:10s} {len(mine):6d} vs {len(ref):6d} trades  {'MATCH' if same else 'DIFFERENT'}", flush=True)
        ok &= same
        tot[arm].append(b[b.arm == arm])

print()
for arm, parts in tot.items():
    t = pd.concat(parts)
    extra = f"  hit {t.hit15.mean():.1%}" if arm == "scalp" else ""
    print(f"{arm:10s} n={len(t):6d}  win {(t.R > 0).mean():.1%}  exp R {t.R.mean():+.3f}  "
          f"model option {t.opt_model.mean():+.2f} USD/trade{extra}")
print("\nALL MATCH" if ok else "\nNOT IDENTICAL - do not use lab/forward.py until this is fixed")
sys.exit(0 if ok else 1)
