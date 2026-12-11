"""Verify pine/sats_supersmoother.pine against the local indicator 'sats_ehlers_b1' (Joyeb, 2026-11-04).
Re-implements the Pine additions BAR BY BAR exactly as written in Pine (nz(), bar_index < 2, ta.barssince)
and compares with the Python indicator on real Alpaca 3m data:
  1. SuperSmoother values (Pine function vs lab/filters.super_smoother)
  2. turn bars (yellow lines) — oscillator pane
  3. kept SATS signals (Pine confirmedBuy/Sell with window OFF) vs sats_ehlers_b1.markers()
  4. window ON: only bars closing 09:45-15:25 NY kept
  5. scalp exit engine (Pine 9.7 logic) on DEV 2019-2023 vs research numbers (hold 30m, 1 ATR stop)
"""
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd

from lab import filters as F
from lab.indicators import sats, sats_ehlers_b1
from lab.odte import atr, resample


def pine_ss(src, length):
    a1 = math.exp(-1.414 * math.pi / length); b1 = 2.0 * a1 * math.cos(1.414 * math.pi / length)
    c2, c3 = b1, -a1 * a1; c1 = 1.0 - c2 - c3
    out = np.full(len(src), np.nan)
    for i in range(len(src)):
        if i < 2:
            out[i] = src[i]
        else:
            p1 = out[i - 1] if not np.isnan(out[i - 1]) else src[i]
            p2 = out[i - 2] if not np.isnan(out[i - 2]) else src[i]
            out[i] = c1 * (src[i] + src[i - 1]) / 2.0 + c2 * p1 + c3 * p2
    return out


def pine_filter(b, fast=12, slow=26, before=1, window=False):
    c = b["close"].to_numpy(float)
    osc = pine_ss(c, fast) - pine_ss(c, slow)
    slope = np.r_[np.nan, np.diff(osc)]
    prev = np.r_[0.0, np.nan_to_num(slope[:-1], nan=0.0)]          # nz(ssSlope[1])
    up = (slope > 0) & (prev <= 0); dn = (slope < 0) & (prev >= 0)

    def barssince(x):
        out = np.full(len(x), 9999); last = None
        for i, v in enumerate(x):
            if v: last = i
            if last is not None: out[i] = i - last
        return out
    bu, bd = barssince(up), barssince(dn)
    close_t = b.index + pd.Timedelta(minutes=3)
    cm = close_t.hour * 60 + close_t.minute
    inwin = np.ones(len(b), bool) if not window else (cm >= 585) & (cm <= 925)
    return osc, up, dn, bu <= before, bd <= before, inwin


ok_all = True
for sym, lo, hi in [("MU", "2023-01-01", "2024-01-01"), ("SPY", "2021-01-01", "2022-01-01"),
                    ("QQQ", "2024-01-01", "2025-01-01"), ("AMD", "2019-06-01", "2020-06-01")]:
    d = pd.read_csv(ROOT / "data" / "alpaca" / f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
    b = resample(d[(d.index >= lo) & (d.index < hi)], 3)
    # 1. SuperSmoother values
    c = b["close"].to_numpy(float)
    dss = np.nanmax(np.abs(pine_ss(c, 12) - np.asarray(F.super_smoother(b["close"], 12))))
    # 2. turns
    osc, up, dn, okb, oks, inwin = pine_filter(b)
    o_py, up_py, dn_py = sats_ehlers_b1._base._turns(b)
    turns_same = (up[2:] == up_py.to_numpy()[2:]).all() and (dn[2:] == dn_py.to_numpy()[2:]).all()
    # 3. kept signals
    r, ev = sats._signals(b)
    pos = b.index.get_indexer(ev.index)
    t = ev["trend"].to_numpy()
    pine_keep = set(ev.index[np.where(t == 1, okb[pos], oks[pos])])
    local_keep = set(sats_ehlers_b1._base._kept_events(b, before=1).index)
    same = pine_keep == local_keep
    # 4. window ON
    _, _, _, okb2, oks2, inw2 = pine_filter(b, window=True)
    keep_w = set(ev.index[np.where(t == 1, okb2[pos], oks2[pos]) & inw2[pos]])
    ct = pd.DatetimeIndex(sorted(keep_w)) + pd.Timedelta(minutes=3)
    win_ok = keep_w <= pine_keep and ((ct.hour * 60 + ct.minute >= 585) & (ct.hour * 60 + ct.minute <= 925)).all()
    ok_all &= dss < 1e-9 and turns_same and same and win_ok
    print(f"{sym} {lo[:4]}: SS max diff {dss:.2e} | turns identical {turns_same} | SATS flips {len(ev)} | "
          f"kept Pine {len(pine_keep)} vs local {len(local_keep)} identical {same} | window ON kept {len(keep_w)} ok {win_ok}")

# 5. scalp exit engine exactly as Pine section 9.7 (window ON, 1 ATR stop, 10 bars, no target, EOD 15:55)
rows = []
for sym in ["SPY", "QQQ", "IWM", "MU", "AMD"]:
    d = pd.read_csv(ROOT / "data" / "alpaca" / f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
    b = resample(d[(d.index >= "2019-01-01") & (d.index < "2024-01-01")], 3)
    r, ev = sats._signals(b)
    _, _, _, okb, oks, inw = pine_filter(b, window=True)
    sig = np.zeros(len(b), int)
    pos = b.index.get_indexer(ev.index); t = ev["trend"].to_numpy()
    keep = np.where(t == 1, okb[pos], oks[pos]) & inw[pos]
    sig[pos[keep]] = t[keep]
    A = atr(b).to_numpy(); O, H, L, C = (b[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    trend = r["trend"].to_numpy()
    ct = b.index + pd.Timedelta(minutes=3); cm = ct.hour * 60 + ct.minute
    dir_ = 0; bar = entry = stop = risk = None
    for i in range(len(b)):
        exit_now, px, why = False, None, ""
        if dir_ != 0 and i > bar:
            stop_hit = L[i] <= stop if dir_ == 1 else H[i] >= stop
            if stop_hit: px, why = (min(O[i], stop) if dir_ == 1 else max(O[i], stop)), "stop"
            elif i - bar >= 10: px, why = C[i], "time"
            elif cm[i] >= 955: px, why = C[i], "eod"
            exit_now = why != ""
        if dir_ != 0 and not exit_now and sig[i] != 0 and i > bar:
            px, why, exit_now = C[i], "new", True
        if exit_now:
            rows.append((sym, dir_ * (px - entry) / risk, why)); dir_ = 0
        if sig[i] != 0 and cm[i] < 955 and A[i] > 0:
            dir_, bar, entry = sig[i], i, C[i]; risk = A[i]; stop = entry - dir_ * risk
T = pd.DataFrame(rows, columns=["sym", "R", "why"])
print(f"\nPine scalp engine, DEV 2019-2023 (window ON): trades {len(T)}, win {np.mean(T.R > 0):.1%}, "
      f"avg {T.R.mean():+.3f} R, exits: " + ", ".join(f"{k} {v:.0%}" for k, v in T.why.value_counts(normalize=True).items()))
print("research (same rule, hold 30m, entry next 1-min open): avg +0.035 R, win 37% -> should be close")
print("\nALL PARITY CHECKS PASSED" if ok_all else "\nPARITY PROBLEM - see above")
