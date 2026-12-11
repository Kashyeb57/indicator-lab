"""Joyeb's observation (2026-11-03): SATS BUY/SELL signals land where the Adaptive MACD slope crosses zero
(the yellow 'Slope Zero Cross' marks = MACD peaks/troughs).

Checks, 3m bars, DEV period 2019-2023 only (no holdout data touched):
 1. Timing: bars between each SATS flip and the nearest MACD slope zero cross (same direction:
    BUY <-> slope crosses UP = MACD trough, SELL <-> slope crosses DOWN = MACD peak). Lead or lag?
 2. Base rate: same measure for random bars, so we know how much is coincidence
    (slope crosses are frequent, so 'a cross nearby' can happen by chance).
 3. Does it help trading? Hit rate = 1.5 ATR target before 1 ATR stop within 10 bars (30 min),
    entry = next bar open, stop wins ties. Groups: SATS with/without a matching slope cross in the
    previous k bars, slope-cross entries alone, random entries.
Adaptive MACD settings from Joyeb's screenshot: 12/26/9 EMA, ATR 14, slope 0.5, strong curve 0.2,
inflection 0.065, RSI 14 / MA 9 / diff 6.5.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd

from lab.indicators import adaptive_macd, sats
from lab.odte import atr, resample

DATA = ROOT / "data" / "alpaca"
SYMS = ["SPY", "QQQ", "IWM", "MU", "AMD"]
MACD_P = dict(inflection_mult=0.065)
TGT, STOP, HOR = 1.5, 1.0, 10
rng = np.random.default_rng(7)


def hits(b, idx, side, A):
    """1 if target before stop within HOR bars after entering at next bar open."""
    o, h, l = b["open"].to_numpy(), b["high"].to_numpy(), b["low"].to_numpy()
    day = b.index.normalize()
    out = []
    for i, s, a in zip(idx, side, A):
        e = i + 1
        if e >= len(b) or day[e] != day[i] or not np.isfinite(a) or a <= 0:
            out.append(np.nan); continue
        px = o[e]; tg = px + s * TGT * a; st = px - s * STOP * a; res = 0
        for j in range(e, min(e + HOR, len(b))):
            if day[j] != day[i]:
                break
            if (s > 0 and l[j] <= st) or (s < 0 and h[j] >= st):
                res = 0; break
            if (s > 0 and h[j] >= tg) or (s < 0 and l[j] <= tg):
                res = 1; break
        out.append(res)
    return np.array(out, float)


def nearest(sig_idx, cross_idx):
    """signed distance (cross - signal) in bars to nearest cross; negative = cross came BEFORE the signal."""
    cross_idx = np.asarray(cross_idx)
    if not len(cross_idx):
        return np.full(len(sig_idx), np.nan)
    p = np.searchsorted(cross_idx, sig_idx)
    lo = cross_idx[np.clip(p - 1, 0, len(cross_idx) - 1)] - sig_idx
    hi = cross_idx[np.clip(p, 0, len(cross_idx) - 1)] - sig_idx
    return np.where(np.abs(lo) <= np.abs(hi), lo, hi)


rows, timing, base = [], [], []
for sym in SYMS:
    df1 = pd.read_csv(DATA / f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
    df1 = df1[(df1.index >= "2019-01-01") & (df1.index < "2024-01-01")]
    b = resample(df1, 3)
    r = sats._run(b, tf_minutes=3)
    m = adaptive_macd.compute_all(b, **MACD_P)
    A = atr(b).to_numpy()
    mins = b.index.hour * 60 + b.index.minute
    inwin = (mins >= 9 * 60 + 42) & (mins <= 15 * 60 + 22)   # decision (bar close) 09:45-15:25
    n = np.arange(len(b))
    flip = ((r["trend"] != r["trend"].shift(1)) & r["warm"]).to_numpy(); flip[0] = False
    side_all = r["trend"].to_numpy()
    slope = m["slope"].to_numpy()
    up_x = n[(slope > 0) & (np.roll(slope, 1) <= 0)]
    dn_x = n[(slope < 0) & (np.roll(slope, 1) >= 0)]
    si = n[flip & inwin]; ss = side_all[si]
    d = np.where(ss > 0, nearest(si, up_x), nearest(si, dn_x))
    timing.append(pd.DataFrame({"sym": sym, "dist": d, "side": ss}))
    # base rate: random in-window bars, random side
    ri = rng.choice(n[inwin & (n > 200)], size=len(si) * 5, replace=False); rs = rng.choice([-1, 1], len(ri))
    base.append(np.where(rs > 0, nearest(ri, up_x), nearest(ri, dn_x)))
    # trading groups
    for k in (1, 2, 3):
        had = (d <= 0) & (d >= -k)
        h = hits(b, si, ss, A[si])
        rows += [dict(sym=sym, group=f"SATS, slope cross in last {k} bars", n=int(had.sum()), hit=np.nanmean(h[had])),
                 dict(sym=sym, group=f"SATS, NO slope cross in last {k} bars", n=int((~had).sum()), hit=np.nanmean(h[~had]))]
    rows.append(dict(sym=sym, group="SATS all", n=len(si), hit=np.nanmean(hits(b, si, ss, A[si]))))
    xi = np.concatenate([up_x, dn_x]); xs = np.concatenate([np.ones(len(up_x)), -np.ones(len(dn_x))])
    ok = inwin[xi]; xi, xs = xi[ok], xs[ok]
    rows.append(dict(sym=sym, group="Slope zero cross alone (every MACD turn)", n=len(xi), hit=np.nanmean(hits(b, xi, xs, A[xi]))))
    big = (np.abs(m["curve"].to_numpy()[xi]) > 0.065 * m["atr"].to_numpy()[xi])
    rows.append(dict(sym=sym, group="Slope zero cross, |curve| > 0.065 ATR", n=int(big.sum()), hit=np.nanmean(hits(b, xi[big], xs[big], A[xi[big]]))))
    rows.append(dict(sym=sym, group="Random entries", n=len(ri), hit=np.nanmean(hits(b, ri, rs, A[ri]))))
    gap = np.diff(np.sort(xi)).mean()
    print(f"{sym}: {len(si)} SATS signals, {len(xi)} slope crosses in window (one every {gap:.1f} bars)")

T = pd.concat(timing); B = np.concatenate(base)
print("\n=== 1-2. TIMING: nearest SAME-direction MACD slope zero cross vs SATS signal (bars; - = cross came first)")
for k in (0, 1, 2, 3, 5):
    print(f"  within +/-{k} bars: SATS {np.mean(np.abs(T.dist) <= k):5.1%}   random bars {np.mean(np.abs(B) <= k):5.1%}")
print("  distribution for SATS (dist: share):")
vc = T.dist.clip(-8, 8).value_counts(normalize=True).sort_index()
print("   " + "  ".join(f"{int(i):+d}:{v:.0%}" for i, v in vc.items()))
print(f"  median lead of slope cross before SATS: {np.median(T.dist):+.1f} bars")

R = pd.DataFrame(rows)
g = R.groupby("group").apply(lambda x: pd.Series({"n": x.n.sum(), "hit": np.average(x.hit, weights=x.n)}))
print("\n=== 3. HIT RATE (1.5 ATR target before 1 ATR stop, 30 min) — break-even ~40%")
print(g.sort_values("hit", ascending=False).to_string(formatters={"hit": "{:.1%}".format, "n": "{:.0f}".format}))
R.to_csv(ROOT / "research" / "macd_slope_sats.csv", index=False)
