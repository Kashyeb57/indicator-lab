"""Volume flow on HIGHER timeframes as a filter for 3m SATS + SuperSmoother (same bar or 1 before). DEV 2019-2023.
Joyeb 2026-11-04: '3 min volume can be different - try 15m, 30m, 1h, 4h, day; other things same'.
At each 3m signal we use ONLY the last COMPLETED higher-timeframe bar (no look-ahead):
  VW-MACD up  : VWMA(12) - VWMA(26) on that timeframe is rising (falling for SELL)
  CMF > 0     : Chaikin money flow (20) on the signal's side
  OBV trend   : OBV above its EMA(20) (below for SELL)
Regular session 09:30-16:00 bars only. Exit/option model identical to research/volume_flow.py.
Usage: python research/volume_htf.py dev|holdout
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
WARM = "2018-10-01" if PERIOD == "dev" else "2023-10-01"     # history for daily windows (features only)
TFS = {"15m": "15min", "30m": "30min", "1h": "60min", "4h": "240min", "1d": "1D"}


def htf_bars(rth, rule):
    agg = {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}
    if rule == "1D":
        b = rth.groupby(rth.index.normalize()).agg(agg)
        close_time = b.index + pd.Timedelta(hours=16)
    else:
        b = rth.resample(rule, origin="start_day", offset="9h30min", label="left", closed="left").agg(agg).dropna()
        mins = int(rule.replace("min", ""))
        end = b.index + pd.Timedelta(minutes=mins)
        cap = b.index.normalize() + pd.Timedelta(hours=16)
        close_time = end.where(end <= cap, cap)
    return b, pd.DatetimeIndex(close_time)


def flow_features(b):
    c, h, l, v = b["close"], b["high"], b["low"], b["volume"].astype(float)
    vwma = lambda n: (c * v).rolling(n, min_periods=n).sum() / v.rolling(n, min_periods=n).sum()
    vw = vwma(12) - vwma(26)
    clv = (((c - l) - (h - c)) / (h - l).replace(0, np.nan)).fillna(0)
    cmf = (clv * v).rolling(20, min_periods=20).sum() / v.rolling(20, min_periods=20).sum()
    obv = (np.sign(c.diff()).fillna(0) * v).cumsum()
    return pd.DataFrame({"vw_slope": vw.diff(), "cmf": cmf, "obv_gap": obv - obv.ewm(span=20, adjust=False).mean()})


def run(sym):
    d_all = pd.read_csv(ROOT / "data" / "alpaca" / f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
    d_all = d_all[(d_all.index >= WARM) & (d_all.index < HI)]
    t = d_all.index.hour * 60 + d_all.index.minute
    rth = d_all[(t >= 570) & (t < 960)]
    d = d_all[d_all.index >= LO]
    b = resample(d, 3); r = sats._run(b, tf_minutes=3)
    A3 = atr(b).to_numpy(); n = np.arange(len(b))
    flip = ((r["trend"] != r["trend"].shift(1)) & r["warm"]).to_numpy().copy(); flip[:300] = False
    m3 = b.index.hour * 60 + b.index.minute
    si = n[flip & (m3 >= 9 * 60 + 42) & (m3 <= 15 * 60 + 22)]; s = r["trend"].to_numpy()[si].astype(int)
    o = np.asarray(F.osc(b["close"], "ss", 12, 26), float); sl = np.diff(o, prepend=o[0])
    up = (sl > 0) & (np.roll(sl, 1) <= 0); dn = (sl < 0) & (np.roll(sl, 1) >= 0)
    up, dn = up | np.roll(up, 1), dn | np.roll(dn, 1)
    ss_b1 = np.where(s > 0, up[si], dn[si])
    dec = b.index[si] + pd.Timedelta(minutes=3)
    conf = {}
    for tf, rule in TFS.items():
        hb, ct = htf_bars(rth, rule)
        f = flow_features(hb); f.index = ct
        f = f[~f.index.duplicated(keep="last")].sort_index()
        a = f.reindex(dec, method="ffill")                       # last bar with close_time <= decision time
        conf[f"{tf} VW-MACD rising"] = (s * a["vw_slope"].to_numpy()) > 0
        conf[f"{tf} CMF > 0"] = (s * a["cmf"].to_numpy()) > 0
        conf[f"{tf} OBV trend"] = (s * a["obv_gap"].to_numpy()) > 0
    # outcomes (same as volume_flow.py)
    O, H, L, C = (d[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    idx = d.index; day = idx.normalize(); tod = idx.hour * 60 + idx.minute
    iv = opt.realized_iv(d["close"]).reindex(idx).ffill().to_numpy(float)
    mleft = opt.minutes_left_array(idx, "weekly" if sym in SINGLE else "0dte")
    ei = idx.searchsorted(dec)
    last = pd.Series(np.arange(len(idx)))[tod <= 15 * 60 + 55].groupby(day[tod <= 15 * 60 + 55]).max()

    def hs(mid):
        return (max(0.02, 0.015 * mid) if sym in SINGLE else opt.COSTS.get(sym, 0.015)) + opt.COMMISSION

    out = np.full((len(si), 4), np.nan)
    for k_, (i, sd_, a_) in enumerate(zip(ei, s, A3[si])):
        if i >= len(idx) or day[i] != dec[k_].normalize() or not (a_ > 0) or not np.isfinite(iv[i]):
            continue
        e = last.get(day[i])
        if e is None or e <= i: continue
        S0 = O[i]; call = sd_ > 0; sg = slice(i, e + 1)
        fav = (H[sg] - S0) / a_ if call else (S0 - L[sg]) / a_
        adv = (L[sg] - S0) / a_ if call else (S0 - H[sg]) / a_
        opn = sd_ * (O[sg] - S0) / a_; cls = sd_ * (C[sg] - S0) / a_; m = len(fav)
        ks = np.flatnonzero(adv <= -1); ks = ks[0] if len(ks) else 10 ** 6
        kt = np.flatnonzero(fav >= 1.5); kt = kt[0] if len(kt) else 10 ** 6
        tA = min(29, m - 1); hit = float(kt < ks and kt <= tA)
        if ks <= min(kt, tA): RA = min(-1.0, opn[ks]) if ks > 0 else -1.0
        elif kt <= tA: RA = max(1.5, opn[kt]) if kt > 0 else 1.5
        else: RA = cls[tA]
        if ks <= tA: kC, RC = ks, (min(-1.0, opn[ks]) if ks > 0 else -1.0)
        else: kC, RC = tA, cls[tA]
        step = opt.auto_strike_step(S0) if sym in SINGLE else 1.0
        K = opt.atm_strike(S0, step, 0, call)
        mi = float(opt.bs_price(S0, K, mleft[i], iv[i], call)); pi = mi + hs(mi)
        mo = float(opt.bs_price(S0 + sd_ * RC * a_, K, max(mleft[i + kC] - 1, 0.5), iv[i], call)); po = max(mo - hs(mo), 0)
        out[k_] = (hit, RA, RC, 100 * (po - pi))
    masks = {"all SATS": np.ones(len(si), bool), "SATS + SS b1 [current]": ss_b1}
    for k_, v in conf.items():
        masks[f"SS b1 + {k_}"] = ss_b1 & v
    return out, masks, np.full(len(si), sym)


R, M, S = [], {}, []
for sym in ["SPY", "QQQ", "IWM", "MU", "AMD"]:
    o, m, sy = run(sym); R.append(o); S.append(sy)
    for k, v in m.items(): M.setdefault(k, []).append(v)
    print(sym, "done", flush=True)
X = np.concatenate(R); S = np.concatenate(S); ok = ~np.isnan(X[:, 0])
base = np.concatenate(M["SATS + SS b1 [current]"]) & ok
rows = []
for name, parts in M.items():
    k = np.concatenate(parts) & ok; RC = X[k, 2]
    rows.append({"rule": name, "n": k.sum(), "kept": k.sum() / ok.sum(), "hit": X[k, 0].mean(),
                 "exp R A": X[k, 1].mean(), "exp R C": RC.mean(), "avg win R": RC[RC > 0].mean(),
                 "option $/trade": X[k, 3].mean(),
                 "syms better than SS b1": int(sum(X[k & (S == s), 3].mean() > X[base & (S == s), 3].mean()
                                                   for s in set(S)))})
T = pd.DataFrame(rows)
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 100)
print("\nbreak-even ~40% hit; random 34.2%")
print(T.to_string(index=False, formatters={"n": "{:.0f}".format, "kept": "{:.1%}".format, "hit": "{:.1%}".format,
      "exp R A": "{:+.3f}".format, "exp R C": "{:+.3f}".format, "avg win R": "{:+.2f}".format,
      "option $/trade": "{:+.2f}".format}))
print(f"period: {PERIOD} {LO}..{HI}")
T.to_csv(ROOT / "research" / f"volume_htf_{PERIOD}.csv", index=False)
