"""SS slope acceleration as the SATS filter (Joyeb, 2026-11-10: MU 9:39 BUY dropped because the SS turn came 1 bar later).
DEV 2019-2023 only, 3m, SPY QQQ IWM MU AMD. o = SS(12)-SS(26); slope s = o[t]-o[t-1]; accel a = s[t]-s[t-1].
Rules for keeping a SATS flip of side d (+1 buy / -1 sell) at bar t:
  R0 current b1  : slope turned to d on bar t or t-1
  R1 slowing     : d*a[t] > 0 (line bending toward d: a fall slowing for a buy)
  R2 slowing x2  : d*a[t] > 0 and d*a[t-1] > 0
  R3 b1 OR slowing    : R0 or R1
  R4 b1 OR slowing x2 : R0 or R2
  R5 b1 OR slowing hard: R0 or (d*a[t]>0 and |s[t]| <= 0.5*|s[t-1]|)
  ALL            : every SATS flip (no filter)
Exit: 1.5 ATR target / 1 ATR stop / 30 min (10 bars) time exit, entry next bar open. R in ATR units.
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

def trade(b, idx, side, A):
    o, h, l, c = (b[k].to_numpy() for k in ("open", "high", "low", "close"))
    day = b.index.normalize(); hit, R = [], []
    for i, s, a in zip(idx, side, A):
        e = i + 1
        if e >= len(b) or day[e] != day[i] or not np.isfinite(a) or a <= 0:
            hit.append(np.nan); R.append(np.nan); continue
        px = o[e]; tg = px + s*TGT*a; st = px - s*STOP*a; res = None; last = e
        for j in range(e, min(e+HOR, len(b))):
            if day[j] != day[i]: break
            last = j
            if (s > 0 and l[j] <= st) or (s < 0 and h[j] >= st): res = (0, -1.0); break
            if (s > 0 and h[j] >= tg) or (s < 0 and l[j] <= tg): res = (1, TGT); break
        if res is None: res = (0, s*(c[last]-px)/a)
        hit.append(res[0]); R.append(res[1])
    return np.array(hit, float), np.array(R, float)

rows = []
for sym in ["SPY", "QQQ", "IWM", "MU", "AMD"]:
    d = pd.read_csv(ROOT/"data"/"alpaca"/f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
    b = resample(d[(d.index >= "2019-01-01") & (d.index < "2024-01-01")], 3)
    r = sats._run(b, tf_minutes=3)
    A = atr(b).to_numpy(); n = np.arange(len(b))
    mins = b.index.hour*60 + b.index.minute
    inwin = (mins >= 9*60+42) & (mins <= 15*60+22)
    tr = r["trend"].to_numpy()
    flip = ((r["trend"] != r["trend"].shift(1)) & r["warm"]).to_numpy().copy(); flip[:300] = False
    si = n[flip & inwin]; sd = tr[si].astype(int)
    o = np.asarray(F.osc(b["close"], "ss", 12, 26), float)
    s = np.diff(o, prepend=o[0]); a = np.diff(s, prepend=s[0])
    hit, R = trade(b, si, sd, A[si])
    for i, dd, h_, r_ in zip(si, sd, hit, R):
        turn = lambda k: dd*s[k] > 0 and dd*s[k-1] <= 0
        r0 = turn(i) or turn(i-1)
        r1 = dd*a[i] > 0
        r2 = r1 and dd*a[i-1] > 0
        r5 = r1 and abs(s[i]) <= 0.5*abs(s[i-1])
        nxt = i+1 < len(s) and turn(i+1)
        rows.append(dict(sym=sym, hit=h_, R=r_, R0=r0, R1=r1, R2=r2, R3=r0 or r1, R4=r0 or r2, R5=r0 or r5,
                         drop_turn_next=(not r0) and nxt))
    print(sym, "done", flush=True)

df = pd.DataFrame(rows).dropna(subset=["hit"])
df.to_csv(ROOT/"research"/"ss_accel.csv.gz", index=False)
def line(name, m):
    x = df[m]
    return f"{name:34s} n={len(x):6d}  hit={100*x.hit.mean():5.1f}%  avgR={x.R.mean():+.3f}"
out = [line("ALL SATS flips", df.index == df.index)]
for k, lab in [("R0", "R0 current b1 (turn t or t-1)"), ("R1", "R1 slowing"), ("R2", "R2 slowing 2 bars"),
               ("R3", "R3 b1 OR slowing"), ("R4", "R4 b1 OR slowing 2 bars"), ("R5", "R5 b1 OR slowing hard")]:
    out.append(line(lab, df[k]))
out.append(line("added by R3 (slowing, not b1)", df.R3 & ~df.R0))
out.append(line("added by R4", df.R4 & ~df.R0))
out.append(line("added by R5", df.R5 & ~df.R0))
out.append(line("dropped by b1, turn came next bar", df.drop_turn_next))
out.append(line("dropped by R3", ~df.R3))
for sym in df.sym.unique():
    x = df[df.sym == sym]
    out.append(f"  {sym}: b1 hit {100*x[x.R0].hit.mean():.1f}% R {x[x.R0].R.mean():+.3f} | R3 hit {100*x[x.R3].hit.mean():.1f}% R {x[x.R3].R.mean():+.3f} | R4 hit {100*x[x.R4].hit.mean():.1f}% R {x[x.R4].R.mean():+.3f}")
txt = "\n".join(out); print(txt)
open(ROOT/"research"/"ss_accel.txt", "w").write(txt)
