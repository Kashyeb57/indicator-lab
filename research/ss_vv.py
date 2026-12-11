"""SATS + SuperSmoother same bar + volume + EASED velocity (Joyeb, 2026-11-04).
Usage: python research/ss_vv.py dev|holdout   (dev = 2019-2023, holdout = 2024-01-01 .. end of data; run holdout ONCE)
volume   : 3m bar volume > its 20-bar average
velocity : EMA-9 velocity (EMA9 - EMA9[2]) / 2 / ATR(14) > 0.3 in the signal direction (as in sats_filtered)
Entry next 1-min open, 1 ATR stop, hard exit 15:55. Metrics:
  hit      : 1.5 ATR target before stop within 30 min (old definition)
  exp R A  : avg R with target 1.5 / 30 min;  exp R C : avg R holding 30 min (stop only)
  avg win/loss R (C), option $/trade (C), same option model as research/exit_styles.py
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


PERIOD = sys.argv[1] if len(sys.argv) > 1 else "dev"
LO, HI = ("2019-01-01", "2024-01-01") if PERIOD == "dev" else ("2024-01-01", "2100-01-01")


def run(sym):
    d = pd.read_csv(ROOT / "data" / "alpaca" / f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
    d = d[(d.index >= LO) & (d.index < HI)]
    b = resample(d, 3); r = sats._run(b, tf_minutes=3)
    A3 = atr(b).to_numpy(); n = np.arange(len(b))
    flip = ((r["trend"] != r["trend"].shift(1)) & r["warm"]).to_numpy().copy(); flip[:300] = False
    m3 = b.index.hour * 60 + b.index.minute
    si = n[flip & (m3 >= 9 * 60 + 42) & (m3 <= 15 * 60 + 22)]; ss = r["trend"].to_numpy()[si].astype(int)
    # filters on 3m bars
    o = np.asarray(F.osc(b["close"], "ss", 12, 26), float); sl = np.diff(o, prepend=o[0])
    up = (sl > 0) & (np.roll(sl, 1) <= 0); dn = (sl < 0) & (np.roll(sl, 1) >= 0)
    ss_ok = np.where(ss > 0, up[si], dn[si])
    v = b["volume"]; vol_ok = (v > v.rolling(20).mean()).to_numpy()[si]
    c = b["close"]; e9 = c.ewm(span=9, adjust=False).mean()
    pc = c.shift(1)
    tr = pd.concat([b["high"] - b["low"], (b["high"] - pc).abs(), (b["low"] - pc).abs()], axis=1).max(axis=1)
    a14 = tr.ewm(alpha=1 / 14, adjust=False).mean()
    vel = (((e9 - e9.shift(2)) / 2) / a14).to_numpy()[si]
    # outcomes on 1m
    O, H, L, C = (d[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    idx = d.index; day = idx.normalize(); tod = idx.hour * 60 + idx.minute
    iv = opt.realized_iv(d["close"]).reindex(idx).ffill().to_numpy(float)
    mleft = opt.minutes_left_array(idx, "weekly" if sym in SINGLE else "0dte")
    dec = b.index[si] + pd.Timedelta(minutes=3); ei = idx.searchsorted(dec)
    last = pd.Series(np.arange(len(idx)))[tod <= 15 * 60 + 55].groupby(day[tod <= 15 * 60 + 55]).max()

    def hs(mid):
        return (max(0.02, 0.015 * mid) if sym in SINGLE else opt.COSTS.get(sym, 0.015)) + opt.COMMISSION

    out = np.full((len(si), 4), np.nan)  # hit, RA, RC, opt$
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
        tA = min(29, m - 1)
        hit = float(kt < ks and kt <= tA)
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
    masks = {"all SATS (no filter)": np.ones(len(si), bool),
             "SuperSmoother same bar": ss_ok,
             "SS + volume": ss_ok & vol_ok}
    for th in (0.0, 0.05, 0.10, 0.15, 0.20, 0.30):
        masks[f"SS + volume + velocity > {th:.2f} ATR"] = ss_ok & vol_ok & (ss * vel > th)
    return out, masks, b.index[si].year


R, M, Y, S = [], {}, [], []
for sym in ["SPY", "QQQ", "IWM", "MU", "AMD"]:
    o, m, y = run(sym); R.append(o); Y.append(y); S.append(np.full(len(o), sym))
    for k, v in m.items(): M.setdefault(k, []).append(v)
    print(sym, "done", flush=True)
X = np.concatenate(R); Y = np.concatenate(Y); S = np.concatenate(S); ok = ~np.isnan(X[:, 0])
rows = []
for name, parts in M.items():
    k = np.concatenate(parts) & ok; RC = X[k, 2]
    rows.append({"rule": name, "n": k.sum(), "kept": k.sum() / ok.sum(), "hit": X[k, 0].mean(),
                 "exp R A": X[k, 1].mean(), "exp R C": RC.mean(), "avg win R": RC[RC > 0].mean(),
                 "avg loss R": RC[RC <= 0].mean(), "option $/trade": X[k, 3].mean(),
                 "years opt>0 (of %d)" % len(set(Y)): sum(X[k & (Y == yy), 3].mean() > 0 for yy in sorted(set(Y))),
                 "syms opt>0": sum(X[k & (S == s), 3].mean() > 0 for s in ["SPY", "QQQ", "IWM", "MU", "AMD"])})
T = pd.DataFrame(rows)
pd.set_option("display.width", 250)
print("\nBreak-even ~40% hit for options; random 34.2%")
print(T.to_string(index=False, formatters={"n": "{:.0f}".format, "kept": "{:.1%}".format, "hit": "{:.1%}".format,
      "exp R A": "{:+.3f}".format, "exp R C": "{:+.3f}".format, "avg win R": "{:+.2f}".format,
      "avg loss R": "{:+.2f}".format, "option $/trade": "{:+.2f}".format}))
print(f"period: {PERIOD} {LO}..{HI}")
T.to_csv(ROOT / "research" / f"ss_vv_{PERIOD}.csv", index=False)
