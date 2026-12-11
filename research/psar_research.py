"""Test '200 EMA Filtered Parabolic SAR' (Joyeb, 2026-11-04) on 3m bars. Usage: python research/psar_research.py dev|holdout
Standalone: BUY = SAR flips below + close > EMA200 + ADX > 20 (SELL mirror), decision 09:45-15:25 NY.
  exit 'own'  : the indicator's exit — SAR flips back (decided at that 3m close), or 15:55
  exit 'C'    : our standard — 1 ATR stop, hold 30 min, 15:55
As a SATS filter (exit C): SATS + (EMA200 side & ADX>20); SATS + SAR on the right side; SS b1 + EMA200 & ADX.
Entry at the next 1-min open. R = move / ATR(14, 3m). Options: same model as other scripts.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd

from lab import filters as F
from lab import options as opt
from lab.indicators import psar_ema200 as PS
from lab.indicators import sats
from lab.odte import atr, resample

SINGLE = {"MU", "AMD"}
PERIOD = sys.argv[1] if len(sys.argv) > 1 else "dev"
LO, HI = ("2019-01-01", "2024-01-01") if PERIOD == "dev" else ("2024-01-01", "2100-01-01")


def run(sym):
    d = pd.read_csv(ROOT / "data" / "alpaca" / f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
    d = d[(d.index >= LO) & (d.index < HI)]
    b = resample(d, 3); A3 = atr(b).to_numpy(); n = np.arange(len(b))
    m3 = b.index.hour * 60 + b.index.minute
    inwin = (m3 >= 9 * 60 + 42) & (m3 <= 15 * 60 + 22)
    fr = {th: PS._frame(b, adx_threshold=th) for th in (0, 20, 25)}
    f = fr[20]
    below = f["below"].to_numpy(); flip_up = below & ~np.r_[below[0], below[:-1]]; flip_dn = ~below & np.r_[below[0], below[:-1]]
    O, H, L, C = (d[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    idx = d.index; day = idx.normalize(); tod = idx.hour * 60 + idx.minute
    iv = opt.realized_iv(d["close"]).reindex(idx).ffill().to_numpy(float)
    mleft = opt.minutes_left_array(idx, "weekly" if sym in SINGLE else "0dte")
    last = pd.Series(np.arange(len(idx)))[tod <= 15 * 60 + 55].groupby(day[tod <= 15 * 60 + 55]).max()

    def hs(mid):
        return (max(0.02, 0.015 * mid) if sym in SINGLE else opt.COSTS.get(sym, 0.015)) + opt.COMMISSION

    def trade(bar, s, own=False):
        dec = b.index[bar] + pd.Timedelta(minutes=3); i = idx.searchsorted(dec); a = A3[bar]
        if i >= len(idx) or day[i] != dec.normalize() or not (a > 0) or not np.isfinite(iv[i]): return None
        e = last.get(day[i])
        if e is None or e <= i: return None
        S0 = O[i]; call = s > 0
        if own:   # exit at the 1-min open after the 3m bar where SAR flips back, else 15:55 close
            flips = flip_dn if s > 0 else flip_up
            j = np.flatnonzero(flips[bar + 1:]); k_exit = None
            if len(j):
                jb = bar + 1 + j[0]; t_ex = b.index[jb] + pd.Timedelta(minutes=3)
                if t_ex.normalize() == dec.normalize():
                    k_exit = idx.searchsorted(t_ex)
            if k_exit is None or k_exit > e: k_exit, S1 = e, C[e]
            else: S1 = O[k_exit]
            R = s * (S1 - S0) / a
        else:
            sg = slice(i, e + 1)
            fav = (H[sg] - S0) / a if call else (S0 - L[sg]) / a
            adv = (L[sg] - S0) / a if call else (S0 - H[sg]) / a
            opn = s * (O[sg] - S0) / a; cls = s * (C[sg] - S0) / a; m = len(fav)
            ks = np.flatnonzero(adv <= -1); ks = ks[0] if len(ks) else 10 ** 6
            tA = min(29, m - 1)
            if ks <= tA: kC, R = ks, (min(-1.0, opn[ks]) if ks > 0 else -1.0)
            else: kC, R = tA, cls[tA]
            k_exit = i + kC; S1 = S0 + s * R * a
        step = opt.auto_strike_step(S0) if sym in SINGLE else 1.0
        K = opt.atm_strike(S0, step, 0, call)
        mi = float(opt.bs_price(S0, K, mleft[i], iv[i], call)); pi = mi + hs(mi)
        mo = float(opt.bs_price(S1, K, max(mleft[k_exit] - 1, 0.5), iv[i], call)); po = max(mo - hs(mo), 0)
        return R, 100 * (po - pi), k_exit - i + 1

    rows = []
    for th, fx in fr.items():
        bi = n[(fx["buy"] | fx["sell"]).to_numpy() & inwin]
        sd = np.where(fx["buy"].to_numpy()[bi], 1, -1)
        for bar, s in zip(bi, sd):
            for ex, own in (("own exit (SAR flip back)", True), ("exit C (1 ATR stop, 30 min)", False)):
                o = trade(bar, s, own)
                if o: rows.append((sym, f"PSAR standalone ADX>{th}", ex) + o)
    # as a SATS filter
    r = sats._run(b, tf_minutes=3)
    flip = ((r["trend"] != r["trend"].shift(1)) & r["warm"]).to_numpy().copy(); flip[:300] = False
    si = n[flip & inwin]; ss = r["trend"].to_numpy()[si].astype(int)
    o_ = np.asarray(F.osc(b["close"], "ss", 12, 26), float); sl = np.diff(o_, prepend=o_[0])
    up = (sl > 0) & (np.roll(sl, 1) <= 0); dn = (sl < 0) & (np.roll(sl, 1) >= 0)
    up, dn = up | np.roll(up, 1), dn | np.roll(dn, 1)
    ss_b1 = np.where(ss > 0, up[si], dn[si])
    cl = b["close"].to_numpy(); e200 = f["ema_slow"].to_numpy(); ad = f["adx"].to_numpy()
    ema_adx = (ss * (cl[si] - e200[si]) > 0) & (ad[si] > 20) & (n[si] >= 200)
    sar_side = np.where(ss > 0, below[si], ~below[si]) & (ad[si] > 20)
    masks = {"all SATS": np.ones(len(si), bool), "SATS + SS b1 [current]": ss_b1,
             "SATS + EMA200 side + ADX>20": ema_adx, "SATS + SAR right side + ADX>20": sar_side,
             "SS b1 + EMA200 side + ADX>20": ss_b1 & ema_adx}
    outs = [trade(bar, s) for bar, s in zip(si, ss)]
    for name, mk in masks.items():
        for o, k in zip(outs, mk):
            if o and k: rows.append((sym, name, "exit C (1 ATR stop, 30 min)") + o)
    return rows


allr = []
for sym in ["SPY", "QQQ", "IWM", "MU", "AMD"]:
    allr += run(sym); print(sym, "done", flush=True)
T = pd.DataFrame(allr, columns=["sym", "rule", "exit", "R", "opt", "minutes"])


def agg(g):
    return pd.Series({"n": len(g), "win%": (g.R > 0).mean(), "avg win R": g.R[g.R > 0].mean(),
                      "avg loss R": g.R[g.R <= 0].mean(), "exp R": g.R.mean(), "avg min": g.minutes.mean(),
                      "option $/trade": g.opt.mean(), "syms opt>0": int((g.groupby("sym").opt.mean() > 0).sum())})


S = T.groupby(["rule", "exit"]).apply(agg, include_groups=False)
pd.set_option("display.width", 250)
print(S.to_string(formatters={"n": "{:.0f}".format, "win%": "{:.1%}".format, "avg win R": "{:+.2f}".format,
      "avg loss R": "{:+.2f}".format, "exp R": "{:+.3f}".format, "avg min": "{:.0f}".format,
      "option $/trade": "{:+.2f}".format}))
print(f"period: {PERIOD} {LO}..{HI}   (win% here = R > 0; SATS reference: all SATS exit C +0.010 R, -5.80 USD)")
S.to_csv(ROOT / "research" / f"psar_{PERIOD}.csv")
