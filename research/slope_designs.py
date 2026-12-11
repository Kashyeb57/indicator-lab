"""Audio filter-slope grid as the SATS same-bar filter (Joyeb, 2026-11-04, electronica.org.uk 'filter slopes').
DEV 2019-2023, 3m SATS flips 09:45-15:25, entry next 1-min open, 1 ATR stop, hard exit 15:55.
Designs: low-pass of price at 6/12/18/24 dB/oct (1-4 poles) x cutoff 6/10/20 bars, MACD-style 12/26 at 1-4 poles,
roofing (high-pass + SuperSmoother), resonant bandpass (narrow vs wide band).
Per design (keep a SATS signal only if the design's slope turns the same way on that same bar):
  kept, exp R (A: tgt 1.5/30m), exp R (C: hold 30m), avg win R / loss R (C), option $/trade (C).
Same option model as research/exit_styles.py.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd

from lab import filters as F
from lab import options as opt
from lab.indicators import sats
from lab.odte import atr, resample

SINGLE = {"MU", "AMD"}
DESIGNS = {}
for poles, db in ((1, 6), (2, 12), (3, 18), (4, 24)):
    for P in (6, 10, 20):
        DESIGNS[f"low-pass {db} dB/oct, cutoff {P}"] = ("lp", {"period": P, "poles": poles})
    DESIGNS[f"MACD 12/26 at {db} dB/oct"] = ("macd", {"poles": poles})
for hp, lp in ((48, 10), (48, 6), (96, 10), (24, 6)):
    DESIGNS[f"roofing hp {hp} + lp {lp}"] = ("roof", {"hp": hp, "lp": lp})
for P in (10, 20):
    for dl, q in ((0.1, "high Q"), (0.5, "low Q")):
        DESIGNS[f"bandpass {P} bars, {q}"] = ("bp", {"period": P, "delta": dl})


def outcomes(sym):
    d = pd.read_csv(ROOT / "data" / "alpaca" / f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
    d = d[(d.index >= "2019-01-01") & (d.index < "2024-01-01")]
    b = resample(d, 3); r = sats._run(b, tf_minutes=3)
    A3 = atr(b).to_numpy(); n = np.arange(len(b))
    flip = ((r["trend"] != r["trend"].shift(1)) & r["warm"]).to_numpy().copy(); flip[:300] = False
    m3 = b.index.hour * 60 + b.index.minute
    si = n[flip & (m3 >= 9 * 60 + 42) & (m3 <= 15 * 60 + 22)]; ss = r["trend"].to_numpy()[si].astype(int)
    O, H, L, C = (d[c].to_numpy(float) for c in ("open", "high", "low", "close"))
    idx = d.index; day = idx.normalize(); tod = idx.hour * 60 + idx.minute
    iv = opt.realized_iv(d["close"]).reindex(idx).ffill().to_numpy(float)
    mleft = opt.minutes_left_array(idx, "weekly" if sym in SINGLE else "0dte")
    dec = b.index[si] + pd.Timedelta(minutes=3); ei = idx.searchsorted(dec)
    last = pd.Series(np.arange(len(idx)))[tod <= 15 * 60 + 55].groupby(day[tod <= 15 * 60 + 55]).max()

    def hs(mid):
        return (max(0.02, 0.015 * mid) if sym in SINGLE else opt.COSTS.get(sym, 0.015)) + opt.COMMISSION

    out = np.full((len(si), 3), np.nan)   # R_A, R_C, option $ C
    for t, (i, s, a) in enumerate(zip(ei, ss, A3[si])):
        if i >= len(idx) or day[i] != dec[t].normalize() or not (a > 0) or not np.isfinite(iv[i]):
            continue
        e = last.get(day[i]);
        if e is None or e <= i: continue
        S0 = O[i]; call = s > 0; sg = slice(i, e + 1)
        fav = (H[sg] - S0) / a if call else (S0 - L[sg]) / a
        adv = (L[sg] - S0) / a if call else (S0 - H[sg]) / a
        opn = s * (O[sg] - S0) / a; cls = s * (C[sg] - S0) / a; m = len(fav)
        ks = np.flatnonzero(adv <= -1); ks = ks[0] if len(ks) else 10 ** 6
        kt = np.flatnonzero(fav >= 1.5); kt = kt[0] if len(kt) else 10 ** 6
        tA = min(29, m - 1)
        if ks <= min(kt, tA): RA = min(-1.0, opn[ks]) if ks > 0 else -1.0
        elif kt <= tA: RA = max(1.5, opn[kt]) if kt > 0 else 1.5
        else: RA = cls[tA]
        if ks <= tA: kC, RC = ks, (min(-1.0, opn[ks]) if ks > 0 else -1.0)
        else: kC, RC = tA, cls[tA]
        step = opt.auto_strike_step(S0) if sym in SINGLE else 1.0
        K = opt.atm_strike(S0, step, 0, call)
        mi = float(opt.bs_price(S0, K, mleft[i], iv[i], call)); pi = mi + hs(mi)
        mo = float(opt.bs_price(S0 + s * RC * a, K, max(mleft[i + kC] - 1, 0.5), iv[i], call)); po = max(mo - hs(mo), 0)
        out[t] = (RA, RC, 100 * (po - pi))
    keeps = {}
    for name, (kind, p) in DESIGNS.items():
        o = np.asarray(F.design(b["close"], kind, **p), float); sl = np.diff(o, prepend=o[0])
        up = (sl > 0) & (np.roll(sl, 1) <= 0); dn = (sl < 0) & (np.roll(sl, 1) >= 0)
        keeps[name] = np.where(ss > 0, up[si], dn[si])
    keeps["(no filter: all SATS)"] = np.ones(len(si), bool)
    return out, keeps


res, kp = [], {}
for sym in ["SPY", "QQQ", "IWM", "MU", "AMD"]:
    o, k = outcomes(sym); res.append(o)
    for name, v in k.items(): kp.setdefault(name, []).append(v)
    print(sym, "done", flush=True)
X = np.concatenate(res); ok = ~np.isnan(X[:, 0])
rows = []
for name, parts in kp.items():
    keep = np.concatenate(parts) & ok
    RC = X[keep, 1]
    rows.append({"design": name, "kept": keep.sum() / ok.sum(), "n": keep.sum(),
                 "exp R tgt1.5/30m": X[keep, 0].mean(), "exp R hold30m": RC.mean(),
                 "avg win R": RC[RC > 0].mean(), "avg loss R": RC[RC <= 0].mean(),
                 "option $/trade": X[keep, 2].mean()})
T = pd.DataFrame(rows).sort_values("exp R hold30m", ascending=False)
pd.set_option("display.width", 250)
print(T.to_string(index=False, formatters={"kept": "{:.1%}".format, "n": "{:.0f}".format,
      "exp R tgt1.5/30m": "{:+.3f}".format, "exp R hold30m": "{:+.3f}".format, "avg win R": "{:+.2f}".format,
      "avg loss R": "{:+.2f}".format, "option $/trade": "{:+.2f}".format}))
T.to_csv(ROOT / "research" / "slope_designs.csv", index=False)
