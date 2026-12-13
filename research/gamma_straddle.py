"""Step 4: does gamma's move-SIZE forecast beat REAL option prices? (pre-registered in PROGRESS.md, 2026-12-13 10:34 CT)

For every half-hour gamma observation of Test 5 (SPY) and Step 2-MU (MU), buy or sell the same-day-expiry ATM straddle
at minute t+1's open and close it at minute t+30's close, on real Alpaca option prints (lab.optreal), with the lab's
half-spread charged on each leg and side. Then compare high- vs low-gamma observations.
Read-only market data; keys come from .env and are never printed. Research, not advice.
"""
import sys, json
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
import numpy as np, pandas as pd
from lab import optreal as OR
from lab.forward import half_spread

OI = ROOT / "data" / "options" / "oi"
TODAY = pd.Timestamp("2026-12-13")
ONE = pd.Timedelta(minutes=1)
PERIODS = ("DEV 2024-25", "HOLDOUT 2026")


def minute_bars(sym):
    a = pd.read_csv(ROOT / "data" / "alpaca" / f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
    b = pd.read_csv(ROOT / "data" / "alpaca" / f"{sym}_1m_recent.csv.gz", index_col=0, parse_dates=True)
    d = pd.concat([a[a.index < b.index[0]], b])
    return d[d.index >= "2024-02-01"]


def buckets(sym, obs):
    if sym == "MU":   # MU's $ gamma scales with its ~10x price rise, so the sign (as Step 3-MU)
        return np.where(obs.gex < 0, "LOW", "HIGH")
    q = obs[obs.per == PERIODS[0]].groupby("t").gex.quantile([1 / 3, 2 / 3]).unstack()   # DEV breakpoints per slot (as Test 6)
    lo, hi = obs.t.map(q[1 / 3]), obs.t.map(q[2 / 3])
    return np.where(obs.gex <= lo, "LOW", np.where(obs.gex > hi, "HIGH", "MID"))


def price(sym, obs, client):
    d = minute_bars(sym)
    out = []
    for n, (day, g) in enumerate(obs.groupby("day")):
        D = pd.Timestamp(day)
        cs = [c for c in json.loads((OI / f"{sym}_{D:%Y%m%d}.json").read_text()) if c["expiration_date"] == f"{D:%Y-%m-%d}"]
        calls = {float(c["strike_price"]): c["symbol"] for c in cs if c["type"] == "call"}
        puts = {float(c["strike_price"]): c["symbol"] for c in cs if c["type"] == "put"}
        strikes = sorted(set(calls) & set(puts))
        for r in g.itertuples():
            row = dict(day=D, t=r.t, per=r.per, gex=r.gex, bucket=r.bucket, status="ok")
            t = D + pd.Timedelta(hours=int(r.t[:2]), minutes=int(r.t[3:]))
            if t not in d.index or not strikes:
                out.append({**row, "status": "no_spot" if strikes else "no_contract"}); continue
            S = float(d.at[t, "close"])
            k = min(strikes, key=lambda x: abs(x - S))
            legs = []
            for occ in (calls[k], puts[k]):
                bars = OR._day_bars(client, occ, D, TODAY)
                p_in, _ = OR.price_at(bars, t + ONE, "o")
                p_out, _ = OR.price_at(bars, t + 30 * ONE, "c")
                legs.append((p_in, p_out))
            if any(p is None for leg in legs for p in leg):
                out.append({**row, "status": "no_print"}); continue
            prem = sum(p for p, _ in legs)
            gross = sum(q - p for p, q in legs)
            cost_long = sum(half_spread(sym, p) + half_spread(sym, q) for p, q in legs)
            long_net = sum(max(q - half_spread(sym, q), 0) - (p + half_spread(sym, p)) for p, q in legs)
            short_net = sum((p - half_spread(sym, p)) - (q + half_spread(sym, q)) for p, q in legs)
            out.append({**row, "spot": S, "strike": k, "premium": 100 * prem, "gross": 100 * gross,
                        "cost": 100 * cost_long, "long_net": 100 * long_net, "short_net": 100 * short_net})
        if n % 50 == 0:
            print(sym, "day", n, D.date(), "api calls", client.calls, flush=True)
    return pd.DataFrame(out)


def boot_diff(x, n=2000, seed=7):
    """Day-block bootstrap 90% CI of mean(HIGH short_net) - mean(LOW short_net)."""
    rng = np.random.default_rng(seed)
    days = x.day.unique()
    by = {dd: g for dd, g in x.groupby("day")}
    diffs = []
    for _ in range(n):
        s = pd.concat([by[dd] for dd in rng.choice(days, len(days))])
        h, l = s[s.bucket == "HIGH"].short_net, s[s.bucket == "LOW"].short_net
        if len(h) and len(l):
            diffs.append(h.mean() - l.mean())
    return np.percentile(diffs, [5, 95])


def report(sym, P):
    lines, ok_all = [f"\n######## {sym} ########"], True
    for per in PERIODS:
        x = P[P.per == per]
        good = x[x.status == "ok"]
        lines.append(f"\n== {per}: {x.day.nunique()} days, {len(x)} observations, priced {len(good)} "
                     f"({100 * len(good) / max(len(x), 1):.0f}%; dropped {dict(x.status.value_counts().drop('ok', errors='ignore'))}) ==")
        for b in ("ALL", "LOW", "MID", "HIGH"):
            g = good if b == "ALL" else good[good.bucket == b]
            if not len(g):
                continue
            seen = len(x) if b == "ALL" else (x.bucket == b).sum()   # info: are quiet (high-gamma) times dropped more often?
            lines.append(f"  {b:4s} n={len(g):5d} ({100 * len(g) / seen:.0f}% priced)  LONG net {g.long_net.mean():+8.2f}  SHORT net {g.short_net.mean():+8.2f} $/straddle"
                         f" | short net {100 * g.short_net.sum() / g.premium.sum():+6.1f}% of premium | avg premium {g.premium.mean():7.2f}"
                         f" | short worst {g.short_net.min():+9.2f}, 5th pct {g.short_net.quantile(0.05):+8.2f}")
        h, l = good[good.bucket == "HIGH"], good[good.bucket == "LOW"]
        lo, hi = boot_diff(good)
        c1 = h.short_net.mean() > l.short_net.mean() and lo > 0
        c2 = h.short_net.mean() > 0 or l.long_net.mean() > 0
        ok_all &= bool(c1 and c2)
        lines.append(f"  HIGH-LOW short net {h.short_net.mean() - l.short_net.mean():+.2f} (90% CI {lo:+.2f} .. {hi:+.2f})"
                     f"  -> (1) {'yes' if c1 else 'no'}; (2) HIGH short {h.short_net.mean():+.2f} / LOW long {l.long_net.mean():+.2f} -> {'yes' if c2 else 'no'}")
    lines.append(f"\n{sym} STEP 4 VERDICT: {'PASS' if ok_all else 'FAIL'}")
    return lines


if __name__ == "__main__":
    client = OR.Client()
    txt = []
    for sym in ("SPY", "MU"):
        obs = pd.read_csv(ROOT / "research" / f"{sym.lower()}_gamma_obs.csv", parse_dates=["day"])
        obs = obs[obs.t != "15:30"].copy()
        obs["bucket"] = buckets(sym, obs)
        P = price(sym, obs, client)
        P.to_csv(ROOT / "research" / f"gamma_straddle_{sym.lower()}.csv", index=False)
        txt += report(sym, P)
    txt = "\n".join(txt)
    print(txt)
    (ROOT / "research" / "gamma_straddle.txt").write_text(txt)
