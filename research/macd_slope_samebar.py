"""Win rate of the 'same bar only' rule (sats_macd, SLOPE_LOOKBACK=0), DEV 2019-2023, 3m."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd

from lab.indicators import adaptive_macd, sats
from lab.odte import atr, resample

TGT, STOP, HOR = 1.5, 1.0, 10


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


kept, dropped = [], []
for sym in ["SPY", "QQQ", "IWM", "MU", "AMD"]:
    d = pd.read_csv(ROOT / "data" / "alpaca" / f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
    b = resample(d[(d.index >= "2019-01-01") & (d.index < "2024-01-01")], 3)
    r = sats._run(b, tf_minutes=3)
    sl = adaptive_macd.compute_all(b, inflection_mult=0.065)["slope"].to_numpy()
    A = atr(b).to_numpy(); n = np.arange(len(b))
    mins = b.index.hour * 60 + b.index.minute
    inwin = (mins >= 9 * 60 + 42) & (mins <= 15 * 60 + 22)
    flip = ((r["trend"] != r["trend"].shift(1)) & r["warm"]).to_numpy().copy(); flip[0] = False
    si = n[flip & inwin]; ss = r["trend"].to_numpy()[si]
    prev = np.roll(sl, 1)
    same = np.where(ss > 0, (sl[si] > 0) & (prev[si] <= 0), (sl[si] < 0) & (prev[si] >= 0))
    h = hits(b, si, ss, A[si])
    kept.append(h[same]); dropped.append(h[~same])
    print(sym, f"kept {same.mean():.0%}  hit kept {np.nanmean(h[same]):.1%}  dropped {np.nanmean(h[~same]):.1%}")
k, dr = np.concatenate(kept), np.concatenate(dropped)
print(f"ALL: kept n={len(k)} hit {np.nanmean(k):.1%} | dropped n={len(dr)} hit {np.nanmean(dr):.1%} | random was 34.2%, break-even ~40%")
