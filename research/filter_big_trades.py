"""Does the slope filter throw away the BIG SATS trades? (Joyeb, 2026-11-04, screenshot: missed big SELL)
3m, DEV 2019-2023. For each rule: share of ALL SATS signals kept vs share of BIG trades kept.
BIG trade = price reaches 3 ATR in the signal direction within 30 min before the 1 ATR stop.
A filter only helps if it keeps big trades MORE often than it keeps signals overall (and drops losers more).
Rules (for EMA MACD 12/26 and SuperSmoother 12/26):
  same bar     : oscillator slope turned the same way on the signal bar
  within 2     : ... on the signal bar or the 2 bars before
  slope agrees : oscillator is moving the signal's way on the signal bar (slope > 0 for BUY), turned any time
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

STOP, HOR = 1.0, 10


def outcome(b, idx, side, A):
    """(hit 1.5R before stop, hit 3R before stop) within HOR bars, entry next bar open."""
    o, h, l = b["open"].to_numpy(), b["high"].to_numpy(), b["low"].to_numpy()
    day = b.index.normalize(); res = []
    for i, s, a in zip(idx, side, A):
        e = i + 1
        if e >= len(b) or day[e] != day[i] or not np.isfinite(a) or a <= 0:
            res.append((np.nan, np.nan)); continue
        px = o[e]; st = px - s * STOP * a; best = 0.0
        for j in range(e, min(e + HOR, len(b))):
            if day[j] != day[i]: break
            if (s > 0 and l[j] <= st) or (s < 0 and h[j] >= st): break
            best = max(best, (h[j] - px) / a if s > 0 else (px - l[j]) / a)
        res.append((float(best >= 1.5), float(best >= 3.0)))
    return np.array(res)


OSC = {"EMA MACD 12/26": lambda c: F.osc(c, "ema", 12, 26), "SuperSmoother 12/26": lambda c: F.osc(c, "ss", 12, 26)}
acc = {(o, r): [] for o in OSC for r in ("same bar", "within 2", "slope agrees")}
allres = []
for sym in ["SPY", "QQQ", "IWM", "MU", "AMD"]:
    d = pd.read_csv(ROOT / "data" / "alpaca" / f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
    b = resample(d[(d.index >= "2019-01-01") & (d.index < "2024-01-01")], 3)
    r = sats._run(b, tf_minutes=3)
    A = atr(b).to_numpy(); n = np.arange(len(b))
    mins = b.index.hour * 60 + b.index.minute
    inwin = (mins >= 9 * 60 + 42) & (mins <= 15 * 60 + 22)
    flip = ((r["trend"] != r["trend"].shift(1)) & r["warm"]).to_numpy().copy(); flip[:300] = False
    si = n[flip & inwin]; ss = r["trend"].to_numpy()[si].astype(int)
    res = outcome(b, si, ss, A[si]); allres.append(res)
    for oname, fn in OSC.items():
        o = np.asarray(fn(b["close"]), float)
        sl = pd.Series(np.diff(o, prepend=o[0]))
        up = ((sl > 0) & (sl.shift(1) <= 0)); dn = ((sl < 0) & (sl.shift(1) >= 0))
        up2 = up.astype(float).rolling(3, min_periods=1).max().to_numpy() > 0
        dn2 = dn.astype(float).rolling(3, min_periods=1).max().to_numpy() > 0
        slv = sl.to_numpy()
        rules = {"same bar": np.where(ss > 0, up.to_numpy()[si], dn.to_numpy()[si]),
                 "within 2": np.where(ss > 0, up2[si], dn2[si]),
                 "slope agrees": np.where(ss > 0, slv[si] > 0, slv[si] < 0)}
        for rn, keep in rules.items():
            acc[(oname, rn)].append(np.column_stack([keep.astype(float), res]))
    print(sym, "done", flush=True)

R0 = np.concatenate(allres)
ok = ~np.isnan(R0[:, 0])
print(f"\nAll SATS signals: n={ok.sum()}  hit(1.5R) {np.nanmean(R0[:, 0]):.1%}  BIG(3R) {np.nanmean(R0[:, 1]):.1%} of signals")
rows = []
for (o, rn), parts in acc.items():
    X = np.concatenate(parts); X = X[~np.isnan(X[:, 1])]
    keep = X[:, 0] > 0; big = X[:, 2] > 0; win = X[:, 1] > 0
    rows.append({"oscillator": o, "rule": rn, "kept": keep.mean(), "big kept": keep[big].mean(),
                 "losers kept": keep[~win].mean(), "hit kept": X[keep, 1].mean(), "hit dropped": X[~keep, 1].mean(),
                 "BIG% kept": X[keep, 2].mean(), "BIG% dropped": X[~keep, 2].mean()})
T = pd.DataFrame(rows)
pd.set_option("display.width", 250)
print(T.to_string(index=False, formatters={c: "{:.1%}".format for c in T.columns if c not in ("oscillator", "rule")}))
T.to_csv(ROOT / "research" / "filter_big_trades.csv", index=False)
