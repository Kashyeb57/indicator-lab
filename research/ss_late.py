"""Fair test of 'turn came 1 bar AFTER SATS' (no look-ahead). DEV 2019-2023.
For a SATS flip at t (side d) that b1 drops (no turn on t or t-1):
  if SS slope turns to d on bar t+1 AND SATS trend is still d at t+1 -> enter at bar t+2 open (late entry).
Compare with b1 kept flips (entry t+1 open). Same exit: 1.5 ATR target / 1 ATR stop / 10 bars.
Also: late entry for ALL dropped flips with a turn at t+1 or t+2 (wait up to 2 bars).
"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np, pandas as pd
from lab import filters as F
from lab.indicators import sats
from lab.odte import atr, resample
TGT, STOP, HOR = 1.5, 1.0, 10
def one(o, h, l, c, day, i, e, s, a):
    if e >= len(o) or day[e] != day[i] or not np.isfinite(a) or a <= 0: return (np.nan, np.nan)
    px = o[e]; tg = px + s*TGT*a; st = px - s*STOP*a; last = e
    for j in range(e, min(e+HOR, len(o))):
        if day[j] != day[i]: break
        last = j
        if (s > 0 and l[j] <= st) or (s < 0 and h[j] >= st): return (0, -1.0)
        if (s > 0 and h[j] >= tg) or (s < 0 and l[j] <= tg): return (1, TGT)
    return (0, s*(c[last]-px)/a)
rows = []
for sym in ["SPY", "QQQ", "IWM", "MU", "AMD"]:
    d = pd.read_csv(ROOT/"data"/"alpaca"/f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
    b = resample(d[(d.index >= "2019-01-01") & (d.index < "2024-01-01")], 3)
    r = sats._run(b, tf_minutes=3)
    A = atr(b).to_numpy(); n = np.arange(len(b))
    O, H, L, C = (b[k].to_numpy() for k in ("open", "high", "low", "close")); day = b.index.normalize()
    mins = b.index.hour*60 + b.index.minute
    inwin = (mins >= 9*60+42) & (mins <= 15*60+22)
    tr = r["trend"].to_numpy()
    flip = ((r["trend"] != r["trend"].shift(1)) & r["warm"]).to_numpy().copy(); flip[:300] = False
    osc = np.asarray(F.osc(b["close"], "ss", 12, 26), float); s = np.diff(osc, prepend=osc[0])
    for i in n[flip & inwin]:
        dd = int(tr[i])
        if i + 3 >= len(b): continue
        turn = lambda k: dd*s[k] > 0 and dd*s[k-1] <= 0
        b1 = turn(i) or turn(i-1)
        kind = None; e = None
        if b1: kind, e = "b1 kept (entry t+1)", i+1
        elif turn(i+1) and tr[i+1] == dd: kind, e = "late: turn t+1 (entry t+2)", i+2
        elif turn(i+2) and tr[i+1] == dd and tr[i+2] == dd: kind, e = "late: turn t+2 (entry t+3)", i+3
        else: kind, e = "dropped, no turn by t+2", i+1
        h_, R = one(O, H, L, C, day, i, e, dd, A[i])
        rows.append(dict(sym=sym, kind=kind, hit=h_, R=R, year=b.index[i].year))
    print(sym, "done", flush=True)
df = pd.DataFrame(rows).dropna()
g = df.groupby("kind").agg(n=("hit", "size"), hit=("hit", "mean"), R=("R", "mean"))
out = [g.to_string()]
late1 = df.kind.str.startswith("late: turn t+1")
for lab, m in [("b1 only", df.kind.str.startswith("b1")), ("b1 + late t+1", df.kind.str.startswith("b1") | late1),
               ("b1 + late t+1/t+2", df.kind.str.startswith(("b1", "late")))]:
    x = df[m]; out.append(f"{lab:20s} n={len(x)} hit={100*x.hit.mean():.1f}% R={x.R.mean():+.3f}")
out.append("late t+1 by year: " + df[late1].groupby("year").R.mean().round(3).to_dict().__str__())
out.append("late t+1 by sym : " + df[late1].groupby("sym").R.mean().round(3).to_dict().__str__())
txt = "\n".join(out); print(txt); open(ROOT/"research"/"ss_late.txt", "w").write(txt)
