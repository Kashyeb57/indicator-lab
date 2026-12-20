"""The new paper bot rule with a higher-timeframe supply / demand filter (Joyeb 2026-12-19, fixed before the run).

Base rule (paperbot/bot.py since 2026-12-19): 5m two-colour SATS-SS triangle from 8:30 CT; exits on 5m candles (close
past 1 ATR of the signal candle, SATS against, cutoff 2:20 options / 2:55 stock); no time limit, no take profit.
Zones: the S/D button's rule (src/components/Terminal/sdZones.mjs, pine/htf_supply_demand.pine) on 15m, 1H, 4H and D
candles: base 1-3 candles with body <= half the range, impulse range >= 1.5 x ATR(14) (TradingView RMA), body >= half,
close beyond the base; demand = highest base body top .. lowest low, supply = lowest body bottom .. highest high;
dropped once a candle of its timeframe closes through it; 3 per side per timeframe. Only candles CLOSED before the
signal. Candles are regular hours only (8:30-3:00 CT, the history we have), on the clock like Alpaca's (1H from the
hour, 4H from 8:00 / 12:00 New York); the site's zones also use pre/post-market candles.
"Near" a zone, with px = last 1m close before the entry and a = 1 ATR of the 5m signal candle (the stop distance):
  demand: bottom <= px <= top + a        supply: bottom - a <= px <= top
  strict: buy only near a demand zone, sell only near a supply zone (any of the four timeframes)
  loose:  skip a buy near a supply zone, skip a sell near a demand zone; everything else trades
  + vol above avg (Joyeb, same day): also require the 5m signal candle's volume above the mean of the 20 five-minute
          candles before it (the flag of research/bot_5m_twin.py), on each of the three
MU options: 1 contract on real Alpaca prints, market = the lab's half spread each side; stock: 1 share, SPY and MU.
Stop (Joyeb, same day): "close" = the bot's rule, out when a 5m candle CLOSES past the stop; "touch" = out at the next
minute's open once any 1m low (long) / high (short) reaches it. Every version is run both ways.
Usage: python research/bot_5m_sd.py  -> research/bot_5m_sd.txt
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))
import numpy as np
import pandas as pd

import bot_5m_twin as T
import bot_filters as BF
from lab import optreal as OR
from lab.forward import TfCtx

RULE = dict(k=1.5, body_max=0.5, max_base=3, keep=3)
FRAMES = (("15m", 15), ("1H", 60), ("4H", 240), ("D", 1440))


def candles(ds, minutes):
    """Regular-hours candles on the clock, indexed by CLOSE time."""
    if minutes == 1440:
        b = ds.groupby(ds.index.normalize()).agg(open=("open", "first"), high=("high", "max"), low=("low", "min"),
                                                 close=("close", "last"))
        b.index = b.index + pd.Timedelta(hours=16)
        return b
    b = ds.resample(f"{minutes}min", origin="start_day").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    b.index = b.index + pd.Timedelta(minutes=minutes)
    return b


def atr_tv(h, l, c, n=14):
    """TradingView ta.atr: RMA of the true range, seeded with the mean of the first n (tvStudies.mjs atr)."""
    tr = np.maximum.reduce([h - l, np.abs(h - np.roll(c, 1)), np.abs(l - np.roll(c, 1))])
    tr[0] = h[0] - l[0]
    out = np.full(len(tr), np.nan)
    if len(tr) >= n:
        out[n - 1] = tr[:n].mean()
        for i in range(n, len(tr)):
            out[i] = out[i - 1] + (tr[i] - out[i - 1]) / n
    return out


def zone_history(o, h, l, c, rule=RULE):
    """Active zones (dir, top, bottom) after each candle: findZones of sdZones.mjs, step by step."""
    k, body_max, max_base, keep = rule["k"], rule["body_max"], rule["max_base"], rule["keep"]
    a = atr_tv(h, l, c)
    zones, hist = [], []
    for i in range(len(c)):
        zones = [z for z in zones if not (c[i] < z[2] if z[0] == 1 else c[i] > z[1])]
        rng = h[i] - l[i]
        if rng >= k * a[i] and abs(c[i] - o[i]) >= 0.5 * rng:          # NaN ATR compares False: no zone
            n, hi, lo, bh, bl = 0, -np.inf, np.inf, -np.inf, np.inf
            for j in range(1, max_base + 1):
                if i - j < 0:
                    break
                r = h[i - j] - l[i - j]
                if not r > 0 or abs(c[i - j] - o[i - j]) > body_max * r:
                    break
                n, hi, lo = j, max(hi, h[i - j]), min(lo, l[i - j])
                bh, bl = max(bh, o[i - j], c[i - j]), min(bl, o[i - j], c[i - j])
            z = None
            if n and c[i] > o[i] and c[i] > hi:
                z = (1, bh, lo)
            elif n and c[i] < o[i] and c[i] < lo:
                z = (-1, hi, bl)
            if z:
                zones.append(z)
                same = [x for x in zones if x[0] == z[0]]
                if len(same) > keep:
                    zones.remove(same[0])
        hist.append(tuple(zones))
    return hist


def _self_check():
    """The first two cases of tests/supply-demand.test.mjs."""
    base = [[100.2, 100.8, 101, 100]] * 20
    def run(rows):
        x = np.array(base + rows, float)                               # open, close, high, low
        return zone_history(x[:, 0], x[:, 2], x[:, 3], x[:, 1])[-1]
    assert run([[100.4, 100.6, 101, 100], [100.5, 100.3, 100.9, 99.9], [100.6, 102.6, 102.7, 100.5]]) == ((1, 100.6, 99.9),)
    assert run([[100.6, 100.4, 101, 100], [100.4, 98.4, 100.5, 98.3]]) == ((-1, 101.0, 100.4),)


def filtered(sym, d, c5):
    """(all, loose, strict) signal lists, and how many zones each signal saw."""
    t = d.index.hour * 60 + d.index.minute
    ds = d[(t >= 570) & (t < 960)]
    frames = []
    for _, m in FRAMES:
        b = candles(ds, m)
        frames.append((b.index, zone_history(*(b[k].to_numpy(float) for k in ("open", "high", "low", "close")))))
    pos = {x: i for i, x in enumerate(c5.b.index)}
    C1 = ds["close"]
    base, loose, strict = [], [], []
    for E, s, hv in T.five_min_signals(c5)[0]:
        if E < T.LO:
            continue
        a, px = c5.A3[pos[E - pd.Timedelta(minutes=5)]], float(C1.iloc[C1.index.searchsorted(E) - 1])
        near = {1: False, -1: False}
        for idx, hist in frames:
            q = idx.searchsorted(E, side="right") - 1                  # last candle closed by the entry
            for dz, top, bot in (hist[q] if q >= 0 else ()):
                if (bot <= px <= top + a) if dz == 1 else (bot - a <= px <= top):
                    near[dz] = True
        base.append((E, s, hv))
        if not near[-s]:
            loose.append((E, s, hv))
        if near[s]:
            strict.append((E, s, hv))
    out = {"all signals": base, "loose (skip into a zone)": loose, "strict (only at a zone)": strict}
    out.update({f"{k.split(' (')[0]} + vol above avg": [x for x in v if x[2]] for k, v in list(out.items())})
    return out


def main():
    _self_check()
    BF.TODAY = T.TODAY = pd.Timestamp.now(tz="America/New_York").tz_localize(None).normalize()
    client, cache, opt, stock = OR.Client(), {}, [], []
    for sym in ("MU", "SPY"):
        d = BF.load(sym, "2023-11-01")
        c5 = TfCtx(d, 5)
        for (name, sig), stop in ((x, m) for x in filtered(sym, d, c5).items() for m in ("close", "touch")):
            for label, cut in (("stock", T.CUT["stock"]), ("options", T.CUT["options"])):
                if label == "options" and sym != "MU":
                    continue
                tr = T.simulate(sym, d, c5, sig, 570, cut, 5, None, touch=stop == "touch")
                if label == "stock":
                    pnl = tr.side * (tr.exit - tr.entry)
                    tr = tr.assign(market=pnl)
                else:
                    pr = [T.price(client, r, cache, tp=False) for r in tr.to_dict("records")]
                    tr = tr[[p is not None for p in pr]].assign(market=[p["market"] for p in pr if p])
                old, new = tr[tr.day < "2026"]["market"], tr[tr.day >= "2026"]["market"]
                row = {"test": name, "stop": stop, "sym": sym, "signals": len(sig), **BF.summary(tr, "market"),
                       "avg 2024-25": f"{old.mean():+.2f}", "avg 2026": f"{new.mean():+.2f}",
                       "$ 2024/25/26": " ".join(f"{tr[tr.day.dt.year == y]['market'].sum():+,.0f}" for y in (2024, 2025, 2026))}
                (opt if label == "options" else stock).append(row)
            print(sym, name, stop, len(sig), "signals | api calls", client.calls, flush=True)
    pd.set_option("display.width", 250)
    print(f"\n== MU options, 1 contract, no take profit, real prints {T.LO:%Y-%m-%d} -> {T.TODAY:%Y-%m-%d} "
          "(market = modelled half spread each side) ==")
    print(pd.DataFrame(opt).to_string(index=False))
    print("\n== Stock, 1 share ($ a share) ==")
    print(pd.DataFrame(stock).to_string(index=False))


if __name__ == "__main__":
    main()
