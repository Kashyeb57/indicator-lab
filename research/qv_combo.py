"""SATS + SuperSmoother (same bar or 1 before) + Joyeb's Quant Velocity 'explosive' entry (2026-11-05).
Goal: skip choppy signals, keep only explosive ones. DEV 2019-2023, 3m, decision 09:45-15:25 (and day signals excluded).
Quant Velocity (pine/quant_velocity_quality.pine), on 3m bars, BUY side (SELL mirrored):
  ema9 > ema15; velocity = (linreg(ema9,3,0) - linreg(ema9,3,1)) / mintick = (ema9 - ema9[2]) / 2 / 0.01 > 18;
  |spread| expanding; close > EMA200; |EMA200 slope| > 0.05 ticks; volume > SMA20; RSI14 > 50;
  close in the top 40% of the candle range.
Variants: QV all filters (faithful) | QV without the 200-EMA trend part | velocity in ATR units (> 0.3 ATR) instead of ticks.
Exits: SATS flip (else 15:55) | C: 1 ATR stop, 30 min | QV: velocity < 2.5 ticks or close < EMA15 (long), at next 1-min open.
Usage: python research/qv_combo.py dev|holdout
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


def rsi(c, n=14):
    d = c.diff(); up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d).clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def run(sym):
    d_all = pd.read_csv(ROOT / "data" / "alpaca" / f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
    d_all = d_all[(d_all.index >= WARM) & (d_all.index < HI)]
    t = d_all.index.hour * 60 + d_all.index.minute
    d_all = d_all[(t >= 570) & (t < 960)]
    b = resample(d_all, 3); r = sats._run(b, tf_minutes=3)
    trend = np.where(r["warm"], r["trend"], 0).astype(int)
    A3 = atr(b).to_numpy(); n = np.arange(len(b))
    c, o3, h3, l3, v = b["close"], b["open"], b["high"], b["low"], b["volume"].astype(float)
    e9, e15, e200 = (c.ewm(span=k, adjust=False).mean() for k in (9, 15, 200))
    vel = ((e9 - e9.shift(2)) / 2 / 0.01).to_numpy()
    vel_atr = ((e9 - e9.shift(2)) / 2).to_numpy() / A3
    spread = (e9 - e15).to_numpy(); expand = np.abs(spread) > np.abs(np.r_[np.nan, spread[:-1]])
    tslope = ((e200 - e200.shift(1)) / 0.01).to_numpy()
    volok = (v > v.rolling(20).mean()).to_numpy(); rs = rsi(c).to_numpy()
    rng = (h3 - l3).to_numpy(); cl = c.to_numpy()
    strong_b = cl > l3.to_numpy() + 0.6 * rng; strong_s = cl < h3.to_numpy() - 0.6 * rng
    E9, E15, E200 = e9.to_numpy(), e15.to_numpy(), e200.to_numpy()

    def qv(i, s, trend_filter=True, vel_mode="ticks"):
        vv = vel[i] if vel_mode == "ticks" else vel_atr[i]
        th = 18 if vel_mode == "ticks" else 0.3
        base = (s * (E9[i] - E15[i]) > 0) and (s * vv > th) and expand[i] and volok[i] and \
               (rs[i] > 50 if s > 0 else rs[i] < 50) and (strong_b[i] if s > 0 else strong_s[i])
        if trend_filter:
            base = base and (s * (cl[i] - E200[i]) > 0) and abs(tslope[i]) > 0.05
        return bool(base)

    flip = ((r["trend"] != r["trend"].shift(1)) & r["warm"]).to_numpy().copy(); flip[:300] = False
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
        if mode in ("SATS", "QV"):
            q = j + 1
            while q < len(b) and day3[q] == day3[j]:
                ex = trend[q] != s if mode == "SATS" else \
                    ((vel[q] < 2.5 or cl[q] < E15[q]) if s > 0 else (vel[q] > -2.5 or cl[q] > E15[q]))
                if ex:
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
        s = int(s)
        rules = {"all SATS": True, "SATS + SS b1 [current]": bool(k),
                 "SS b1 + QV (all filters)": bool(k) and qv(j, s),
                 "SS b1 + QV without 200-EMA part": bool(k) and qv(j, s, trend_filter=False),
                 "SS b1 + QV, velocity in ATR (>0.3)": bool(k) and qv(j, s, vel_mode="atr"),
                 "SATS + QV (all filters), no SS": qv(j, s)}
        hits = [nm for nm, ok in rules.items() if ok]
        if not hits: continue
        for mode in ("SATS", "C", "QV"):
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
print(f"period: {PERIOD} {LO}..{HI}  exits: SATS = hold until SATS flips; C = 1 ATR stop 30 min; QV = QV's own exit")
S.to_csv(ROOT / "research" / f"qv_combo_{PERIOD}.csv")
