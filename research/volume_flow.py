"""Volume-flow confirmation (Joyeb, 2026-11-04: 'price can be manipulated but not the volume').
Usage: python research/volume_flow.py dev|holdout
Idea: confirm a SATS flip with the DIRECTION volume is flowing, not just how much volume there is.
Volume-flow lines (3m bars, causal):
  OBV            on-balance volume: +vol on up closes, -vol on down closes
  A/D            accumulation/distribution: close-location value x volume, cumulative
  VW-MACD        volume-weighted MACD: VWMA(12) - VWMA(26)
  Force          Elder force index: (close - prev close) x volume
Confirmation types (same bar or 1 bar before, like sats_ehlers_b1):
  'turn'  : SuperSmoother 12/26 oscillator of the volume line turns the same way (OBV, A/D, VW-MACD)
  'sign'  : CMF(20) / Force EMA(13) is on the signal's side (> 0 for BUY) on the signal bar
Each tested on ALL SATS and on SATS + SuperSmoother (same bar or 1 before) = Joyeb's current favourite.
Entry next 1-min open, 1 ATR stop; A = target 1.5 / 30 min, C = hold 30 min; options as exit_styles.py.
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


def turns_b1(o):
    o = np.asarray(o, float); sl = np.diff(o, prepend=o[0])
    up = (sl > 0) & (np.roll(sl, 1) <= 0); dn = (sl < 0) & (np.roll(sl, 1) >= 0)
    return up | np.roll(up, 1), dn | np.roll(dn, 1)


def volume_lines(b):
    c, h, l, v = b["close"], b["high"], b["low"], b["volume"].astype(float)
    obv = (np.sign(c.diff()).fillna(0) * v).cumsum()
    clv = ((c - l) - (h - c)) / (h - l).replace(0, np.nan)
    ad = (clv.fillna(0) * v).cumsum()
    vwma = lambda n: (c * v).rolling(n).sum() / v.rolling(n).sum()
    vwmacd = vwma(12) - vwma(26)
    cmf = (clv.fillna(0) * v).rolling(20).sum() / v.rolling(20).sum()
    force = (c.diff() * v).ewm(span=13, adjust=False).mean()
    return {"OBV": obv, "A/D": ad, "VW-MACD": vwmacd.bfill(), "CMF": cmf, "Force": force}


def run(sym):
    d = pd.read_csv(ROOT / "data" / "alpaca" / f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
    d = d[(d.index >= LO) & (d.index < HI)]
    b = resample(d, 3); r = sats._run(b, tf_minutes=3)
    A3 = atr(b).to_numpy(); n = np.arange(len(b))
    flip = ((r["trend"] != r["trend"].shift(1)) & r["warm"]).to_numpy().copy(); flip[:300] = False
    m3 = b.index.hour * 60 + b.index.minute
    si = n[flip & (m3 >= 9 * 60 + 42) & (m3 <= 15 * 60 + 22)]; s = r["trend"].to_numpy()[si].astype(int)
    pick = lambda u, dd: np.where(s > 0, u[si], dd[si])
    su, sd = turns_b1(F.osc(b["close"], "ss", 12, 26)); ss_b1 = pick(su, sd)
    V = volume_lines(b); conf = {}
    for name in ("OBV", "A/D", "VW-MACD"):
        u, dd = turns_b1(F.osc(V[name], "ss", 12, 26) if name != "VW-MACD" else V[name])
        conf[f"{name} turn"] = pick(u, dd)
    for name in ("CMF", "Force"):
        x = V[name].to_numpy(); conf[f"{name} sign"] = np.where(s > 0, x[si] > 0, x[si] < 0)
    # outcomes
    O, H, L, C = (d[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    idx = d.index; day = idx.normalize(); tod = idx.hour * 60 + idx.minute
    iv = opt.realized_iv(d["close"]).reindex(idx).ffill().to_numpy(float)
    mleft = opt.minutes_left_array(idx, "weekly" if sym in SINGLE else "0dte")
    dec = b.index[si] + pd.Timedelta(minutes=3); ei = idx.searchsorted(dec)
    last = pd.Series(np.arange(len(idx)))[tod <= 15 * 60 + 55].groupby(day[tod <= 15 * 60 + 55]).max()

    def hs(mid):
        return (max(0.02, 0.015 * mid) if sym in SINGLE else opt.COSTS.get(sym, 0.015)) + opt.COMMISSION

    out = np.full((len(si), 4), np.nan)
    for t, (i, sd_, a) in enumerate(zip(ei, s, A3[si])):
        if i >= len(idx) or day[i] != dec[t].normalize() or not (a > 0) or not np.isfinite(iv[i]):
            continue
        e = last.get(day[i])
        if e is None or e <= i: continue
        S0 = O[i]; call = sd_ > 0; sg = slice(i, e + 1)
        fav = (H[sg] - S0) / a if call else (S0 - L[sg]) / a
        adv = (L[sg] - S0) / a if call else (S0 - H[sg]) / a
        opn = sd_ * (O[sg] - S0) / a; cls = sd_ * (C[sg] - S0) / a; m = len(fav)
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
        mo = float(opt.bs_price(S0 + sd_ * RC * a, K, max(mleft[i + kC] - 1, 0.5), iv[i], call)); po = max(mo - hs(mo), 0)
        out[t] = (hit, RA, RC, 100 * (po - pi))
    masks = {"all SATS": np.ones(len(si), bool), "SATS + SS (same or 1 before) [current]": ss_b1}
    for k, v in conf.items():
        masks[f"SATS + {k}"] = v
        masks[f"SATS + SS b1 + {k}"] = ss_b1 & v
    return out, masks, np.full(len(si), sym)


R, M, S = [], {}, []
for sym in ["SPY", "QQQ", "IWM", "MU", "AMD"]:
    o, m, sy = run(sym); R.append(o); S.append(sy)
    for k, v in m.items(): M.setdefault(k, []).append(v)
    print(sym, "done", flush=True)
X = np.concatenate(R); S = np.concatenate(S); ok = ~np.isnan(X[:, 0])
rows = []
for name, parts in M.items():
    k = np.concatenate(parts) & ok; RC = X[k, 2]
    rows.append({"rule": name, "n": k.sum(), "kept": k.sum() / ok.sum(), "hit": X[k, 0].mean(),
                 "exp R A": X[k, 1].mean(), "exp R C": RC.mean(), "avg win R": RC[RC > 0].mean(),
                 "option $/trade": X[k, 3].mean(),
                 "syms better than all-SATS": int(sum(X[k & (S == s), 3].mean() > X[ok & (S == s), 3].mean()
                                                      for s in set(S)))})
T = pd.DataFrame(rows)
pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 60)
print("\nbreak-even ~40% hit; random 34.2%")
print(T.to_string(index=False, formatters={"n": "{:.0f}".format, "kept": "{:.1%}".format, "hit": "{:.1%}".format,
      "exp R A": "{:+.3f}".format, "exp R C": "{:+.3f}".format, "avg win R": "{:+.2f}".format,
      "option $/trade": "{:+.2f}".format}))
print(f"period: {PERIOD} {LO}..{HI}")
T.to_csv(ROOT / "research" / f"volume_flow_{PERIOD}.csv", index=False)
