"""Chop filters for SATS + SuperSmoother (same bar or 1 before) (Joyeb 2026-11-05: 'it pushes me in choppy markets').
Skip a kept signal when the market is choppy. DEV 2019-2023, 3m, decision 09:45-15:25.
  flips-in-30m >= k : SATS flipped (raw) k+ times in the previous 10 bars (whipsaw count), k = 1, 2
  CHOP(14) > 61.8   : Choppiness Index = 100*log10(sum ATR1 over 14 / (max high - min low over 14)) / log10(14)
  ER(20) < 0.3      : efficiency ratio |close - close[20]| / sum |close diff| over 20
  combos
Exits: SATS flip (else 15:55) | C: 1 ATR stop, 30 min. Options as other scripts.
Usage: python research/chop_filter.py dev|holdout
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
WARM = "2018-10-01" if PERIOD == "dev" else "2023-10-01"


def run(sym):
    d_all = pd.read_csv(ROOT / "data" / "alpaca" / f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
    d_all = d_all[(d_all.index >= WARM) & (d_all.index < HI)]
    t = d_all.index.hour * 60 + d_all.index.minute
    d_all = d_all[(t >= 570) & (t < 960)]
    b = resample(d_all, 3); r = sats._run(b, tf_minutes=3)
    trend = np.where(r["warm"], r["trend"], 0).astype(int); A3 = atr(b).to_numpy(); n = np.arange(len(b))
    c, h, l = b["close"], b["high"], b["low"]
    flip = ((r["trend"] != r["trend"].shift(1)) & r["warm"]).to_numpy().copy(); flip[:300] = False
    prev_flips = pd.Series(flip.astype(float)).shift(1).rolling(10, min_periods=1).sum().to_numpy()
    pc = c.shift(1)
    tr1 = pd.concat([h - l, (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1)
    chop = (100 * np.log10(tr1.rolling(14).sum() / (h.rolling(14).max() - l.rolling(14).min())) / np.log10(14)).to_numpy()
    er = ((c - c.shift(20)).abs() / c.diff().abs().rolling(20).sum()).to_numpy()
    m3 = b.index.hour * 60 + b.index.minute
    si = n[flip & (m3 >= 9 * 60 + 42) & (m3 <= 15 * 60 + 22) & (b.index >= pd.Timestamp(LO))]
    ss = trend[si]
    osc = np.asarray(F.osc(c, "ss", 12, 26), float); sl = np.diff(osc, prepend=osc[0])
    up = (sl > 0) & (np.roll(sl, 1) <= 0); dn = (sl < 0) & (np.roll(sl, 1) >= 0)
    up, dn = up | np.roll(up, 1), dn | np.roll(dn, 1)
    b1 = np.where(ss > 0, up[si], dn[si])
    d = d_all[d_all.index >= LO]
    O, H, L, C = (d[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    idx = d.index; day = idx.normalize(); tod = idx.hour * 60 + idx.minute
    iv = opt.realized_iv(d["close"]).reindex(idx).ffill().to_numpy(float)
    mleft = opt.minutes_left_array(idx, "weekly" if sym in SINGLE else "0dte")
    last = pd.Series(np.arange(len(idx)))[tod <= 955].groupby(day[tod <= 955]).max()
    day3 = b.index.normalize()

    def hs(mid):
        return (max(0.02, 0.015 * mid) if sym in SINGLE else opt.COSTS.get(sym, 0.015)) + opt.COMMISSION

    def trade(j, s, mode):
        dec = b.index[j] + pd.Timedelta(minutes=3); i = idx.searchsorted(dec); a = A3[j]
        if i >= len(idx) or day[i] != dec.normalize() or not (a > 0) or not np.isfinite(iv[i]): return None
        e = last.get(day[i])
        if e is None or e <= i: return None
        S0 = O[i]; call = s > 0; k_ex = None
        if mode == "SATS":
            q = j + 1
            while q < len(b) and day3[q] == day3[j]:
                if trend[q] != s:
                    k_ex = idx.searchsorted(b.index[q] + pd.Timedelta(minutes=3)); break
                q += 1
            if k_ex is None or k_ex > e: k_ex, S1 = e, C[e]
            else: S1 = O[k_ex]
        else:
            stp = S0 - s * a; tmax = min(29, e - i); sg = slice(i, e + 1)
            adv = L[sg] if call else H[sg]
            hit = np.flatnonzero((adv <= stp) if call else (adv >= stp))
            if len(hit) and hit[0] <= tmax:
                k = hit[0]; k_ex = i + k; S1 = (min(stp, O[k_ex]) if call else max(stp, O[k_ex])) if k > 0 else stp
            else:
                k_ex = i + tmax; S1 = C[k_ex]
        R = s * (S1 - S0) / a
        step = opt.auto_strike_step(S0) if sym in SINGLE else 1.0
        K = opt.atm_strike(S0, step, 0, call)
        mi = float(opt.bs_price(S0, K, mleft[i], iv[i], call)); pi = mi + hs(mi)
        mo = float(opt.bs_price(S1, K, max(mleft[k_ex] - 1, 0.5), iv[i], call)); po = max(mo - hs(mo), 0)
        return R, 100 * (po - pi)

    rows = []
    for j, s, k in zip(si, ss, b1):
        if not k: continue
        s = int(s)
        rules = {"SATS + SS b1 [current]": True,
                 "skip if >=1 SATS flip in last 30m": prev_flips[j] < 1,
                 "skip if >=2 SATS flips in last 30m": prev_flips[j] < 2,
                 "skip if CHOP(14) > 61.8": not (chop[j] > 61.8),
                 "skip if ER(20) < 0.3": not (er[j] < 0.3),
                 "skip if >=2 flips OR CHOP > 61.8": prev_flips[j] < 2 and not (chop[j] > 61.8),
                 "ONLY choppy (CHOP > 61.8) [check]": chop[j] > 61.8}
        hits = [nm for nm, ok in rules.items() if ok]
        for mode in ("SATS", "C"):
            o = trade(j, s, mode)
            if o:
                for nm in hits: rows.append((sym, b.index[j].year, nm, mode) + o)
    return rows


allr = []
for sym in ["SPY", "QQQ", "IWM", "MU", "AMD"]:
    allr += run(sym); print(sym, "done", flush=True)
T = pd.DataFrame(allr, columns=["sym", "year", "rule", "exit", "R", "opt"])


def agg(g):
    yr = g.groupby("year").R.mean()
    return pd.Series({"n": len(g), "win%": (g.R > 0).mean(), "avg win R": g.R[g.R > 0].mean(),
                      "avg loss R": g.R[g.R <= 0].mean(), "exp R": g.R.mean(), "option $": g.opt.mean(),
                      "yrs R>0": f"{int((yr > 0).sum())}/{len(yr)}", "syms R>0": int((g.groupby("sym").R.mean() > 0).sum())})


pd.set_option("display.width", 250)
S = T.groupby(["rule", "exit"]).apply(agg, include_groups=False)
print(S.to_string(formatters={"n": "{:.0f}".format, "win%": "{:.1%}".format, "avg win R": "{:+.2f}".format,
      "avg loss R": "{:+.2f}".format, "exp R": "{:+.3f}".format, "option $": "{:+.2f}".format}))
print(f"period: {PERIOD} {LO}..{HI}  exits: SATS = hold until SATS flips; C = 1 ATR stop 30 min")
S.to_csv(ROOT / "research" / f"chop_filter_{PERIOD}.csv")
