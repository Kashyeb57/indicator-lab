"""The paper bot rule with filters from the most downloaded SSRN papers for "TRADING STRATEGY FILTERS" (Joyeb 2026-12-19).

Our own filters dropped (S/D zones, volume). Base rule = paperbot/bot.py since 2026-12-19: 5m two-colour SATS-SS
triangle from 8:30 CT, exits on 5m candles (close past 1 ATR of the signal candle, SATS against, cutoff 2:20 options /
2:55 stock), no time limit, no take profit, close stop. Each filter alone, using only bars closed before the entry.
SSRN sorted by downloads (2026-12-19): #1 151 Trading Strategies (a catalogue) and #3 Gatev et al. pairs trading (a two-
stock spread rule) have no one-stock intraday filter, so the next papers that do (#6, #9) fill the five.
  #2 Zarattini, Barbon, Aziz, A Profitable Day Trading Strategy (Stocks in Play): Relative Volume = volume of the
     9:30-9:35 ET bar / mean of that bar over the prior 14 days, trade only on days with RVOL >= 100%.
  #4 Zarattini, Aziz, Can Day Trading Really Be Profitable? (5m ORB): longs only if the first 5m candle closed up,
     shorts only if it closed down, no trades on a doji.
  #5 Zarattini, Aziz, VWAP The Holy Grail: longs only above the session VWAP, shorts only below.
  #6 Zarattini, Aziz, Barbon, Beat the Market (noise area): sigma(HH:MM) = mean over 14 prior days of
     |close(HH:MM) / open(9:30) - 1|; UB = max(open, prior close) * (1 + sigma), LB = min(...) * (1 - sigma);
     longs only above UB, shorts only below LB.
  #9 Griffioen, Technical Analysis in Financial Markets (Alexander's x% filter rule): trend turns up once a 5m close
     is x% above the lowest close since it turned down, and down the other way; trade only with it. His grid is for
     daily data, so x = 0.5%, 1% and 2% are all shown.
px = last 1m close before the entry. VWAP uses (H+L+C)/3 of regular-hours 1m bars. Volume is Alpaca's (IEX recent).
Usage: python research/bot_5m_papers.py  -> research/bot_5m_papers.txt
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

MIN = pd.Timedelta(minutes=1)


def alexander(c, x):
    """+1 / -1 trend after each close: Alexander's filter rule (starts up)."""
    out, st, ext = np.empty(len(c)), 1, c[0]
    for i, v in enumerate(c):
        if st == 1:
            ext = max(ext, v)
            if v <= ext * (1 - x):
                st, ext = -1, v
        else:
            ext = min(ext, v)
            if v >= ext * (1 + x):
                st, ext = 1, v
        out[i] = st
    return out


def _self_check():
    assert list(alexander(np.array([100, 101, 99.9, 99, 100.1, 98]), 0.01)) == [1, 1, -1, -1, 1, -1]


def rth(d):
    t = d.index.hour * 60 + d.index.minute
    return d[(t >= 570) & (t < 960)].copy()


def noise_bands(ds):
    """#6 upper / lower noise-area boundary for each regular-hours 1m bar."""
    day = ds.index.normalize()
    tod = ds.index.hour * 60 + ds.index.minute
    g = ds.groupby(day)
    o930 = g["open"].transform("first")
    pc = g["close"].last().shift(1).reindex(day).to_numpy()            # prior session's last close
    move = (ds.close / o930 - 1).abs()
    # sigma: mean of the same minute's |move| over the 14 prior sessions
    mv = move.to_frame("m").assign(d=day, t=tod).pivot_table(index="d", columns="t", values="m")
    sig = mv.rolling(14, min_periods=10).mean().shift(1)            # IEX can skip a minute
    sig_at = sig.stack().rename("s")
    s = pd.Series(sig_at.reindex(pd.MultiIndex.from_arrays([day, tod])).to_numpy(), ds.index)
    return np.maximum(o930, pc) * (1 + s), np.minimum(o930, pc) * (1 - s)


