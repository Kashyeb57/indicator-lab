"""Joyeb 2026-11-05: start the SATS BUY/SELL from the start of the day?
 (1) FRESH  : a new line each day -> the first move of the day sets the direction = first 3m candle direction
 (2) CONT   : keep yesterday's SATS line, print a continuation BUY/SELL at the open in the carried SATS direction
 (2g)       : CONT + the gap points the same way;  (2g2): ... gap >= 2%
Entry: 1-min open at 09:33 (close of the first 3m candle). One trade per symbol per day.
Exits: SATS  = hold until the 3m SATS trend flips against the trade (exit next 1-min open), else 15:55
       TD    = stop at the first candle's other extreme, hold to 15:55
Usage: python research/open_line.py dev|holdout   (holdout = descriptive only: the opening family's holdout is used)
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd

from lab import options as opt
from lab.indicators import sats
from lab.odte import atr, resample

SINGLE = {"MU", "AMD"}
PERIOD = sys.argv[1] if len(sys.argv) > 1 else "dev"
LO, HI = ("2019-01-01", "2024-01-01") if PERIOD == "dev" else ("2024-01-01", "2100-01-01")
WARM = "2018-11-01" if PERIOD == "dev" else "2023-11-01"


def run(sym):
    d_all = pd.read_csv(ROOT / "data" / "alpaca" / f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
    d_all = d_all[(d_all.index >= WARM) & (d_all.index < HI)]
    t = d_all.index.hour * 60 + d_all.index.minute
    d_all = d_all[(t >= 570) & (t < 960)]
    b = resample(d_all, 3); r = sats._run(b, tf_minutes=3)
    trend = np.where(r["warm"], r["trend"], 0).astype(int); A3 = atr(b).to_numpy()
    O3, H3, L3, C3 = (b[k].to_numpy(float) for k in ("open", "high", "low", "close"))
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

    def trade(f, s, mode):
        dec = b.index[f] + pd.Timedelta(minutes=3); i = idx.searchsorted(dec); a = A3[f]
        if i >= len(idx) or day[i] != dec.normalize() or not (a > 0) or not np.isfinite(iv[i]): return None
        e = last.get(day[i])
        if e is None or e <= i: return None
        S0 = O[i]; call = s > 0
        if mode == "SATS":
            j = f + 1; k_ex = None
            while j < len(b) and day3[j] == day3[f]:
                if trend[j] != s:
                    k_ex = idx.searchsorted(b.index[j] + pd.Timedelta(minutes=3)); break
                j += 1
            if k_ex is None or k_ex > e: k_ex, S1 = e, C[e]
            else: S1 = O[k_ex]
        else:
            stp = L3[f] if s > 0 else H3[f]
            if s * (S0 - stp) <= 0: return None
            sg = slice(i, e + 1); adv = L[sg] if call else H[sg]
            hit = np.flatnonzero((adv <= stp) if call else (adv >= stp))
            if len(hit):
                k = hit[0]; k_ex = i + k; S1 = (min(stp, O[k_ex]) if call else max(stp, O[k_ex])) if k > 0 else stp
            else:
                k_ex, S1 = e, C[e]
        R = s * (S1 - S0) / a
        step = opt.auto_strike_step(S0) if sym in SINGLE else 1.0
        K = opt.atm_strike(S0, step, 0, call)
        mi = float(opt.bs_price(S0, K, mleft[i], iv[i], call)); pi = mi + hs(mi)
        mo = float(opt.bs_price(S1, K, max(mleft[k_ex] - 1, 0.5), iv[i], call)); po = max(mo - hs(mo), 0)
        return R, 100 * (po - pi), k_ex - i + 1

    rows = []
    for dd, f in first3.items():
        if dd < pd.Timestamp(LO) or f < 1 or m3[f] != 570 or day3[f - 1] == dd: continue
        gap = O3[f] / C3[f - 1] - 1; carried = trend[f - 1]; first_dir = int(np.sign(C3[f] - O3[f]))
        rules = {"(1) FRESH: first-candle direction": first_dir,
                 "(2) CONT: carried SATS direction": carried,
                 "(2g) CONT + gap agrees": carried if np.sign(gap) == carried else 0,
                 "(2g2) CONT + gap agrees, gap >= 2%": carried if np.sign(gap) == carried and abs(gap) >= 0.02 else 0}
        for name, s in rules.items():
            if s == 0: continue
            for mode in ("SATS", "TD"):
                o = trade(f, s, mode)
                if o: rows.append((sym, dd, name, "exit when SATS flips (else 15:55)" if mode == "SATS" else "TD: stop 1st-candle extreme, 15:55") + o)
    return rows


allr = []
for sym in ["SPY", "QQQ", "IWM", "MU", "AMD"]:
    allr += run(sym); print(sym, "done", flush=True)
T = pd.DataFrame(allr, columns=["sym", "day", "rule", "exit", "R", "opt", "minutes"])
T["year"] = pd.to_datetime(T["day"]).dt.year


def agg(g):
    yr = g.groupby("year").R.mean()
    return pd.Series({"n": len(g), "win%": (g.R > 0).mean(), "avg win R": g.R[g.R > 0].mean(),
                      "avg loss R": g.R[g.R <= 0].mean(), "exp R": g.R.mean(), "avg min": g.minutes.mean(),
                      "option $/trade": g.opt.mean(), "years expR>0": f"{int((yr > 0).sum())}/{len(yr)}",
                      "syms expR>0": int((g.groupby("sym").R.mean() > 0).sum())})


S = T.groupby(["rule", "exit"]).apply(agg, include_groups=False)
pd.set_option("display.width", 250)
print(S.to_string(formatters={"n": "{:.0f}".format, "win%": "{:.1%}".format, "avg win R": "{:+.2f}".format,
      "avg loss R": "{:+.2f}".format, "exp R": "{:+.3f}".format, "avg min": "{:.0f}".format,
      "option $/trade": "{:+.2f}".format}))
print(f"period: {PERIOD} {LO}..{HI}")
S.to_csv(ROOT / "research" / f"open_line_{PERIOD}.csv")
