"""Ehlers lower-lag tools as the SATS slope filter (vs SuperSmoother 12/26). DEV 2019-2023, 3m, 5 symbols.
Each variant gives a direction series d_t (+1/-1). A 'turn' = d changes. Rule: keep a SATS flip if a turn the same
way happened on that bar (same) or on that bar or 1 before (b1, current). Exit 1.5 ATR target / 1 ATR stop / 10 bars.
Also 'MU-type rescue': share of SATS flips where SuperSmoother turned 1 bar AFTER that this variant keeps.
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
def sgn(z): z = np.sign(np.nan_to_num(z)); z[z == 0] = 1; return z
def slope_dir(o): o = np.asarray(o, float); return sgn(np.diff(o, prepend=o[0]))
def osc_us(c, f, s): return np.asarray(F.ultimate_smoother(c, f), float) - np.asarray(F.ultimate_smoother(c, s), float)
VAR = {
 "SuperSmoother 12/26 (current)": lambda c: slope_dir(F.osc(c, "ss", 12, 26)),
 "Ultimate Smoother 12/26":       lambda c: slope_dir(osc_us(c, 12, 26)),
 "Ultimate Smoother 20/40":       lambda c: slope_dir(osc_us(c, 20, 40)),
 "Ultimate Smoother(20) price":   lambda c: slope_dir(F.ultimate_smoother(c, 20)),
 "Voss 20/3 (voss vs filt)":      lambda c: (lambda fv: sgn(np.asarray(fv[1]) - np.asarray(fv[0])))(F.voss(c, 20, 3)),
 "Voss 20/3 slope":               lambda c: slope_dir(F.voss(c, 20, 3)[1]),
 "Voss 10/2 (voss vs filt)":      lambda c: (lambda fv: sgn(np.asarray(fv[1]) - np.asarray(fv[0])))(F.voss(c, 10, 2)),
 "Reflex 20 slope":               lambda c: slope_dir(F.reflex(c, 20)),
 "Reflex 10 slope":               lambda c: slope_dir(F.reflex(c, 10)),
}
def trade(O, H, L, C, day, i, s, a):
    e = i + 1
    if e >= len(O) or day[e] != day[i] or not np.isfinite(a) or a <= 0: return (np.nan, np.nan)
    px = O[e]; tg = px + s*TGT*a; st = px - s*STOP*a; last = e
    for j in range(e, min(e+HOR, len(O))):
        if day[j] != day[i]: break
        last = j
        if (s > 0 and L[j] <= st) or (s < 0 and H[j] >= st): return (0, -1.0)
        if (s > 0 and H[j] >= tg) or (s < 0 and L[j] <= tg): return (1, TGT)
    return (0, s*(C[last]-px)/a)
rows = []
for sym in ["SPY", "QQQ", "IWM", "MU", "AMD"]:
    d = pd.read_csv(ROOT/"data"/"alpaca"/f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
    b = resample(d[(d.index >= "2019-01-01") & (d.index < "2024-01-01")], 3)
    r = sats._run(b, tf_minutes=3)
    A = atr(b).to_numpy(); n = np.arange(len(b)); day = b.index.normalize()
    O, H, L, C = (b[k].to_numpy() for k in ("open", "high", "low", "close"))
    mins = b.index.hour*60 + b.index.minute
    inwin = (mins >= 9*60+42) & (mins <= 15*60+22)
    tr = r["trend"].to_numpy()
    flip = ((r["trend"] != r["trend"].shift(1)) & r["warm"]).to_numpy().copy(); flip[:300] = False
    si = n[flip & inwin]; si = si[si + 2 < len(b)]
    res = np.array([trade(O, H, L, C, day, i, int(tr[i]), A[i]) for i in si])
    D = {k: f(b["close"]) for k, f in VAR.items()}
    for k, dd in D.items():
        t = dd != np.roll(dd, 1); t[:300] = False
        for j, i in enumerate(si):
            s = int(tr[i])
            same = t[i] and dd[i] == s
            b1 = same or (t[i-1] and dd[i-1] == s and dd[i] == s)
            rows.append((sym, k, j, same, b1, res[j, 0], res[j, 1]))
    print(sym, "done", flush=True)
df = pd.DataFrame(rows, columns=["sym", "var", "j", "same", "b1", "hit", "R"]).dropna()
# MU-type: SuperSmoother turn 1 bar after (b1 False for SS but kept next bar) approximated as SS b1 False
base = df[df["var"] == "SuperSmoother 12/26 (current)"].set_index(["sym", "j"])
out = ["break-even ~40%% hit; all SATS flips: hit %.1f%% R %+.3f" % (100*base.hit.mean(), base.R.mean())]
for k in VAR:
    x = df[df["var"] == k].set_index(["sym", "j"])
    sm, bm = x[x.same], x[x.b1]
    resc = x[x.b1 & ~base.b1.reindex(x.index).fillna(False)]
    out.append(f"{k:31s} same: n={len(sm):6d} hit={100*sm.hit.mean():5.1f}% R={sm.R.mean():+.3f} | b1: n={len(bm):6d} hit={100*bm.hit.mean():5.1f}% R={bm.R.mean():+.3f} | new vs SS-b1: n={len(resc):6d} R={resc.R.mean():+.3f}")
txt = "\n".join(out); print(txt); open(ROOT/"research"/"ehlers_lowlag.txt", "w").write(txt)

