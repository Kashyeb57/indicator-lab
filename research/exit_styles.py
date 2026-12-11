"""Win SIZE matters, not just win rate (Joyeb, 2026-11-04). Which exit lets SATS capture the big moves?
DEV 2019-2023 only. Signals: SATS 3m flips (decision 09:45-15:25), entry at the next 1-minute open.
Filters: none | EMA MACD same bar | SuperSmoother same bar | EMA MACD slope agrees.
Exits (all: initial stop 1 ATR(3m), hard exit 15:55, stop checked first each minute, gaps fill at open):
  A  target 1.5 ATR, max 30 min          (what we tested so far)
  B  target 3 ATR, max 60 min
  C  no target, hold 30 min
  D  no target, hold 60 min
  E  trailing stop 1 ATR behind the best price, max 120 min
  F  breakeven after +1 ATR, then trail 1.5 ATR, max 120 min
  G  hold until the opposite SATS flip (SATS' own exit), with the 1 ATR stop
Results in R (1R = 1 ATR = the stop) on the underlying, and as options with the lab's cost model:
SPY/QQQ/IWM 0DTE ATM ($1 strikes), MU/AMD weekly ATM (auto strikes, 1.5% half-spread), IV = 1.15x realized,
+$0.65/contract commission. Each signal is evaluated on its own (overlapping trades allowed).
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

EXITS = ["A tgt1.5/30m", "B tgt3/60m", "C hold30m", "D hold60m", "E trail1/120m", "F BE+trail1.5/120m", "G opposite flip"]
SINGLE = {"MU", "AMD"}


def run_sym(sym):
    d = pd.read_csv(ROOT / "data" / "alpaca" / f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
    d = d[(d.index >= "2019-01-01") & (d.index < "2024-01-01")]
    b = resample(d, 3)
    r = sats._run(b, tf_minutes=3)
    A3 = atr(b).to_numpy(); n = np.arange(len(b))
    flip = ((r["trend"] != r["trend"].shift(1)) & r["warm"]).to_numpy().copy(); flip[:300] = False
    trend = r["trend"].to_numpy()
    dec_all = b.index[flip] + pd.Timedelta(minutes=3)          # every flip's decision time (for exit G)
    mins3 = b.index.hour * 60 + b.index.minute
    inwin = (mins3 >= 9 * 60 + 42) & (mins3 <= 15 * 60 + 22)
    si = n[flip & inwin]; ss = trend[si].astype(int)
    # filters
    keep = {"none": np.ones(len(si), bool)}
    for oname, kind in (("EMA MACD same bar", "ema"), ("SuperSmoother same bar", "ss")):
        o = np.asarray(F.osc(b["close"], kind, 12, 26), float); sl = np.diff(o, prepend=o[0])
        up = (sl > 0) & (np.roll(sl, 1) <= 0); dn = (sl < 0) & (np.roll(sl, 1) >= 0)
        keep[oname] = np.where(ss > 0, up[si], dn[si])
        if kind == "ema":
            keep["EMA MACD slope agrees"] = np.where(ss > 0, sl[si] > 0, sl[si] < 0)
    # 1-minute arrays
    O, H, L, C = (d[c].to_numpy(float) for c in ("open", "high", "low", "close"))
    idx = d.index; day = idx.normalize(); tod = idx.hour * 60 + idx.minute
    iv = opt.realized_iv(d["close"]).reindex(idx).ffill().to_numpy(float)
    expiry = "weekly" if sym in SINGLE else "0dte"
    mleft = opt.minutes_left_array(idx, expiry)
    dec = b.index[si] + pd.Timedelta(minutes=3)
    ei = idx.searchsorted(dec)
    flip_i = np.sort(idx.searchsorted(dec_all))
    # last bar of each day at or before 15:55
    day_end = {}
    for k in np.where((tod <= 15 * 60 + 55))[0]:
        day_end[day[k]] = k

    def hs(mid):
        if sym in SINGLE:
            return max(0.02, 0.015 * mid) + opt.COMMISSION
        return opt.COSTS.get(sym, 0.015) + opt.COMMISSION

    rows = []
    for t, (i, s, a) in enumerate(zip(ei, ss, A3[si])):
        if i >= len(idx) or day[i] != dec[t].normalize() or not np.isfinite(a) or a <= 0 or not np.isfinite(iv[i]):
            continue
        e = day_end.get(day[i])
        if e is None or e <= i:
            continue
        S0 = O[i]; call = s > 0
        seg = slice(i, e + 1)
        fav = (H[seg] - S0) / a if call else (S0 - L[seg]) / a          # best move our way this minute (ATR)
        adv = (L[seg] - S0) / a if call else (S0 - H[seg]) / a          # worst move against
        opn = s * (O[seg] - S0) / a; cls = s * (C[seg] - S0) / a
        m = len(fav)
        cm_prev = np.concatenate([[0.0], np.maximum.accumulate(fav)[:-1]])
        nxt = np.searchsorted(flip_i, i, side="right")
        g_k = (flip_i[nxt] - i) if nxt < len(flip_i) else m + 5

        def first(mask):
            w = np.flatnonzero(mask)
            return w[0] if len(w) else m + 10

        res = {}
        for name in EXITS:
            stop_lvl = np.full(m, -1.0); tgt = None; tmax = m - 1
            if name.startswith("A"): tgt, tmax = 1.5, 29
            elif name.startswith("B"): tgt, tmax = 3.0, 59
            elif name.startswith("C"): tmax = 29
            elif name.startswith("D"): tmax = 59
            elif name.startswith("E"): stop_lvl = np.maximum(-1.0, cm_prev - 1.0); tmax = 119
            elif name.startswith("F"): stop_lvl = np.where(cm_prev >= 1.0, np.maximum(0.0, cm_prev - 1.5), -1.0); tmax = 119
            elif name.startswith("G"): tmax = min(g_k, m - 1)
            tmax = min(tmax, m - 1)
            ks = first(adv <= stop_lvl); kt = first(fav >= tgt) if tgt is not None else m + 10
            if name.startswith("G") and g_k <= m - 1 and ks >= g_k:     # opposite flip: exit at that minute's open
                k, R = g_k, opn[g_k]
            elif ks <= min(kt, tmax):
                k = ks; R = min(stop_lvl[k], opn[k]) if k > 0 else stop_lvl[k]
            elif kt <= tmax:
                k = kt; R = max(tgt, opn[k]) if k > 0 else tgt
            else:
                k = tmax; R = cls[k]
            S1 = S0 + s * R * a; j = i + k
            step = opt.auto_strike_step(S0) if sym in SINGLE else 1.0
            K = opt.atm_strike(S0, step, 0, call)
            m_in = float(opt.bs_price(S0, K, mleft[i], iv[i], call)); p_in = m_in + hs(m_in)
            m_out = float(opt.bs_price(S1, K, max(mleft[j] - 1, 0.5), iv[i], call)); p_out = max(m_out - hs(m_out), 0.0)
            res[name] = (R, 100 * (p_out - p_in), p_out / p_in - 1, k + 1)
        mfe30 = fav[:30].max()
        for fname, kp in keep.items():
            if kp[t]:
                for name, (R, pnl, ret, mins) in res.items():
                    rows.append((sym, fname, name, R, pnl, ret, mins, mfe30))
    return rows


allrows = []
for sym in ["SPY", "QQQ", "IWM", "MU", "AMD"]:
    allrows += run_sym(sym); print(sym, "done", flush=True)
T = pd.DataFrame(allrows, columns=["sym", "filter", "exit", "R", "pnl", "ret", "minutes", "mfe30"])
T.to_csv(ROOT / "research" / "exit_styles_trades.csv.gz", index=False)


def agg(g):
    w, l = g.R[g.R > 0], g.R[g.R <= 0]
    pw, pl = g.pnl[g.pnl > 0].sum(), -g.pnl[g.pnl < 0].sum()
    return pd.Series({"n": len(g), "win%": (g.R > 0).mean(), "avg win R": w.mean(), "avg loss R": l.mean(),
                      "exp R": g.R.mean(), "big(>=3R)%": (g.R >= 3).mean(), "avg min": g.minutes.mean(),
                      "opt win%": (g.pnl > 0).mean(), "opt $/trade": g.pnl.mean(), "opt PF": pw / pl if pl else np.nan})


pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
S = T.groupby(["filter", "exit"]).apply(agg, include_groups=False)
fmt = {c: "{:.1%}".format for c in ("win%", "big(>=3R)%", "opt win%")}
fmt.update({c: "{:+.3f}".format for c in ("avg win R", "avg loss R", "exp R")})
fmt.update({"opt $/trade": "{:+.2f}".format, "opt PF": "{:.2f}".format, "avg min": "{:.0f}".format, "n": "{:.0f}".format})
print("\nAverage move available: best price within 30 min = %.2f ATR (all signals)" %
      T[(T["filter"] == "none") & (T.exit == EXITS[0])].mfe30.mean())
print(S.to_string(formatters=fmt))
S.to_csv(ROOT / "research" / "exit_styles.csv")
best = S.sort_values("opt $/trade", ascending=False).head(5)
print("\nTop 5 by option $/trade:\n" + best.to_string(formatters=fmt))
# by symbol and year for the best combo
bf, be = best.index[0]
X = T[(T["filter"] == bf) & (T.exit == be)].copy()
X["year"] = pd.to_datetime(X.index.map(lambda _: 0), errors="coerce")
print(f"\nBest combo {bf} / {be} by symbol (option $/trade, exp R):")
print(X.groupby("sym").agg(n=("R", "size"), exp_R=("R", "mean"), opt=("pnl", "mean")).to_string())
