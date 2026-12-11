"""SuperSmoother 12/26 turn window around the SATS flip (Joyeb, 2026-11-04).
5-MINUTE version (2026-11-11). Usage: python research/ss_window_5m.py dev|holdout
offset = bars from the SATS flip bar to the nearest SuperSmoother same-direction slope turn (- = turn came first).
Windows: same bar {0}; 1 before {-1,0}; 1 after {0,+1}; 1 either side {-1,0,+1}; 2 before; 2 after; 2 either side.
If the qualifying turn comes AFTER the flip (offset > 0) the signal is only known then -> entry is DELAYED to
the 1-min open after that later 3m bar closes (and SATS must still point the same way on that bar).
Control: 'all SATS entered 1 bar late' shows what the delay alone does.
Exit: 1 ATR stop; A = target 1.5 ATR / 30 min; C = hold 30 min. Options as research/exit_styles.py.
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
WINDOWS = {"same bar (current)": (0, 0), "1 bar before or same": (-1, 0), "same or 1 bar after": (0, 1),
           "1 bar before/after": (-1, 1), "2 bars before or same": (-2, 0), "same or 2 bars after": (0, 2),
           "2 bars before/after": (-2, 2)}


def run(sym):
    d = pd.read_csv(ROOT / "data" / "alpaca" / f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
    d = d[(d.index >= LO) & (d.index < HI)]
    b = resample(d, 5); r = sats._run(b, tf_minutes=5)
    A3 = atr(b).to_numpy(); n = np.arange(len(b)); trend = r["trend"].to_numpy()
    flip = ((r["trend"] != r["trend"].shift(1)) & r["warm"]).to_numpy().copy(); flip[:300] = False
    m3 = b.index.hour * 60 + b.index.minute
    si = n[flip & (m3 >= 9 * 60 + 45) & (m3 <= 15 * 60 + 20)]; ss = trend[si].astype(int)
    o = np.asarray(F.osc(b["close"], "ss", 12, 26), float); sl = np.diff(o, prepend=o[0])
    up = (sl > 0) & (np.roll(sl, 1) <= 0); dn = (sl < 0) & (np.roll(sl, 1) >= 0)
    O, H, L, C = (d[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    idx = d.index; day = idx.normalize(); tod = idx.hour * 60 + idx.minute
    iv = opt.realized_iv(d["close"]).reindex(idx).ffill().to_numpy(float)
    mleft = opt.minutes_left_array(idx, "weekly" if sym in SINGLE else "0dte")
    last = pd.Series(np.arange(len(idx)))[tod <= 15 * 60 + 55].groupby(day[tod <= 15 * 60 + 55]).max()

    def hs(mid):
        return (max(0.02, 0.015 * mid) if sym in SINGLE else opt.COSTS.get(sym, 0.015)) + opt.COMMISSION

    cache = {}

    def outcome(bar, s):
        """trade decided at the close of 3m bar `bar`, side s -> (hit, RA, RC, opt$) or None."""
        key = (bar, s)
        if key in cache: return cache[key]
        res = None
        dec = b.index[bar] + pd.Timedelta(minutes=5); i = idx.searchsorted(dec); a = A3[bar]
        if i < len(idx) and day[i] == dec.normalize() and a > 0 and np.isfinite(iv[i]):
            e = last.get(day[i])
            if e is not None and e > i:
                S0 = O[i]; call = s > 0; sg = slice(i, e + 1)
                fav = (H[sg] - S0) / a if call else (S0 - L[sg]) / a
                adv = (L[sg] - S0) / a if call else (S0 - H[sg]) / a
                opn = s * (O[sg] - S0) / a; cls = s * (C[sg] - S0) / a; m = len(fav)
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
                mo = float(opt.bs_price(S0 + s * RC * a, K, max(mleft[i + kC] - 1, 0.5), iv[i], call))
                po = max(mo - hs(mo), 0)
                res = (hit, RA, RC, 100 * (po - pi))
        cache[key] = res
        return res

    rows = []
    for f, s in zip(si, ss):
        turn = up if s > 0 else dn
        offs = [k for k in range(-2, 3) if 0 <= f + k < len(b) and turn[f + k]]
        for wname, (lo, hi) in WINDOWS.items():
            q = [k for k in offs if lo <= k <= hi]
            if not q: continue
            k = min(q, key=lambda x: (abs(x), x))          # nearest qualifying turn
            ent = f + max(0, k)
            if ent != f and (trend[ent] != s or b.index[ent].normalize() != b.index[f].normalize()):
                continue                                    # SATS flipped back / new day before confirmation
            out = outcome(ent, s)
            if out: rows.append((sym, wname, k) + out)
        for wname, lag in (("(control) all SATS, no filter", 0), ("(control) all SATS entered 1 bar late", 1)):
            ent = f + lag
            if ent < len(b) and trend[ent] == s and b.index[ent].normalize() == b.index[f].normalize():
                out = outcome(ent, s)
                if out: rows.append((sym, wname, lag) + out)
    return rows


allr = []
for sym in ["SPY", "QQQ", "IWM", "MU", "AMD"]:
    allr += run(sym); print(sym, "done", flush=True)
T = pd.DataFrame(allr, columns=["sym", "rule", "offset", "hit", "RA", "RC", "opt"])
tot = (T.rule == "(control) all SATS, no filter").sum()


def agg(g):
    return pd.Series({"n": len(g), "kept": len(g) / tot, "hit": g.hit.mean(), "exp R A": g.RA.mean(),
                      "exp R C": g.RC.mean(), "avg win R": g.RC[g.RC > 0].mean(), "option $/trade": g.opt.mean(),
                      "syms opt>-3": int((g.groupby("sym").opt.mean() > -3).sum()),
                      "late entries": (g.offset > 0).mean()})


order = list(WINDOWS) + ["(control) all SATS, no filter", "(control) all SATS entered 1 bar late"]
S = T.groupby("rule").apply(agg, include_groups=False).reindex(order)
pd.set_option("display.width", 250)
print("\nbreak-even ~40% hit; random 34.2%")
print(S.drop(columns=["syms opt>-3"]).to_string(formatters={"n": "{:.0f}".format, "kept": "{:.1%}".format,
      "hit": "{:.1%}".format, "exp R A": "{:+.3f}".format, "exp R C": "{:+.3f}".format, "avg win R": "{:+.2f}".format,
      "option $/trade": "{:+.2f}".format, "late entries": "{:.0%}".format}))
print("\nby offset (where the turn was), window 2 bars before/after:")
G = T[T.rule == "2 bars before/after"].groupby("offset").agg(n=("hit", "size"), hit=("hit", "mean"),
                                                             expRC=("RC", "mean"), opt=("opt", "mean"))
print(G.to_string(formatters={"hit": "{:.1%}".format, "expRC": "{:+.3f}".format, "opt": "{:+.2f}".format}))
print(f"period: {PERIOD} {LO}..{HI}")
S.to_csv(ROOT / "research" / f"ss_window5m_{PERIOD}.csv")
T.to_csv(ROOT / "research" / f"ss_window5m_{PERIOD}_trades.csv.gz", index=False)