def filtered(d, c5):
    ds = rth(d)
    day = ds.index.normalize()
    tod = ds.index.hour * 60 + ds.index.minute
    tp = (ds.high + ds.low + ds.close) / 3
    vwap = (tp * ds.volume).groupby(day).cumsum() / ds.volume.groupby(day).cumsum()
    ub, lb = noise_bands(ds)
    orb = ds[tod < 575].groupby(day[tod < 575]).agg(o=("open", "first"), c=("close", "last"), v=("volume", "sum"))
    rvol = orb.v / orb.v.rolling(14, min_periods=14).mean().shift(1)
    first = np.sign(orb.c - orb.o)
    alex = {x: pd.Series(alexander(c5.b.close.to_numpy(float), x), c5.b.index) for x in (0.005, 0.01, 0.02)}
    pos = {x: i for i, x in enumerate(c5.b.index)}
    out = {k: [] for k in ("all signals", "#2 Stocks in Play RVOL >= 100%", "#4 first 5m candle direction",
                           "#5 VWAP side", "#6 noise area breakout", "#9 filter rule 0.5%", "#9 filter rule 1%",
                           "#9 filter rule 2%")}
    for E, sd, hv in T.five_min_signals(c5)[0]:
        if E < T.LO:
            continue
        q = ds.index.searchsorted(E) - 1                               # last 1m bar closed by the entry
        k, D = ds.index[q], E.normalize()
        px = float(ds.close.iloc[q])
        sigs = {"all signals": True,
                "#2 Stocks in Play RVOL >= 100%": rvol.get(D, np.nan) >= 1,
                "#4 first 5m candle direction": first.get(D, 0) == sd,
                "#5 VWAP side": sd * (px - vwap.iloc[q]) > 0,
                "#6 noise area breakout": (px > ub.iloc[q]) if sd > 0 else (px < lb.iloc[q])}
        for x, a in alex.items():
            sigs[f"#9 filter rule {x * 100:g}%"] = a.iloc[pos[E - pd.Timedelta(minutes=5)]] == sd
        for name, ok in sigs.items():
            if ok:
                out[name].append((E, sd, hv))
        assert k.normalize() == D
    return out


def main():
    _self_check()
    BF.TODAY = T.TODAY = pd.Timestamp.now(tz="America/New_York").tz_localize(None).normalize()
    client, cache, opt, stock = OR.Client(), {}, [], []
    for sym in ("MU", "SPY"):
        d = BF.load(sym, "2023-11-01")
        c5 = TfCtx(d, 5)
        for name, sig in filtered(d, c5).items():
            for label, cut in (("stock", T.CUT["stock"]), ("options", T.CUT["options"])):
                if label == "options" and sym != "MU":
                    continue
                tr = T.simulate(sym, d, c5, sig, 570, cut, 5, None)
                if label == "stock":
                    tr = tr.assign(market=tr.side * (tr.exit - tr.entry))
                else:
                    pr = [T.price(client, r, cache, tp=False) for r in tr.to_dict("records")]
                    tr = tr[[p is not None for p in pr]].assign(market=[p["market"] for p in pr if p])
                old, new = tr[tr.day < "2026"]["market"], tr[tr.day >= "2026"]["market"]
                (opt if label == "options" else stock).append(
                    {"filter": name, "sym": sym, "signals": len(sig), **BF.summary(tr, "market"),
                     "avg 2024-25": f"{old.mean():+.2f}", "avg 2026": f"{new.mean():+.2f}",
                     "$ 2024/25/26": " ".join(f"{tr[tr.day.dt.year == y]['market'].sum():+,.0f}" for y in (2024, 2025, 2026))})
            print(sym, name, len(sig), "signals | api calls", client.calls, flush=True)
    pd.set_option("display.width", 250)
    print(f"\n== MU options, 1 contract, no take profit, close stop, real prints {T.LO:%Y-%m-%d} -> {T.TODAY:%Y-%m-%d} "
          "(market = modelled half spread each side) ==")
    print(pd.DataFrame(opt).to_string(index=False))
    print("\n== Stock, 1 share ($ a share) ==")
    print(pd.DataFrame(stock).to_string(index=False))


if __name__ == "__main__":
    main()
