"""Can we tell a GOOD MACD slope turn from a BAD/WEAK one? (Joyeb, 2026-11-04)
Population: SATS signals kept by the same-bar rule (sats_macd), 3m, DEV 2019-2023 only.
Label: 1.5 ATR target before 1 ATR stop within 30 min (entry next bar open, stop wins ties).
Strength measures at the signal bar, all signed so + = in favour of the trade, scaled by ATR(14):
  curve   : sharpness of the turn (MACD curve)            -- Joyeb's 'inflection' idea
  depth   : how far MACD was on the wrong side of zero    -- turn from deep = exhaustion bounce?
  prior   : how fast MACD was moving the other way (avg slope of the 3 bars before)
  hist    : MACD - signal (has MACD already crossed its signal line?)
  rsi_div : Joyeb's RSI false-signal filter (|RSI - RSI MA| > 6.5)
Each measure split into 5 equal groups (Q1 weakest .. Q5 strongest). A useful filter needs a group
near/above 40% that holds in most symbols and years. Exploratory, in-sample: anything promising must be
pre-registered and checked on the 2024+ holdout before we believe it.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd

from lab.indicators import adaptive_macd, sats
from lab.odte import atr, resample

TGT, STOP, HOR = 1.5, 1.0, 10


def hits(b, idx, side, A):
    o, h, l = b["open"].to_numpy(), b["high"].to_numpy(), b["low"].to_numpy()
    day = b.index.normalize(); out = []
    for i, s, a in zip(idx, side, A):
        e = i + 1
        if e >= len(b) or day[e] != day[i] or not np.isfinite(a) or a <= 0:
            out.append(np.nan); continue
        px = o[e]; tg = px + s * TGT * a; st = px - s * STOP * a; res = 0
        for j in range(e, min(e + HOR, len(b))):
            if day[j] != day[i]: break
            if (s > 0 and l[j] <= st) or (s < 0 and h[j] >= st): res = 0; break
            if (s > 0 and h[j] >= tg) or (s < 0 and l[j] <= tg): res = 1; break
        out.append(res)
    return np.array(out, float)


rows = []
for sym in ["SPY", "QQQ", "IWM", "MU", "AMD"]:
    d = pd.read_csv(ROOT / "data" / "alpaca" / f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
    b = resample(d[(d.index >= "2019-01-01") & (d.index < "2024-01-01")], 3)
    r = sats._run(b, tf_minutes=3)
    m = adaptive_macd.compute_all(b, inflection_mult=0.065)
    sl = m["slope"].to_numpy(); A = atr(b).to_numpy(); ma = m["atr"].to_numpy(); n = np.arange(len(b))
    mins = b.index.hour * 60 + b.index.minute
    inwin = (mins >= 9 * 60 + 42) & (mins <= 15 * 60 + 22)
    flip = ((r["trend"] != r["trend"].shift(1)) & r["warm"]).to_numpy().copy(); flip[0] = False
    si = n[flip & inwin]; s = r["trend"].to_numpy()[si].astype(float)
    prev = np.roll(sl, 1)
    same = np.where(s > 0, (sl[si] > 0) & (prev[si] <= 0), (sl[si] < 0) & (prev[si] >= 0))
    si, s = si[same], s[same]
    prior3 = pd.Series(sl).shift(1).rolling(3).mean().to_numpy()
    f = pd.DataFrame({
        "sym": sym, "year": b.index[si].year, "side": s,
        "curve": s * m["curve"].to_numpy()[si] / ma[si],
        "depth": -s * m["macd"].to_numpy()[si] / ma[si],
        "prior": -s * prior3[si] / ma[si],
        "hist": s * m["hist"].to_numpy()[si] / ma[si],
        "rsi_div": m["rsi_diverging"].to_numpy()[si].astype(int),
        "hit": hits(b, si, s.astype(int), A[si]),
    }).dropna()
    rows.append(f)
    print(sym, len(f), f"hit {f.hit.mean():.1%}")

F = pd.concat(rows, ignore_index=True)
print(f"\nALL kept signals: n={len(F)} hit {F.hit.mean():.1%}  (random 34.2%, break-even ~40%)\n")
for col in ["curve", "depth", "prior", "hist"]:
    F["q"] = pd.qcut(F[col], 5, labels=["Q1", "Q2", "Q3", "Q4", "Q5"])
    t = F.groupby("q", observed=True).agg(n=("hit", "size"), hit=("hit", "mean"), lo=(col, "min"), hi=(col, "max"))
    best = t.hit.idxmax()
    sub = F[F.q == best]
    sym_ok = (sub.groupby("sym").hit.mean() > F.groupby("sym").hit.mean()).sum()
    yr_ok = (sub.groupby("year").hit.mean() > F.groupby("year").hit.mean()).sum()
    print(f"--- {col}: hit by group (Q1 weakest -> Q5 strongest)")
    print("   " + "  ".join(f"{q}:{h:.1%} [{lo:+.2f}..{hi:+.2f}]" for q, h, lo, hi in zip(t.index, t.hit, t.lo, t.hi)))
    print(f"   best {best}: {t.hit[best]:.1%}, beats the average in {sym_ok}/5 symbols and {yr_ok}/5 years")
t = F.groupby("rsi_div").hit.agg(["size", "mean"])
print(f"--- rsi_div (Joyeb's false-signal filter): RSI diverging {t['mean'].get(1, np.nan):.1%} (n={t['size'].get(1, 0)}) "
      f"vs not {t['mean'].get(0, np.nan):.1%} (n={t['size'].get(0, 0)})")
# best simple combo: strongest 20% on two measures
for a, c in [("curve", "depth"), ("curve", "prior"), ("depth", "hist")]:
    sel = (F[a] >= F[a].quantile(0.6)) & (F[c] >= F[c].quantile(0.6))
    print(f"--- top 40% {a} AND top 40% {c}: n={sel.sum()} hit {F.hit[sel].mean():.1%}")
F.to_csv(ROOT / "research" / "macd_slope_strength.csv", index=False)
