"""Options STRUCTURE test for the main view (sats_ehlers_b1 kept flips: SS turn on t or t-1).
Same trades, same exit C (1 ATR stop or 30 min). Only the instrument changes.
Model: Black-Scholes, IV = 1.15 x realized (lab.options), r = 0. Half-spread each side:
  ETFs max(COSTS[sym], 0.4% of mid); MU/AMD max(0.02, 1.5% of mid); + commission. Shares: 1c (ETF) / 2c (MU/AMD) per share each side.
Structures (call for BUY, put for SELL):
  ATM  same-day (0DTE ETFs; weekly for MU/AMD = current), ITM 1 strike, ITM ~1% of price,
  ATM / ITM 1% weekly (this Friday), ATM / ITM 1% next week (+5 days), 100 shares.
Reports $/trade (1 contract or 100 shares), win %, and edge = $/trade / average capital per trade.
Usage: python research/options_structure.py [dev|holdout]
"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np, pandas as pd
from lab import filters as F
from lab import options as opt
from lab.indicators import sats
from lab.odte import atr, resample
SINGLE = {"MU", "AMD"}
PERIOD = sys.argv[1] if len(sys.argv) > 1 else "dev"
LO, HI = ("2019-01-01", "2024-01-01") if PERIOD == "dev" else ("2024-01-01", "2100-01-01")

def run(sym):
    d = pd.read_csv(ROOT/"data"/"alpaca"/f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
    d = d[(d.index >= LO) & (d.index < HI)]
    b = resample(d, 3); r = sats._run(b, tf_minutes=3)
    A3 = atr(b).to_numpy(); n = np.arange(len(b)); trend = r["trend"].to_numpy()
    flip = ((r["trend"] != r["trend"].shift(1)) & r["warm"]).to_numpy().copy(); flip[:300] = False
    m3 = b.index.hour*60 + b.index.minute
    si = n[flip & (m3 >= 9*60+42) & (m3 <= 15*60+22)]
    o = np.asarray(F.osc(b["close"], "ss", 12, 26), float); sl = np.diff(o, prepend=o[0])
    up = (sl > 0) & (np.roll(sl, 1) <= 0); dn = (sl < 0) & (np.roll(sl, 1) >= 0)
    O, H, L, C = (d[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    idx = d.index; day = idx.normalize(); tod = idx.hour*60 + idx.minute
    iv = opt.realized_iv(d["close"]).reindex(idx).ffill().to_numpy(float)
    m0 = opt.minutes_left_array(idx, "0dte"); mw = opt.minutes_left_array(idx, "weekly"); mn = mw + 390.0*5
    same = mw if sym in SINGLE else m0
    last = pd.Series(np.arange(len(idx)))[tod <= 15*60+55].groupby(day[tod <= 15*60+55]).max()
    def hs(mid):
        return (max(0.02, 0.015*mid) if sym in SINGLE else max(opt.COSTS.get(sym, 0.015), 0.004*mid)) + opt.COMMISSION
    shc = 0.02 if sym in SINGLE else 0.01
    rows = []
    for f in si:
        s = int(trend[f])
        turn = up if s > 0 else dn
        if not (turn[f] or turn[f-1]): continue
        dec = b.index[f] + pd.Timedelta(minutes=3); i = idx.searchsorted(dec); a = A3[f]
        if not (i < len(idx) and day[i] == dec.normalize() and a > 0 and np.isfinite(iv[i])): continue
        e = last.get(day[i])
        if e is None or e <= i: continue
        S0 = O[i]; call = s > 0; sg = slice(i, e+1)
        adv = (L[sg]-S0)/a if call else (S0-H[sg])/a
        opn = s*(O[sg]-S0)/a; cls = s*(C[sg]-S0)/a
        ks = np.flatnonzero(adv <= -1); ks = ks[0] if len(ks) else 10**6
        tA = min(29, len(cls)-1)
        if ks <= tA: kC, RC = ks, (min(-1.0, opn[ks]) if ks > 0 else -1.0)
        else: kC, RC = tA, cls[tA]
        S1 = S0 + s*RC*a
        step = opt.auto_strike_step(S0) if sym in SINGLE else 1.0
        atm = opt.atm_strike(S0, step, 0, call)
        itm1 = atm - step if call else atm + step
        k1p = round(0.01*S0/step)*step
        itmp = atm - k1p if call else atm + k1p
        res = {"sym": sym, "year": idx[i].year, "R": RC}
        for name, K, ml in (("ATM same-day", atm, same), ("ITM 1 strike same-day", itm1, same),
                            ("ITM 1% same-day", itmp, same), ("ATM weekly", atm, mw), ("ITM 1% weekly", itmp, mw),
                            ("ATM next week", atm, mn), ("ITM 1% next week", itmp, mn)):
            mi = float(opt.bs_price(S0, K, ml[i], iv[i], call)); pi = mi + hs(mi)
            mo = float(opt.bs_price(S1, K, max(ml[i+kC]-1, 0.5), iv[i], call)); po = max(mo - hs(mo), 0)
            res[name] = 100*(po-pi); res[name+"|cap"] = 100*pi
        res["100 shares"] = 100*(s*(S1-S0) - 2*shc); res["100 shares|cap"] = 100*S0
        rows.append(res)
    return rows

allr = []
for sym in ["SPY", "QQQ", "IWM", "MU", "AMD"]:
    allr += run(sym); print(sym, "done", flush=True)
T = pd.DataFrame(allr)
names = [c for c in T.columns if c not in ("sym", "year", "R") and not c.endswith("|cap")]
out = [f"period={PERIOD}  trades={len(T)}  price avgR={T.R.mean():+.3f}  (exit: 1 ATR stop or 30 min)"]
out.append(f"{'structure':24s} {'$/trade':>9s} {'win%':>6s} {'avg cost $':>11s} {'edge %':>7s} | $/trade by symbol")
for k in names:
    x = T[k]; cap = T[k+"|cap"].mean()
    bys = "  ".join(f"{s}:{T.loc[T.sym==s, k].mean():+7.2f}" for s in T.sym.unique())
    out.append(f"{k:24s} {x.mean():+9.2f} {100*(x>0).mean():6.1f} {cap:11.0f} {100*x.mean()/cap:+7.3f} | {bys}")
yrs = "  ".join(f"{y}:{T.loc[T.year==y,'ITM 1% weekly'].mean():+.2f}" for y in sorted(T.year.unique()))
out.append("ITM 1% weekly $/trade by year: " + yrs)
txt = "\n".join(out); print(txt); open(ROOT/"research"/f"options_structure_{PERIOD}.txt", "w").write(txt)
