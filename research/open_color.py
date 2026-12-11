"""Joyeb 2026-11-05: signal at the OPEN when SATS already points a way and the candle body agrees.
SATS carried trend = trend on the last 3m bar before 09:30 (from yesterday).
SELL (carried SHORT): first 3m candle of the day whose body is RED (close < open), within the wait window;
                      green candles are skipped (wait for the next). BUY mirrored (green body).
Wait windows: first candle only | up to 2 candles | up to 10:00 | up to 10:30 (bar start).
SuperSmoother 12/26 options: none | slope agrees on that bar | turn the same way on that bar or 1 before (like sats_ehlers_b1).
Also: + gap agrees (open vs previous close in the same direction), as an extra column.
Entry: next 1-min open after the signal candle closes. One trade per symbol per day.
Exits: SATS  = hold until the 3m SATS trend flips against the trade, else 15:55
       C     = 1 ATR stop, hold 30 min
       TD    = stop at the signal candle's other extreme (high for SELL), hold to 15:55
Usage: python research/open_color.py dev|holdout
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
WARM = "2018-11-01" if PERIOD == "dev" else "2023-11-01"
WAITS = {"1st candle only": 1, "up to 2 candles": 2, "up to 10:00": 10, "up to 10:30": 20}


def run(sym):
    d_all = pd.read_csv(ROOT / "data" / "alpaca" / f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
    d_all = d_all[(d_all.index >= WARM) & (d_all.index < HI)]
    t = d_all.index.hour * 60 + d_all.index.minute
    d_all = d_all[(t >= 570) & (t < 960)]
    b = resample(d_all, 3); r = sats._run(b, tf_minutes=3)
    trend = np.where(r["warm"], r["trend"], 0).astype(int); A3 = atr(b).to_numpy()
    O3, H3, L3, C3 = (b[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    o_ = np.asarray(F.osc(b["close"], "ss", 12, 26), float); sl = np.diff(o_, prepend=o_[0])
    t_up = (sl > 0) & (np.roll(sl, 1) <= 0); t_dn = (sl < 0) & (np.roll(sl, 1) >= 0)
    t_up1, t_dn1 = t_up | np.roll(t_up, 1), t_dn | np.roll(t_dn, 1)
    day3 = b.index.normalize(); m3 = b.index.hour * 60 + b.index.minute
    d = d_all[d_all.index >= LO]
    O, H, L, C = (d[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    idx = d.index; day = idx.normalize(); tod = idx.hour * 60 + idx.minute
    iv = opt.realized_iv(d["close"]).reindex(idx).ffill().to_numpy(float)
    mleft = opt.minutes_left_array(idx, "weekly" if sym in SINGLE else "0dte")
    last = pd.Series(np.arange(len(idx)))[tod <= 955].groupby(day[tod <= 955]).max()
    first3 = pd.Series(np.arange(len(b))).groupby(day3).min()

    def hs(mid):
        return (max(0.02, 0.015 * mid) if sym in SINGLE else opt.COSTS.get(sym, 0.015)) + opt.COMMISSION

    cache = {}

    def trade(j, s, mode):
        key = (j, s, mode)
        if key in cache: return cache[key]
        res = None
        dec = b.index[j] + pd.Timedelta(minutes=3); i = idx.searchsorted(dec); a = A3[j]
        if i < len(idx) and day[i] == dec.normalize() and a > 0 and np.isfinite(iv[i]):
            e = last.get(day[i])
            if e is not None and e > i:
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
                    if mode == "C": stp = S0 - s * a; tmax = min(29, e - i)
                    else: stp = L3[j] if s > 0 else H3[j]; tmax = e - i
                    if s * (S0 - stp) > 0:
                        sg = slice(i, e + 1); adv = L[sg] if call else H[sg]
                        hit = np.flatnonzero((adv <= stp) if call else (adv >= stp))
                        if len(hit) and hit[0] <= tmax:
                            k = hit[0]; k_ex = i + k
                            S1 = (min(stp, O[k_ex]) if call else max(stp, O[k_ex])) if k > 0 else stp
                        else:
                            k_ex = i + tmax; S1 = C[k_ex]
                if k_ex is not None:
                    R = s * (S1 - S0) / a
                    step = opt.auto_strike_step(S0) if sym in SINGLE else 1.0
                    K = opt.atm_strike(S0, step, 0, call)
                    mi = float(opt.bs_price(S0, K, mleft[i], iv[i], call)); pi = mi + hs(mi)
                    mo = float(opt.bs_price(S1, K, max(mleft[k_ex] - 1, 0.5), iv[i], call)); po = max(mo - hs(mo), 0)
                    res = (R, 100 * (po - pi))
        cache[key] = res
        return res

    rows = []
    for dd, f in first3.items():
        if dd < pd.Timestamp(LO) or f < 1 or m3[f] != 570 or day3[f - 1] == dd: continue
        s = int(trend[f - 1])
        if s == 0: continue
        gap_ok = np.sign(O3[f] / C3[f - 1] - 1) == s
        for wname, nmax in WAITS.items():
            for ssname in ("no SuperSmoother", "SS slope agrees", "SS turn (bar or 1 before)"):
                j = f
                while j < len(b) and day3[j] == dd and j - f < nmax and m3[j] <= 630:
                    body_ok = (C3[j] < O3[j]) if s < 0 else (C3[j] > O3[j])
                    if ssname == "SS slope agrees": ss_ok = np.sign(sl[j]) == s
                    elif ssname == "SS turn (bar or 1 before)": ss_ok = (t_dn1[j] if s < 0 else t_up1[j])
                    else: ss_ok = True
                    if body_ok and ss_ok:
                        for mode in ("SATS", "C", "TD"):
                            o = trade(j, s, mode)
                            if o: rows.append((sym, dd, wname, ssname, mode, bool(gap_ok), j == f) + o)
                        break
                    j += 1
    return rows


allr = []
for sym in ["SPY", "QQQ", "IWM", "MU", "AMD"]:
    allr += run(sym); print(sym, "done", flush=True)
T = pd.DataFrame(allr, columns=["sym", "day", "wait", "ss", "exit", "gap_ok", "first", "R", "opt"])
T["year"] = pd.to_datetime(T["day"]).dt.year
T.to_csv(ROOT / "research" / f"open_color_{PERIOD}_trades.csv", index=False)


def agg(g):
    yr = g.groupby("year").R.mean()
    return pd.Series({"n": len(g), "win%": (g.R > 0).mean(), "avg win R": g.R[g.R > 0].mean(),
                      "avg loss R": g.R[g.R <= 0].mean(), "exp R": g.R.mean(), "option $": g.opt.mean(),
                      "yrs R>0": f"{int((yr > 0).sum())}/{len(yr)}", "syms R>0": int((g.groupby("sym").R.mean() > 0).sum()),
                      "exp R gap agrees": g.R[g.gap_ok].mean()})


pd.set_option("display.width", 260); pd.set_option("display.max_rows", 200)
fmt = {"n": "{:.0f}".format, "win%": "{:.1%}".format, "avg win R": "{:+.2f}".format, "avg loss R": "{:+.2f}".format,
       "exp R": "{:+.3f}".format, "option $": "{:+.2f}".format, "exp R gap agrees": "{:+.3f}".format}
for ex in ("SATS", "C", "TD"):
    S = T[T.exit == ex].groupby(["wait", "ss"]).apply(agg, include_groups=False)
    print(f"\n===== exit {ex}  ({'hold until SATS flips, else 15:55' if ex == 'SATS' else '1 ATR stop, 30 min' if ex == 'C' else 'stop = signal candle other extreme, hold to 15:55'})")
    print(S.to_string(formatters=fmt))
print(f"\nperiod: {PERIOD} {LO}..{HI}")
