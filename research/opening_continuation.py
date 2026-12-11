"""Opening continuation (Joyeb, 2026-11-05 — MU gap -5.4%, SATS already SHORT, first candle failed fill, -13% day).
One trade per symbol per day. Usage: python research/opening_continuation.py dev|holdout
Setup at the open (3m bars, regular session):
  gap      = today's 09:30 open / previous session's last close - 1
  carried  = SATS trend on the last 3m bar BEFORE today's open (what the chart shows at 09:30)
  first    = the 09:30-09:33 candle (high H1, low L1)
Signal: first later 3m bar (09:33 .. 10:30) that CLOSES below L1 (SELL) / above H1 (BUY); entry = next 1-min open.
Rules:
  ORB control      : any break of the first candle (first break wins), no other condition
  CONT g           : |gap| >= g, gap direction == carried SATS trend == break direction
  CONT g + failed  : ... and first candle moved AGAINST the gap (close vs open), i.e. a failed fill
  CONT g + SS      : ... and SuperSmoother 12/26 slope points the trade's way at the signal bar
Exits: C  = 1 ATR(3m) stop, hold 30 min, 15:55
       TD = 'trend day': stop at the first candle's OTHER extreme, hold to 15:55
R = move / ATR(14, 3m) at the signal bar. Options as other scripts (0DTE ETFs, weekly MU/AMD).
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


def run(sym):
    d_all = pd.read_csv(ROOT / "data" / "alpaca" / f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
    d_all = d_all[(d_all.index >= WARM) & (d_all.index < HI)]
    t = d_all.index.hour * 60 + d_all.index.minute
    d_all = d_all[(t >= 570) & (t < 960)]                       # regular session only
    b = resample(d_all, 3)
    r = sats._run(b, tf_minutes=3)
    trend = np.where(r["warm"], r["trend"], 0)
    A3 = atr(b).to_numpy()
    o_ = np.asarray(F.osc(b["close"], "ss", 12, 26), float); ss_slope = np.diff(o_, prepend=o_[0])
    O3, H3, L3, C3 = (b[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    day3 = b.index.normalize(); m3 = b.index.hour * 60 + b.index.minute
    d = d_all[d_all.index >= LO]
    O, H, L, C = (d[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    idx = d.index; day = idx.normalize(); tod = idx.hour * 60 + idx.minute
    iv = opt.realized_iv(d["close"]).reindex(idx).ffill().to_numpy(float)
    mleft = opt.minutes_left_array(idx, "weekly" if sym in SINGLE else "0dte")
    last = pd.Series(np.arange(len(idx)))[tod <= 955].groupby(day[tod <= 955]).max()

    def hs(mid):
        return (max(0.02, 0.015 * mid) if sym in SINGLE else opt.COSTS.get(sym, 0.015)) + opt.COMMISSION

    def trade(bar, s, stop_px=None):
        dec = b.index[bar] + pd.Timedelta(minutes=3); i = idx.searchsorted(dec); a = A3[bar]
        if i >= len(idx) or day[i] != dec.normalize() or not (a > 0) or not np.isfinite(iv[i]): return None
        e = last.get(day[i])
        if e is None or e <= i: return None
        S0 = O[i]; call = s > 0; sg = slice(i, e + 1)
        adv_px = L[sg] if call else H[sg]
        opn = O[sg]; m = e - i + 1
        if stop_px is None:                     # exit C
            stp = S0 - s * a; tmax = min(29, m - 1)
        else:                                   # trend-day exit
            stp = stop_px; tmax = m - 1
            if s * (S0 - stp) <= 0: return None  # already beyond the stop at entry
        hit = np.flatnonzero((adv_px <= stp) if call else (adv_px >= stp))
        if len(hit) and hit[0] <= tmax:
            k = hit[0]; S1 = (min(stp, opn[k]) if call else max(stp, opn[k])) if k > 0 else stp
        else:
            k = tmax; S1 = C[i + k]
        R = s * (S1 - S0) / a
        step = opt.auto_strike_step(S0) if sym in SINGLE else 1.0
        K = opt.atm_strike(S0, step, 0, call)
        mi = float(opt.bs_price(S0, K, mleft[i], iv[i], call)); pi = mi + hs(mi)
        mo = float(opt.bs_price(S1, K, max(mleft[i + k] - 1, 0.5), iv[i], call)); po = max(mo - hs(mo), 0)
        return R, 100 * (po - pi), k + 1

    rows = []
    days = pd.unique(day3[day3 >= pd.Timestamp(LO)])
    first_of_day = pd.Series(np.arange(len(b))).groupby(day3).min()
    for dd in days:
        f = first_of_day.get(dd)
        if f is None or f < 1 or m3[f] != 570 or day3[f - 1] == dd: continue
        prev_close = C3[f - 1]; gap = O3[f] / prev_close - 1
        carried = trend[f - 1]; H1, L1 = H3[f], L3[f]
        fill_dir = np.sign(C3[f] - O3[f])            # first candle direction
        j = f + 1; sig_bar = None; side = 0
        while j < len(b) and day3[j] == dd and m3[j] <= 630:
            if C3[j] < L1: sig_bar, side = j, -1; break
            if C3[j] > H1: sig_bar, side = j, 1; break
            j += 1
        if sig_bar is None: continue
        gdir = np.sign(gap)
        base = {"ORB control (any first-candle break)": True}
        for g in (0.0, 0.01, 0.02):
            cont = abs(gap) >= g and gdir == carried == side and side != 0
            base[f"CONT gap>={g:.0%}"] = cont
            base[f"CONT gap>={g:.0%} + failed fill"] = cont and fill_dir == -gdir
            base[f"CONT gap>={g:.0%} + SS slope"] = cont and np.sign(ss_slope[sig_bar]) == side
        oc = trade(sig_bar, side); otd = trade(sig_bar, side, stop_px=(H1 if side < 0 else L1))
        for name, ok in base.items():
            if not ok: continue
            if oc: rows.append((sym, dd, name, "C: 1 ATR stop, 30 min") + oc)
            if otd: rows.append((sym, dd, name, "TD: stop 1st-candle extreme, hold to 15:55") + otd)
    return rows


allr = []
for sym in ["SPY", "QQQ", "IWM", "MU", "AMD"]:
    allr += run(sym); print(sym, "done", flush=True)
T = pd.DataFrame(allr, columns=["sym", "day", "rule", "exit", "R", "opt", "minutes"])
T["year"] = pd.to_datetime(T["day"]).dt.year


def agg(g):
    yr = g.groupby("year").opt.mean()
    return pd.Series({"n": len(g), "win%": (g.R > 0).mean(), "avg win R": g.R[g.R > 0].mean(),
                      "avg loss R": g.R[g.R <= 0].mean(), "exp R": g.R.mean(), "big >=3R": (g.R >= 3).mean(),
                      "option $/trade": g.opt.mean(), "median opt $": g.opt.median(),
                      "syms opt>0": int((g.groupby("sym").opt.mean() > 0).sum()),
                      "years opt>0": f"{int((yr > 0).sum())}/{len(yr)}"})


S = T.groupby(["rule", "exit"]).apply(agg, include_groups=False)
pd.set_option("display.width", 260); pd.set_option("display.max_rows", 100)
print(S.to_string(formatters={"n": "{:.0f}".format, "win%": "{:.1%}".format, "avg win R": "{:+.2f}".format,
      "avg loss R": "{:+.2f}".format, "exp R": "{:+.3f}".format, "big >=3R": "{:.1%}".format,
      "option $/trade": "{:+.2f}".format, "median opt $": "{:+.2f}".format}))
print(f"period: {PERIOD} {LO}..{HI}")
S.to_csv(ROOT / "research" / f"opening_continuation_{PERIOD}.csv")
T.to_csv(ROOT / "research" / f"opening_continuation_{PERIOD}_trades.csv", index=False)
