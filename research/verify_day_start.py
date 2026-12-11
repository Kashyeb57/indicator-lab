"""Pine ss4 'fresh start each day' (bar-by-bar copy of the Pine block) vs local sats_ehlers._day_start_events."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd

from lab.indicators import sats, sats_ehlers
from lab.odte import resample
from research.verify_pine_parity import pine_ss

ok_all = True
for sym, lo, hi in [("MU", "2023-01-01", "2024-01-01"), ("SPY", "2021-01-01", "2022-01-01"), ("AMD", "2025-01-01", "2026-01-01")]:
    d = pd.read_csv(ROOT / "data" / "alpaca" / f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
    d = d[(d.index >= lo) & (d.index < hi)]
    t = d.index.hour * 60 + d.index.minute
    b = resample(d[(t >= 570) & (t < 960)], 3)
    r = sats._run(b)
    st = r["trend"].to_numpy(); warm = r["warm"].to_numpy()
    c, o = b["close"].to_numpy(), b["open"].to_numpy()
    osc = pine_ss(c, 12) - pine_ss(c, 26); slope = np.r_[np.nan, np.diff(osc)]
    first = np.r_[True, b.index.normalize()[1:] != b.index.normalize()[:-1]] & (b.index.hour * 60 + b.index.minute == 570)
    pine = []; idx_day = 0; carried = 0; done = True
    for i in range(len(b)):
        if first[i]:
            idx_day = 0; carried = int(st[i - 1]) if i >= 1 and warm[i - 1] else 0; done = False
        else:
            idx_day += 1
        body = (c[i] < o[i]) if carried == -1 else (c[i] > o[i])
        if (not done) and carried != 0 and idx_day < 2 and body and np.sign(slope[i]) == carried:
            done = True; pine.append((b.index[i], carried))
    local = sats_ehlers._day_start_events(b, day_start=1)
    same = set(pine) == set(local)
    ok_all &= same
    print(f"{sym} {lo[:4]}: Pine {len(pine)} day signals vs local {len(local)} -> identical {same}")
print("DAY-START PARITY PASSED" if ok_all else "PARITY PROBLEM")
