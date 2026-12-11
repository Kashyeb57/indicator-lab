"""Audio-style (Ehlers) filters vs the EMA MACD as the SATS same-bar filter. 3m, DEV 2019-2023 only.
For each oscillator: turn = its slope crosses zero (like the yellow MACD lines).
  lead  : median bars between the same-direction turn nearest a SATS flip and the flip (- = turn came first)
  same  : share of SATS flips with a same-direction turn on the same bar (= share kept by the filter)
  kept / dropped : hit rate of SATS signals kept / dropped by the same-bar rule
  turns alone    : hit rate entering on every turn of the oscillator, no SATS
Hit = 1.5 ATR target before 1 ATR stop within 30 min, entry next bar open. Random 34.2%, break-even ~40%.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd

from lab import filters as F
from lab.indicators import sats
from lab.odte import atr, resample

TGT, STOP, HOR = 1.5, 1.0, 10
VARIANTS = {
    "EMA MACD 12/26 (current)": lambda c: F.osc(c, "ema", 12, 26),
    "SuperSmoother 12/26": lambda c: F.osc(c, "ss", 12, 26),
    "Butterworth-2 12/26": lambda c: F.osc(c, "bw2", 12, 26),
    "Butterworth-3 12/26": lambda c: F.osc(c, "bw3", 12, 26),
    "SuperSmoother 6/13 (faster)": lambda c: F.osc(c, "ss", 6, 13),
    "Bandpass 20 bars (1h cycle)": lambda c: F.bandpass(c, 20, 0.3),
    "Bandpass 10 bars (30m cycle)": lambda c: F.bandpass(c, 10, 0.3),
    "SuperSmoother(10) price": lambda c: F.super_smoother(c, 10),
}


def hits(b, idx, side, A):
    o, h, l = b["open"].to_numpy(), b["high"].to_numpy(), b["low"].to_numpy()
    day = b.index.normalize(); out = []
    for i, s, a in zip(idx, side, A):
        e = i + 1
        if e >= len(b) or day[e] != day[i] or not np.isfinite(a) or a <= 0:
            out.append(np.nan); continue
        px = o[e]; tg = px + s * TGT * a; st = px - s * STOP * a; res = 0
        for j in range(e, min(e + HOR, len(b))):
            if day[j] != day[i]: break
            if (s > 0 and l[j] <= st) or (s < 0 and h[j] >= st): res = 0; break
            if (s > 0 and h[j] >= tg) or (s < 0 and l[j] <= tg): res = 1; break
        out.append(res)
    return np.array(out, float)


def nearest(sig, cross):
    if not len(cross):
        return np.full(len(sig), np.nan)
    p = np.searchsorted(cross, sig)
    lo = cross[np.clip(p - 1, 0, len(cross) - 1)] - sig
    hi = cross[np.clip(p, 0, len(cross) - 1)] - sig
    return np.where(np.abs(lo) <= np.abs(hi), lo, hi)


acc = {k: {"dist": [], "kept": [], "drop": [], "turn": []} for k in VARIANTS}
for sym in ["SPY", "QQQ", "IWM", "MU", "AMD"]:
    d = pd.read_csv(ROOT / "data" / "alpaca" / f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
    b = resample(d[(d.index >= "2019-01-01") & (d.index < "2024-01-01")], 3)
    r = sats._run(b, tf_minutes=3)
    A = atr(b).to_numpy(); n = np.arange(len(b))
    mins = b.index.hour * 60 + b.index.minute
    inwin = (mins >= 9 * 60 + 42) & (mins <= 15 * 60 + 22)
    flip = ((r["trend"] != r["trend"].shift(1)) & r["warm"]).to_numpy().copy(); flip[0] = False
    flip[:300] = False
    si = n[flip & inwin]; ss = r["trend"].to_numpy()[si].astype(int)
    hs = hits(b, si, ss, A[si])
    for name, fn in VARIANTS.items():
        o = np.asarray(fn(b["close"]), float)
        sl = np.diff(o, prepend=o[0])
        up = (sl > 0) & (np.roll(sl, 1) <= 0); dn = (sl < 0) & (np.roll(sl, 1) >= 0)
        up[:300] = dn[:300] = False
        ux, dx = n[up], n[dn]
        dist = np.where(ss > 0, nearest(si, ux), nearest(si, dx))
        same = dist == 0
        acc[name]["dist"].append(dist); acc[name]["kept"].append(hs[same]); acc[name]["drop"].append(hs[~same])
        ti = np.concatenate([ux, dx]); ts = np.concatenate([np.ones(len(ux), int), -np.ones(len(dx), int)])
        ok = inwin[ti]; ti, ts = ti[ok], ts[ok]
        pick = np.random.default_rng(1).choice(len(ti), size=min(len(ti), 15000), replace=False)
        acc[name]["turn"].append(hits(b, ti[pick], ts[pick], A[ti[pick]]))
    print(sym, "done", flush=True)

rows = []
for name, a in acc.items():
    dist = np.concatenate(a["dist"]); kept = np.concatenate(a["kept"]); drop = np.concatenate(a["drop"])
    turn = np.concatenate(a["turn"])
    rows.append({"filter": name, "lead_bars": np.median(dist), "turn_before_SATS": np.mean(dist < 0),
                 "same_bar(kept)": np.mean(dist == 0), "hit_kept": np.nanmean(kept), "hit_dropped": np.nanmean(drop),
                 "hit_turns_alone": np.nanmean(turn)})
R = pd.DataFrame(rows)
pd.set_option("display.width", 200)
print(R.to_string(index=False, formatters={c: "{:.1%}".format for c in R.columns if c not in ("filter", "lead_bars")}))
R.to_csv(ROOT / "research" / "ehlers_filters.csv", index=False)
