"""Instrument test for the two bigger-move signals (Joyeb 2026-11-10).
A) Day start (sats_ehlers._day_start_events, the chart's 'BUY day'/'SELL day'): entry next 1m open,
   exit at the first SATS flip against it (next 1m open after that 3m bar) or 15:55.
B) Opening continuation: |gap| >= 2%, gap dir == carried SATS trend, first 3m bar 09:33-10:30 CLOSING beyond the
   first 09:30 candle that way. Entry next 1m open. Stop = first candle's other extreme (1m lows/highs). Exit 15:55.
Instruments as research/options_structure.py (BS, IV 1.15x realized, half-spread + commission each side).
Usage: python research/bigmove_structure.py dev|holdout
"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np, pandas as pd
from lab import options as opt
from lab.indicators import sats, sats_ehlers as SE
from lab.odte import atr, resample
SINGLE = {"MU", "AMD"}
PERIOD = sys.argv[1] if len(sys.argv) > 1 else "dev"
LO, HI = ("2019-01-01", "2024-01-01") if PERIOD == "dev" else ("2024-01-01", "2100-01-01")

def run(sym):
    d = pd.read_csv(ROOT/"data"/"alpaca"/f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
    d = d[(d.index >= LO) & (d.index < HI)]
    b = resample(d, 3); r = sats._run(b, tf_minutes=3)
    tr = np.where(r["warm"], r["trend"], 0).astype(int); A3 = atr(b).to_numpy()
    O, H, L, C = (d[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    idx = d.index; day = idx.normalize(); tod = idx.hour*60 + idx.minute
    iv = opt.realized_iv(d["close"]).reindex(idx).ffill().to_numpy(float)
    m0 = opt.minutes_left_array(idx, "0dte"); mw = opt.minutes_left_array(idx, "weekly"); mn = mw + 390.0*5
    same = mw if sym in SINGLE else m0
    eod = pd.Series(np.arange(len(idx)))[tod <= 15*60+55].groupby(day[tod <= 15*60+55]).max()
    bpos = {t: k for k, t in enumerate(b.index)}
    bday = b.index.normalize()
    def hs(mid):
        return (max(0.02, 0.015*mid) if sym in SINGLE else max(opt.COSTS.get(sym, 0.015), 0.004*mid)) + opt.COMMISSION
    shc = 0.02 if sym in SINGLE else 0.01
    def price(sig, kind, i, kx, s, a):
        S0, Sx = O[i], (O[kx] if kx < len(O) else C[-1]); call = s > 0
        res = {"sym": sym, "sig": sig, "year": idx[i].year, "R": s*(Sx-S0)/a, "mins": (kx-i)}
        step = opt.auto_strike_step(S0) if sym in SINGLE else 1.0
        atm = opt.atm_strike(S0, step, 0, call); k1 = round(0.01*S0/step)*step
        itm = atm - k1 if call else atm + k1
        for nm, K, ml in (("ATM same-day", atm, same), ("ITM 1% same-day", itm, same), ("ATM weekly", atm, mw),
                          ("ITM 1% weekly", itm, mw), ("ITM 1% next week", itm, mn)):
            mi = float(opt.bs_price(S0, K, ml[i], iv[i], call)); pi = mi + hs(mi)
            mo = float(opt.bs_price(Sx, K, max(ml[min(kx, len(ml)-1)], 0.5), iv[i], call)); po = max(mo - hs(mo), 0)
            res[nm] = 100*(po-pi); res[nm+"|cap"] = 100*pi
        res["100 shares"] = 100*(s*(Sx-S0) - 2*shc); res["100 shares|cap"] = 100*S0
        return res
    rows = []
    # A) day start
    for t, s in SE._day_start_events(b):
        f = bpos[t]; i = idx.searchsorted(t + pd.Timedelta(minutes=3)); e = eod.get(t.normalize())
        if e is None or i >= e or day[i] != t.normalize() or not np.isfinite(iv[i]): continue
        kx = e
        for j in range(f+1, len(b)):
            if bday[j] != bday[f]: break
            if tr[j] == -s:
                kx = min(idx.searchsorted(b.index[j] + pd.Timedelta(minutes=3)), e); break
        rows.append(price("day start", None, i, kx, s, A3[f]))
    # B) opening continuation
    days = np.unique(bday)
    for dd in days:
        bi = np.flatnonzero(bday == dd)
        if len(bi) < 5 or b.index[bi[0]].hour*60 + b.index[bi[0]].minute != 570 or bi[0] < 1: continue
        f0 = bi[0]; s = int(tr[f0-1])
        if s == 0: continue
        gap = b["open"].iat[f0] / b["close"].iat[f0-1] - 1
        if abs(gap) < 0.02 or np.sign(gap) != s: continue
        H1, L1 = b["high"].iat[f0], b["low"].iat[f0]
        for j in bi[1:]:
            mm = b.index[j].hour*60 + b.index[j].minute
            if mm > 630: break
            cj = b["close"].iat[j]
            if (s > 0 and cj > H1) or (s < 0 and cj < L1):
                i = idx.searchsorted(b.index[j] + pd.Timedelta(minutes=3)); e = eod.get(dd)
                if e is None or i >= e or not np.isfinite(iv[i]): break
                stop = L1 if s > 0 else H1; kx = e
                for k in range(i, e+1):
                    if (s > 0 and L[k] <= stop) or (s < 0 and H[k] >= stop):
                        kx = min(k+1, e); break
                rows.append(price("open continuation", None, i, kx, s, A3[j])); break
    return rows

allr = []
for sym in ["SPY", "QQQ", "IWM", "MU", "AMD"]:
    allr += run(sym); print(sym, "done", flush=True)
T = pd.DataFrame(allr)
names = ["ATM same-day", "ITM 1% same-day", "ATM weekly", "ITM 1% weekly", "ITM 1% next week", "100 shares"]
out = [f"period={PERIOD}"]
for sig in ["day start", "open continuation"]:
    X = T[T.sig == sig]
    out.append(f"\n== {sig}: trades={len(X)}  price avgR={X.R.mean():+.3f}  win={100*(X.R>0).mean():.1f}%  median hold={X.mins.median():.0f} min")
    out.append(f"{'instrument':18s} {'$/trade':>9s} {'win%':>6s} {'avg cost':>9s} {'edge %':>7s} | $/trade by symbol")
    for k in names:
        x = X[k]; cap = X[k+"|cap"].mean()
        bys = "  ".join(f"{s}:{X.loc[X.sym==s, k].mean():+8.2f}" for s in X.sym.unique())
        out.append(f"{k:18s} {x.mean():+9.2f} {100*(x>0).mean():6.1f} {cap:9.0f} {100*x.mean()/cap:+7.3f} | {bys}")
    out.append("100 shares $/trade by year: " + "  ".join(f"{y}:{X.loc[X.year==y,'100 shares'].mean():+.1f}" for y in sorted(X.year.unique())))
txt = "\n".join(out); print(txt); open(ROOT/"research"/f"bigmove_structure_{PERIOD}.txt", "w").write(txt)
