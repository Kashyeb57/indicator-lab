"""0DTE option scalp simulator, executed on 1-minute bars.

events: DataFrame with columns
    time   decision time (signal known at this minute; entry at this minute's OPEN)
    side   +1 = buy call, -1 = buy put
    atr    underlying ATR used for stop/target distances
One trade at a time per symbol. Exits (checked minute by minute on the underlying; stop wins ties):
    target  underlying moves tgt_atr x ATR in our favour
    stop    underlying moves stop_atr x ATR against us
    time    max_minutes after entry
    eod     15:55 hard exit (no 0DTE held into the last minutes)
Optional premium exits: prem_stop (e.g. -0.3 = -30%) / prem_target (+0.5), checked with the
option value at the bar's worst/best underlying price.
Option fills: model price (lab.options) +/- half spread, plus commission.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from . import options as opt


@dataclass
class ScalpRules:
    tgt_atr: float = 1.5
    stop_atr: float = 1.0
    max_minutes: int = 30
    prem_stop: float | None = None
    prem_target: float | None = None
    first_entry: str = "09:35"
    last_entry: str = "15:30"
    eod_exit: str = "15:55"
    otm_strikes: int = 0
    strike_step: float | None = 1.0      # None = auto (by stock price)
    expiry: str = "0dte"                 # "0dte" or "weekly" (Friday)
    half_spread_pct: float | None = None # e.g. 0.015 = half-spread is 1.5% of the premium (min $0.02)


def simulate(df1: pd.DataFrame, events: pd.DataFrame, sym: str, rules: ScalpRules = ScalpRules(),
             iv: pd.Series | None = None) -> pd.DataFrame:
    if iv is None:
        iv = opt.realized_iv(df1["close"])
    half = opt.COSTS.get(sym, 0.015) + opt.COMMISSION
    o = df1["open"].to_numpy(float); h = df1["high"].to_numpy(float)
    l = df1["low"].to_numpy(float); c = df1["close"].to_numpy(float)
    ivs = iv.reindex(df1.index).ffill().to_numpy(float)
    idx = df1.index
    tod = idx.hour * 60 + idx.minute
    fe = _hm(rules.first_entry); le = _hm(rules.last_entry); ee = _hm(rules.eod_exit)
    day = idx.normalize()
    mins_left = opt.minutes_left_array(idx, rules.expiry)

    def hs(mid):   # half spread + commission, $ per share
        if rules.half_spread_pct is None:
            return half
        return max(0.02, rules.half_spread_pct * mid) + opt.COMMISSION

    pos_of = pd.Series(np.arange(len(idx)), index=idx)
    trades = []
    busy_until = -1
    ev = events.sort_values("time")
    for _, e in ev.iterrows():
        i = pos_of.get(e["time"])
        if i is None:  # decision time not a bar (e.g. after session) -> next available bar same day
            j = idx.searchsorted(e["time"])
            if j >= len(idx) or day[j] != e["time"].normalize():
                continue
            i = j
        if i <= busy_until or not (fe <= tod[i] <= le) or not np.isfinite(ivs[i]) or not e["atr"] > 0:
            continue
        side = int(e["side"]); call = side > 0
        S0 = o[i]
        step = rules.strike_step or opt.auto_strike_step(S0)
        K = opt.atm_strike(S0, step, rules.otm_strikes, call)
        m_in = float(opt.bs_price(S0, K, mins_left[i], ivs[i], call))
        p_in = m_in + hs(m_in)
        tgt = S0 + side * rules.tgt_atr * e["atr"]
        stp = S0 - side * rules.stop_atr * e["atr"]
        mfe = mae = 0.0
        exit_i, S1, reason = None, None, None
        j = i
        while j < len(idx) and day[j] == day[i]:
            best = h[j] if call else l[j]; worst = l[j] if call else h[j]
            mfe = max(mfe, side * (best - S0)); mae = min(mae, side * (worst - S0))
            stop_hit = (worst <= stp) if call else (worst >= stp)
            tgt_hit = (best >= tgt) if call else (best <= tgt)
            if rules.prem_stop is not None:
                mv = float(opt.bs_price(worst, K, mins_left[j], ivs[i], call)); pv = mv - hs(mv)
                if pv / p_in - 1 <= rules.prem_stop:
                    stop_hit = True
            if stop_hit:
                gap = j > i and ((o[j] < stp) if call else (o[j] > stp))
                S1 = o[j] if gap else stp
                if rules.prem_stop is not None and not ((worst <= stp) if call else (worst >= stp)):
                    S1 = worst  # premium stop: conservatively at the bar's worst price
                exit_i, reason = j, "stop"; break
            if rules.prem_target is not None:
                mv = float(opt.bs_price(best, K, mins_left[j], ivs[i], call)); pv = mv - hs(mv)
                if pv / p_in - 1 >= rules.prem_target:
                    tgt_hit = True
            if tgt_hit:
                if (best >= tgt) if call else (best <= tgt):
                    gap = j > i and ((o[j] > tgt) if call else (o[j] < tgt))
                    S1 = o[j] if gap else tgt
                else:
                    S1 = c[j]   # premium target: conservatively at the close of that minute
                exit_i, reason = j, "target"; break
            if j - i + 1 >= rules.max_minutes:
                exit_i, S1, reason = j, c[j], "time"; break
            if tod[j] >= ee:
                exit_i, S1, reason = j, c[j], "eod"; break
            j += 1
        if exit_i is None:
            exit_i, S1, reason = j - 1, c[j - 1], "eod"
        # exit at the end of the exit minute -> one minute less to expiry than at its start
        m_out = float(opt.bs_price(S1, K, max(mins_left[exit_i] - 1, 0.5), ivs[i], call))
        p_out = max(m_out - hs(m_out), 0.0)
        trades.append(dict(entry_time=idx[i], exit_time=idx[exit_i], side="CALL" if call else "PUT",
                           S0=S0, S1=S1, K=K, iv=ivs[i], prem_in=p_in, prem_out=p_out,
                           ret=p_out / p_in - 1, pnl_per_contract=100 * (p_out - p_in),
                           minutes=exit_i - i + 1, reason=reason,
                           und_R=side * (S1 - S0) / (rules.stop_atr * e["atr"]),
                           mfe_atr=mfe / e["atr"], mae_atr=mae / e["atr"]))
        busy_until = exit_i
    return pd.DataFrame(trades)


def summary(trades: pd.DataFrame) -> dict:
    if trades.empty:
        return dict(trades=0)
    t = trades
    days = t["entry_time"].dt.normalize().nunique()
    daily = t.groupby(t["entry_time"].dt.normalize())["pnl_per_contract"].sum()
    gross_win = t.loc[t.pnl_per_contract > 0, "pnl_per_contract"].sum()
    gross_loss = -t.loc[t.pnl_per_contract < 0, "pnl_per_contract"].sum()
    eq = daily.cumsum()
    return dict(
        trades=len(t), trades_per_day=len(t) / max(days, 1),
        win_rate=100 * (t.ret > 0).mean(),
        avg_ret=100 * t.ret.mean(), median_ret=100 * t.ret.median(),
        avg_pnl=t.pnl_per_contract.mean(),
        profit_factor=gross_win / gross_loss if gross_loss > 0 else np.inf,
        total_pnl=t.pnl_per_contract.sum(),
        daily_sharpe=(daily.mean() / daily.std() * np.sqrt(252)) if daily.std() > 0 else 0.0,
        max_dd=(eq - eq.cummax()).min(),
        pos_days=100 * (daily > 0).mean(),
        avg_minutes=t.minutes.mean(),
    )


def _hm(s):
    hh, mm = s.split(":")
    return int(hh) * 60 + int(mm)
