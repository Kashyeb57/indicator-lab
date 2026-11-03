"""Trade simulator with stops, scale-out targets, breakeven, timeout and reversal exits.

Model (conservative, no look-ahead):
- A signal decided on bar i's close is entered at bar i+1's OPEN.
- Stop and targets are price levels; they are checked against each bar's high/low,
  starting with the entry bar. If a bar touches both the stop and a target, the STOP
  wins (we can't know the intrabar order, so assume the worse case).
- A bar that gaps through a level fills at the bar's open (worse than the level).
- Scale-out: each target closes an equal share (e.g. 3 targets -> thirds).
- An opposite signal closes what's left at the next open, and (if allowed) opens the reverse.
- Costs (fee + slippage, bps) are charged on every fill.

Returns are per bar on a constant notional of 1x equity per trade, so the output plugs
into lab.metrics like any other backtest.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .backtest import Result


@dataclass
class ExitRules:
    tp_r: tuple = (1.0, 2.0, 3.0)   # targets in R (risk multiples); () = no targets
    breakeven_after_tp1: bool = False
    timeout_bars: int = 100
    exit_on_opposite: bool = True
    reverse_on_opposite: bool = True
    long_only: bool = False
    eod_exit: bool = False           # intraday: flat at the last bar of each session
    fee_bps: float = 1.0
    slippage_bps: float = 2.0


def simulate(df: pd.DataFrame, events: pd.DataFrame, rules: ExitRules = ExitRules()) -> Result:
    """events: index = signal bar time, columns: side (+1/-1), sl (stop price).
    Optional: 'enter' (bool, False = only close opposite trades), 'tp_r' (tuple) overrides rules.tp_r."""
    o = df["open"].to_numpy(float); h = df["high"].to_numpy(float)
    l = df["low"].to_numpy(float); c = df["close"].to_numpy(float)
    n = len(df)
    idx = df.index
    cost = (rules.fee_bps + rules.slippage_bps) / 1e4

    sig_side = np.zeros(n); sig_sl = np.full(n, np.nan); sig_tp = [None] * n
    pos_of = {t: k for k, t in enumerate(idx)}
    for t, e in events.iterrows():
        k = pos_of.get(t)
        if k is None:
            continue
        enter = bool(e["enter"]) if "enter" in events.columns else True
        if not enter or (rules.long_only and e["side"] < 0):
            sig_side[k] = 2 * np.sign(e["side"])   # exit-only: closes opposite trades, opens nothing
            continue
        sig_side[k] = e["side"]; sig_sl[k] = e["sl"]
        if "tp_r" in events.columns and isinstance(e.get("tp_r"), tuple):
            sig_tp[k] = e["tp_r"]

    last_bar_of_day = np.zeros(n, dtype=bool)
    if rules.eod_exit:
        d = pd.Series(idx.normalize(), index=idx)
        last_bar_of_day = (d != d.shift(-1)).to_numpy()

    ret = np.zeros(n); held = np.zeros(n)
    trades = []
    tr = None   # open trade dict

    def close_part(frac, price, i, reason):
        nonlocal tr
        r = tr["side"] * (price / tr["ref"] - 1) * frac - frac * cost
        tr["pnl"] += tr["side"] * (price / tr["entry"] - 1) * frac - frac * cost
        tr["R"] += frac * tr["side"] * (price - tr["entry"]) / tr["risk"]
        tr["left"] -= frac
        if tr["left"] <= 1e-9:
            trades.append([idx[tr["i0"]], idx[i], "long" if tr["side"] > 0 else "short", tr["entry"], price,
                           i - tr["i0"], tr["pnl"], tr["R"], reason])
            tr = None
        return r

    for i in range(1, n):
        r_bar = 0.0
        pending = sig_side[i - 1]          # signal from previous close acts at this open

        # 1) opposite signal / exit-long signal: close remainder at this open
        if tr is not None and pending != 0 and rules.exit_on_opposite and np.sign(pending) != tr["side"]:
            r_bar += close_part(tr["left"], o[i], i, "opposite")

        # 2) open a new trade at this open
        if tr is None and pending in (1, -1):
            entry = o[i]; sl = sig_sl[i - 1]; side = int(pending)
            risk = (entry - sl) * side
            if np.isfinite(sl) and risk > 0:
                tps = sig_tp[i - 1] if sig_tp[i - 1] is not None else rules.tp_r
                tr = dict(side=side, entry=entry, ref=entry, sl=sl, risk=risk, i0=i, left=1.0, pnl=0.0, R=0.0,
                          tps=[entry + side * risk * x for x in tps], share=1.0 / max(len(tps), 1), hit=0)
                r_bar -= cost   # entry cost on full size
                tr["pnl"] -= cost

        # 3) manage the open trade inside this bar
        if tr is not None:
            side = tr["side"]
            stop_hit = (l[i] <= tr["sl"]) if side > 0 else (h[i] >= tr["sl"])
            if stop_hit:
                gap = (o[i] < tr["sl"]) if side > 0 else (o[i] > tr["sl"])
                px = o[i] if (gap and i > tr["i0"]) else tr["sl"]
                r_bar += close_part(tr["left"], px, i, "stop")
            else:
                while tr is not None and tr["hit"] < len(tr["tps"]):
                    tp = tr["tps"][tr["hit"]]
                    if (h[i] >= tp) if side > 0 else (l[i] <= tp):
                        gap = (o[i] > tp) if side > 0 else (o[i] < tp)
                        px = o[i] if (gap and i > tr["i0"]) else tp
                        last = tr["hit"] == len(tr["tps"]) - 1
                        r_bar += close_part(tr["left"] if last else tr["share"], px, i, "target")
                        if tr is not None:
                            tr["hit"] += 1
                            if tr["hit"] == 1 and rules.breakeven_after_tp1:
                                tr["sl"] = tr["entry"]
                    else:
                        break
            if tr is not None and (i - tr["i0"] >= rules.timeout_bars or (rules.eod_exit and last_bar_of_day[i])):
                r_bar += close_part(tr["left"], c[i], i, "timeout" if not last_bar_of_day[i] else "eod")
            if tr is not None:   # mark remaining to close
                r_bar += tr["side"] * (c[i] / tr["ref"] - 1) * tr["left"]
                tr["ref"] = c[i]
                held[i] = tr["side"] * tr["left"]
        ret[i] = r_bar

    if tr is not None:  # still open at the end: book at last close (already marked)
        trades.append([idx[tr["i0"]], idx[n - 1], "long" if tr["side"] > 0 else "short", tr["entry"], c[-1],
                       n - 1 - tr["i0"], tr["pnl"] + tr["side"] * (c[-1] / tr["entry"] - 1) * tr["left"],
                       tr["R"] + tr["left"] * tr["side"] * (c[-1] - tr["entry"]) / tr["risk"], "open"])

    r = pd.Series(ret, index=idx)
    cols = ["entry_time", "exit_time", "side", "entry_price", "exit_price", "bars", "return", "R", "reason"]
    return Result(equity=10_000 * (1 + r).cumprod(), returns=r, position=pd.Series(held, index=idx),
                  trades=pd.DataFrame(trades, columns=cols))
