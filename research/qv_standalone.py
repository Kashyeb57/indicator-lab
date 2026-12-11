"""Quant Velocity on its own, 3m bars (pine/quant_velocity_quality.pine; Joyeb asked 2026-11-09).
Until now it was only tested as a filter on SATS. Two versions:
  ticks     as written: entry velocity > 18 ticks, exit velocity < 2.5 ticks (fixed dollars, whatever the stock's price)
  atr X     same rules, velocity measured in 3m ATRs: entry > X ATR, exit < X * 2.5/18 ATR
Usage: python research/qv_standalone.py dev          2019-2023: stock + modelled options; picks X (rule in PROGRESS.md)
       python research/qv_standalone.py holdout X    2024+, run once: stock + REAL option prints for 'ticks' and 'atr X'
Decision bars 09:42-15:22 for entries; fills at the next 1-min open; flat by 15:55; no position overnight.
Research only. Nothing here places an order.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))
import numpy as np
import pandas as pd

from lab import forward, optreal
from lab import options as opt
from lab.odte import atr, resample

SYMS = ["SPY", "QQQ", "IWM", "MU", "AMD"]
TICK = 0.01
ENTRY_TICKS, EXIT_TICKS = 18.0, 2.5
COST_BPS = 2.0
GRID = (0.1, 0.2, 0.3, 0.4)
COLS = ["version", "sym", "day", "signal_time", "side", "entry_time", "entry", "atr", "exit_time", "exit", "exit_px",
        "exit_reason", "R", "minutes", "usd_share", "opt_model"]


def step(pos, buy, sell, exit_long, exit_short):
    """One bar of the Pine state machine, same order of checks as the script."""
    if pos == 0 and buy:
        pos = 1
    if pos == 1 and exit_long:
        pos = 0
    if pos == 0 and sell:
        pos = -1
    if pos == -1 and exit_short:
        pos = 0
    return pos


def rsi(c, n=14):
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d).clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def features(b):
    c, h, l, v = b["close"], b["high"], b["low"], b["volume"].astype(float)
    e9, e15, e200 = (c.ewm(span=k, adjust=False).mean() for k in (9, 15, 200))
    vel = ((e9 - e9.shift(2)) / 2).to_numpy()                # = linreg(ema9,3,0) - linreg(ema9,3,1), in dollars
    spread = (e9 - e15).to_numpy()
    rng = (h - l).to_numpy()
    return {
        "vel": vel, "a": atr(b).to_numpy(), "e9": e9.to_numpy(), "e15": e15.to_numpy(), "e200": e200.to_numpy(),
        "expand": np.abs(spread) > np.abs(np.r_[np.nan, spread[:-1]]),
        "angle": np.abs((e200 - e200.shift(1)).to_numpy() / TICK) > 0.05,
        "volok": (v > v.rolling(20).mean()).to_numpy(), "rsi": rsi(c).to_numpy(), "c": c.to_numpy(),
        "strong_b": c.to_numpy() > l.to_numpy() + 0.6 * rng, "strong_s": c.to_numpy() < h.to_numpy() - 0.6 * rng,
    }


def signals(f, x=None):
    """Boolean arrays (buy, sell, exit_long, exit_short). x=None: as written in ticks; else velocity in ATRs."""
    if x is None:
        v, hi, lo = f["vel"] / TICK, ENTRY_TICKS, EXIT_TICKS
    else:
        v, hi, lo = f["vel"] / f["a"], x, x * EXIT_TICKS / ENTRY_TICKS
    common = f["expand"] & f["volok"] & f["angle"]
    buy = (f["e9"] > f["e15"]) & (v > hi) & common & (f["c"] > f["e200"]) & (f["rsi"] > 50) & f["strong_b"]
    sell = (f["e9"] < f["e15"]) & (v < -hi) & common & (f["c"] < f["e200"]) & (f["rsi"] < 50) & f["strong_s"]
    return buy, sell, (v < lo) | (f["c"] < f["e15"]), (v > -lo) | (f["c"] > f["e15"])


def run_symbol(sym, d_all, lo, versions):
    """All trades for one symbol. d_all includes warm-up bars before `lo`; versions = {name: x or None}."""
    t = d_all.index.hour * 60 + d_all.index.minute
    d_all = d_all[(t >= 570) & (t < 960)]
    b = resample(d_all, 3)
    f = features(b)
    d = d_all[d_all.index >= pd.Timestamp(lo)]
    O, C = d["open"].to_numpy(float), d["close"].to_numpy(float)
    idx = d.index
    day = idx.normalize()
    tod = np.asarray(idx.hour * 60 + idx.minute)
    last = pd.Series(np.arange(len(idx)))[tod <= 955].groupby(day[tod <= 955]).max()
    iv = opt.realized_iv(d["close"]).reindex(idx).ffill().to_numpy(float)
    mleft = opt.minutes_left_array(idx, "weekly" if sym in forward.SINGLE else "0dte")
    day3 = b.index.normalize()
    m3 = np.asarray(b.index.hour * 60 + b.index.minute)
    first = int(np.searchsorted(b.index, pd.Timestamp(lo)))
    start = max(first, 300)
    three = pd.Timedelta(minutes=3)

    def fill(j):
        i = idx.searchsorted(b.index[j] + three)
        return i if i < len(idx) and day[i] == day3[j] else None

    def close_trade(name, j, s, q, reason):
        """Opened on bar j's close; closed on bar q's close, or at 15:55 when q is None."""
        i, a = fill(j), f["a"][j]
        if i is None or not (a > 0) or not np.isfinite(iv[i]):
            return None
        e = last.get(day[i])
        if e is None or e <= i:
            return None
        k = fill(q) if q is not None else None
        if k is None or k > e:
            k, S1, px, reason = e, C[e], "c", "15:55"
        else:
            S1, px = O[k], "o"
        S0 = O[i]
        step_k = opt.auto_strike_step(S0) if sym in forward.SINGLE else 1.0
        K = opt.atm_strike(S0, step_k, 0, s > 0)
        mi = float(opt.bs_price(S0, K, mleft[i], iv[i], s > 0))
        mo = float(opt.bs_price(S1, K, max(mleft[k] - 1, 0.5), iv[i], s > 0))
        cost_in, cost_out = forward.half_spread(sym, mi), forward.half_spread(sym, mo)
        return (name, sym, day[i], b.index[j], s, idx[i], S0, a, idx[k], S1, px, reason, s * (S1 - S0) / a, int(k - i + 1),
                s * (S1 - S0), 100 * (max(mo - cost_out, 0) - (mi + cost_in)))

    rows = []
    for name, x in versions.items():
        buy, sell, xl, xs = signals(f, x)
        pos, opened = 0, None
        for j in range(start, len(b)):
            if opened is not None and day3[j] != day3[opened[0]]:      # never carried overnight
                r = close_trade(name, opened[0], opened[1], None, "15:55")
                if r:
                    rows.append(r)
                pos, opened = 0, None
            can_enter = 582 <= m3[j] <= 922
            new = step(pos, bool(buy[j]) and can_enter, bool(sell[j]) and can_enter, bool(xl[j]), bool(xs[j]))
            if new != pos:
                if opened is not None:
                    r = close_trade(name, opened[0], opened[1], j, "qv_exit")
                    if r:
                        rows.append(r)
                    opened = None
                if new != 0:
                    opened = (j, new)
                pos = new
        if opened is not None:
            r = close_trade(name, opened[0], opened[1], None, "15:55")
            if r:
                rows.append(r)
    t = pd.DataFrame(rows, columns=COLS)
    t["bps"] = 1e4 * t["usd_share"] / t["entry"]
    t["bps_net"] = t["bps"] - COST_BPS
    return t


def load(sym, warm, hi):
    d = pd.read_csv(ROOT / "data" / "alpaca" / f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
    return d[(d.index >= warm) & (d.index < hi)]


def summary(g):
    y = g.groupby(pd.to_datetime(g.day).dt.year).bps_net.mean()
    s = g.groupby("sym").bps_net.mean() if "sym" in g else pd.Series([g.bps_net.mean()])   # absent when grouped by symbol
    return pd.Series({"n": len(g), "win%": (g.R > 0).mean(), "exp R": g.R.mean(), "bps": g.bps.mean(), "bps net": g.bps_net.mean(),
                      "model opt $": g.opt_model.mean(), "min": g.minutes.mean(), "yrs>0": f"{int((y > 0).sum())}/{len(y)}",
                      "syms>0": f"{int((s > 0).sum())}/{len(s)}"})


FMT = {"n": "{:.0f}".format, "win%": "{:.1%}".format, "exp R": "{:+.3f}".format, "bps": "{:+.2f}".format, "bps net": "{:+.2f}".format,
       "model opt $": "{:+.2f}".format, "min": "{:.0f}".format}


def dev():
    versions = {"ticks": None, **{f"atr {x}": x for x in GRID}}
    t = pd.concat([run_symbol(s, load(s, "2018-10-01", "2024-01-01"), "2019-01-01", versions) for s in SYMS], ignore_index=True)
    t.to_csv(ROOT / "research" / "qv_standalone_dev_trades.csv.gz", index=False)
    pd.set_option("display.width", 220)
    print(t.groupby("version").apply(summary, include_groups=False).to_string(formatters=FMT))
    atr_only = t[t.version != "ticks"].groupby("version").agg(n=("R", "size"), net=("bps_net", "mean"))
    ok = atr_only[atr_only.n >= 500]
    print("\nPICKED:", ok.net.idxmax() if len(ok) else "none has n >= 500")


def holdout(x):
    versions = {"ticks": None, f"atr {x}": x}
    t = pd.concat([run_symbol(s, load(s, "2023-10-01", "2100-01-01"), "2024-01-01", versions) for s in SYMS], ignore_index=True)
    out = ROOT / "research" / "qv_standalone_holdout_trades.csv"
    pd.set_option("display.width", 220)
    print(t.groupby("version").apply(summary, include_groups=False).to_string(formatters=FMT), flush=True)
    from forward_ledger import price_options
    client = optreal.Client()
    try:
        t = price_options(t, client, label="holdout ")
    finally:
        t.to_csv(out, index=False)
    ok = t[t.opt_status == "ok"].copy()
    for c in ("opt_net", "opt_gross", "opt_in"):
        ok[c] = ok[c].astype(float)
    print("\noption price status:", t.opt_status.fillna("pending").value_counts().to_dict())

    def real(g):
        return pd.Series({"n": len(g), "real gross $": g.opt_gross.mean(), "real net $": g.opt_net.mean(), "median net $": g.opt_net.median(),
                          "model $": g.opt_model.mean(), "premium $": 100 * g.opt_in.mean()})

    print("\nREAL option prints, same trades:")
    print(ok.groupby("version").apply(real, include_groups=False).round(2).to_string())
    print("\nby symbol:")
    print(ok.groupby(["version", "sym"]).apply(real, include_groups=False).round(2).to_string())
    print("\nstock by symbol:")
    print(t.groupby(["version", "sym"]).apply(summary, include_groups=False).to_string(formatters=FMT))


if __name__ == "__main__":
    if sys.argv[1] == "dev":
        dev()
    else:
        holdout(float(sys.argv[2]))
