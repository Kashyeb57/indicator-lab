"""SATS + SuperSmoother 12/26 + Adaptive MACD (Joyeb's settings), all on the SAME bar (2026-11-04). DEV 2019-2023.
Keep a SATS flip only if on that same 3m bar:
  SuperSmoother 12/26 slope turns the same way AND Adaptive MACD (EMA 12/26, his inputs) slope turns the same way.
References: SS only, MACD only, either one, all SATS. Entry next 1-min open, 1 ATR stop.
A = target 1.5 ATR / 30 min, C = hold 30 min. Options as research/exit_styles.py.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd

from lab import filters as F
from lab import options as opt
from lab.indicators import adaptive_macd, sats
from lab.odte import atr, resample

SINGLE = {"MU", "AMD"}


def turns(o):
    o = np.asarray(o, float); sl = np.diff(o, prepend=o[0])
    return (sl > 0) & (np.roll(sl, 1) <= 0), (sl < 0) & (np.roll(sl, 1) >= 0)


def run(sym):
    d = pd.read_csv(ROOT / "data" / "alpaca" / f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
    d = d[(d.index >= "2019-01-01") & (d.index < "2024-01-01")]
    b = resample(d, 3); r = sats._run(b, tf_minutes=3)
    A3 = atr(b).to_numpy(); n = np.arange(len(b))
    flip = ((r["trend"] != r["trend"].shift(1)) & r["warm"]).to_numpy().copy(); flip[:300] = False
    m3 = b.index.hour * 60 + b.index.minute
    si = n[flip & (m3 >= 9 * 60 + 42) & (m3 <= 15 * 60 + 22)]; ss = r["trend"].to_numpy()[si].astype(int)
    su, sd = turns(F.osc(b["close"], "ss", 12, 26))
    mu, md = turns(adaptive_macd.compute_all(b, inflection_mult=0.065)["macd"])
    ss_ok = np.where(ss > 0, su[si], sd[si]); mac_ok = np.where(ss > 0, mu[si], md[si])
    O, H, L, C = (d[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    idx = d.index; day = idx.normalize(); tod = idx.hour * 60 + idx.minute
    iv = opt.realized_iv(d["close"]).reindex(idx).ffill().to_numpy(float)
    mleft = opt.minutes_left_array(idx, "weekly" if sym in SINGLE else "0dte")
    dec = b.index[si] + pd.Timedelta(minutes=3); ei = idx.searchsorted(dec)
    last = pd.Series(np.arange(len(idx)))[tod <= 15 * 60 + 55].groupby(day[tod <= 15 * 60 + 55]).max()

    def hs(mid):
        return (max(0.02, 0.015 * mid) if sym in SINGLE else opt.COSTS.get(sym, 0.015)) + opt.COMMISSION

    out = np.full((len(si), 4), np.nan)
    for t, (i, s, a) in enumerate(zip(ei, ss, A3[si])):
        if i >= len(idx) or day[i] != dec[t].normalize() or not (a > 0) or not np.isfinite(iv[i]):
            continue
        e = last.get(day[i])
        if e is None or e <= i: continue
        S0 = O[i]; call = s > 0; sg = slice(i, e + 1)
        fav = (H[sg] - S0) / a if call else (S0 - L[sg]) / a
        adv = (L[sg] - S0) / a if call else (S0 - H[sg]) / a
        opn = s * (O[sg] - S0) / a; cls = s * (C[sg] - S0) / a; m = len(fav)
        ks = np.flatnonzero(adv <= -1); ks = ks[0] if len(ks) else 10 ** 6
        kt = np.flatnonzero(fav >= 1.5); kt = kt[0] if len(kt) else 10 ** 6
        tA = min(29, m - 1); hit = float(kt < ks and kt <= tA)
        if ks <= min(kt, tA): RA = min(-1.0, opn[ks]) if ks > 0 else -1.0
        elif kt <= tA: RA = max(1.5, opn[kt]) if kt > 0 else 1.5
        else: RA = cls[tA]
        if ks <= tA: kC, RC = ks, (min(-1.0, opn[ks]) if ks > 0 else -1.0)
        else: kC, RC = tA, cls[tA]
        step = opt.auto_strike_step(S0) if sym in SINGLE else 1.0
        K = opt.atm_strike(S0, step, 0, call)
        mi = float(opt.bs_price(S0, K, mleft[i], iv[i], call)); pi = mi + hs(mi)
        mo = float(opt.bs_price(S0 + s * RC * a, K, max(mleft[i + kC] - 1, 0.5), iv[i], call)); po = max(mo - hs(mo), 0)
        out[t] = (hit, RA, RC, 100 * (po - pi))
    masks = {"SATS + SuperSmoother + Adaptive MACD (BOTH same bar)": ss_ok & mac_ok,
             "SATS + SuperSmoother only (current default)": ss_ok,
             "SATS + Adaptive MACD only": mac_ok,
             "SATS + either one": ss_ok | mac_ok,
             "all SATS": np.ones(len(si), bool)}
    return out, masks, b.index[si].year, np.full(len(si), sym)


R, M, Y, S = [], {}, [], []
for sym in ["SPY", "QQQ", "IWM", "MU", "AMD"]:
    o, m, y, s = run(sym); R.append(o); Y.append(y); S.append(s)
    for k, v in m.items(): M.setdefault(k, []).append(v)
    print(sym, "done", flush=True)
X = np.concatenate(R); Y = np.concatenate(Y); S = np.concatenate(S); ok = ~np.isnan(X[:, 0])
rows = []
for name, parts in M.items():
    k = np.concatenate(parts) & ok; RC = X[k, 2]
    rows.append({"rule": name, "n": k.sum(), "kept": k.sum() / ok.sum(), "hit": X[k, 0].mean(),
                 "exp R A": X[k, 1].mean(), "exp R C": RC.mean(), "avg win R": RC[RC > 0].mean(),
                 "avg loss R": RC[RC <= 0].mean(), "option $/trade": X[k, 3].mean(),
                 "best sym $": max(X[k & (S == s), 3].mean() for s in set(S)),
                 "best year $": max(X[k & (Y == yy), 3].mean() for yy in set(Y))})
T = pd.DataFrame(rows)
pd.set_option("display.width", 250)
print("\nbreak-even ~40% hit; random 34.2%")
print(T.to_string(index=False, formatters={"n": "{:.0f}".format, "kept": "{:.1%}".format, "hit": "{:.1%}".format,
      "exp R A": "{:+.3f}".format, "exp R C": "{:+.3f}".format, "avg win R": "{:+.2f}".format, "avg loss R": "{:+.2f}".format,
      "option $/trade": "{:+.2f}".format, "best sym $": "{:+.2f}".format, "best year $": "{:+.2f}".format}))
both = np.concatenate(M["SATS + SuperSmoother + Adaptive MACD (BOTH same bar)"]) & ok
print("\nBOTH rule by symbol:")
for s in ["SPY", "QQQ", "IWM", "MU", "AMD"]:
    k = both & (S == s); print(f"  {s}: n={k.sum()} hit {X[k, 0].mean():.1%} expR(C) {X[k, 2].mean():+.3f} opt {X[k, 3].mean():+.2f}")
T.to_csv(ROOT / "research" / "ss_macd_combo.csv", index=False)
