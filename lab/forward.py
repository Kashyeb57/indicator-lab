"""Forward ledger: the three frozen SATS + SuperSmoother rules as one importable trade list.

Why: every study so far scored a rule inside its own research script. To test the rules on NEW days
(forward data = the only fully clean data left, see PROGRESS.md) the same rules must run unchanged,
day after day, from one place. This module is that place. It changes nothing in the rules; each arm
copies the logic of the research script named below and tests/test_forward.py + research/forward_parity.py
check that it reproduces those scripts' saved holdout trades.

Arms (all on 3m bars, regular session, entry = next 1-min open after the signal bar closes):
  scalp      SATS flip kept by SuperSmoother 12/26 (turn on the flip bar or 1 before), flip bars
             09:42-15:22; exit C = 1 ATR stop, hold 30 min, out by 15:55.   research/ss_window.py
  day_start  SATS trend carried from yesterday; first of the first 2 candles whose body agrees and
             whose SuperSmoother slope agrees; exit when SATS flips against it, else 15:55.
                                                                              research/open_color.py
  open_cont  |gap| >= 2%, gap direction == carried SATS trend == direction of the first 3m close
             beyond the 09:30 candle (by 10:30); stop = that candle's other extreme; hold to 15:55.
                                                                    research/opening_continuation.py

No look-ahead: a signal uses bars up to its own close; exits use later bars only as fills.
Research only. Nothing here places an order.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import filters as F
from . import options as opt
from .indicators import sats
from .odte import atr, resample

SINGLE = {"MU", "AMD"}          # weekly options; everything else is scored as 0DTE
ARMS = ("scalp", "day_start", "open_cont")
OPEN_GAP = 0.02
DAY_START_MAX = 2
COLUMNS = ["arm", "sym", "day", "signal_time", "side", "entry_time", "entry", "atr", "stop",
           "exit_time", "exit", "exit_reason", "exit_px", "R", "minutes", "usd_share", "hit15",
           "strike_model", "opt_model"]


def half_spread(sym: str, mid: float) -> float:
    """Cost of one side of an option trade, $ per share (the lab's model, same as the research scripts)."""
    return (max(0.02, 0.015 * mid) if sym in SINGLE else opt.COSTS.get(sym, 0.015)) + opt.COMMISSION


class _Ctx:
    """Everything the three arms share for one symbol: 3m bars, SATS state, SuperSmoother, 1-min path."""

    def __init__(self, sym: str, d_all: pd.DataFrame, lo, iv_from_lo: bool = False):
        t = d_all.index.hour * 60 + d_all.index.minute
        d_all = d_all[(t >= 570) & (t < 960)]                     # regular session only
        self.sym = sym
        self.b = b = resample(d_all, 3)
        r = sats._run(b, tf_minutes=3)
        self.raw_trend = r["trend"].to_numpy()
        self.trend = np.where(r["warm"], r["trend"], 0).astype(int)
        flip = ((r["trend"] != r["trend"].shift(1)) & r["warm"]).to_numpy().copy()
        flip[:300] = False
        self.flip = flip
        self.A3 = atr(b).to_numpy()
        o_ = np.asarray(F.osc(b["close"], "ss", 12, 26), float)
        self.slope = sl = np.diff(o_, prepend=o_[0])
        self.turn_up = (sl > 0) & (np.roll(sl, 1) <= 0)
        self.turn_dn = (sl < 0) & (np.roll(sl, 1) >= 0)
        self.O3, self.H3, self.L3, self.C3 = (b[k].to_numpy(float) for k in ("open", "high", "low", "close"))
        self.day3 = b.index.normalize()
        self.m3 = np.asarray(b.index.hour * 60 + b.index.minute)
        self.lo = pd.Timestamp(lo)
        d = d_all[d_all.index >= self.lo]
        self.O, self.H, self.L, self.C = (d[k].to_numpy(float) for k in ("open", "high", "low", "close"))
        self.idx = idx = d.index
        self.day = idx.normalize()
        tod = np.asarray(idx.hour * 60 + idx.minute)
        iv_src = d["close"] if iv_from_lo else d_all["close"]
        self.iv = opt.realized_iv(iv_src).reindex(idx).ffill().to_numpy(float)
        self.mleft = opt.minutes_left_array(idx, "weekly" if sym in SINGLE else "0dte")
        self.last = pd.Series(np.arange(len(idx)))[tod <= 955].groupby(self.day[tod <= 955]).max()

    def trade(self, arm: str, j: int, s: int, mode: str, stop_px: float | None = None):
        """One trade decided at the close of 3m bar j, side s (+1 long / -1 short).
        mode: 'C' = 1 ATR stop + 30 min; 'TD' = fixed stop, hold to 15:55; 'SATS' = exit on SATS flip."""
        b_idx, idx, O, H, L, C = self.b.index, self.idx, self.O, self.H, self.L, self.C
        dec = b_idx[j] + pd.Timedelta(minutes=3)
        i = idx.searchsorted(dec)
        a = self.A3[j]
        if i >= len(idx) or self.day[i] != dec.normalize() or not (a > 0) or not np.isfinite(self.iv[i]):
            return None
        e = self.last.get(self.day[i])
        if e is None or e <= i:
            return None
        S0 = O[i]
        call = s > 0
        stop = None
        hit15 = np.nan
        if mode == "SATS":
            k_ex = None
            q = j + 1
            while q < len(b_idx) and self.day3[q] == self.day3[j]:
                if self.trend[q] != s:
                    k_ex = idx.searchsorted(b_idx[q] + pd.Timedelta(minutes=3))
                    break
                q += 1
            if k_ex is None or k_ex > e:
                k_ex, S1, reason, px = e, C[e], "15:55", "c"
            else:
                S1, reason, px = O[k_ex], "sats_flip", "o"
        else:
            if mode == "C":
                stop = S0 - s * a
                tmax = min(29, e - i)
            else:
                stop = float(stop_px)
                tmax = e - i
                if s * (S0 - stop) <= 0:                          # already beyond the stop at entry
                    return None
            sg = slice(i, e + 1)
            adv = L[sg] if call else H[sg]
            hits = np.flatnonzero((adv <= stop) if call else (adv >= stop))
            if len(hits) and hits[0] <= tmax:
                k = int(hits[0])
                k_ex = i + k
                S1 = (min(stop, O[k_ex]) if call else max(stop, O[k_ex])) if k > 0 else stop
                reason, px = "stop", "vw"
            else:
                k_ex = i + tmax
                S1 = C[k_ex]
                reason, px = ("time" if mode == "C" else "15:55"), "c"
            if mode == "C":                                       # 1.5 ATR target before the stop, in 30 min
                fav = (H[sg] - S0) / a if call else (S0 - L[sg]) / a
                kt = np.flatnonzero(fav >= 1.5)
                kt = kt[0] if len(kt) else 10 ** 6
                ks = hits[0] if len(hits) else 10 ** 6
                hit15 = float(kt < ks and kt <= tmax)
        R = s * (S1 - S0) / a
        step = opt.auto_strike_step(S0) if self.sym in SINGLE else 1.0
        K = opt.atm_strike(S0, step, 0, call)
        mi = float(opt.bs_price(S0, K, self.mleft[i], self.iv[i], call))
        pi = mi + half_spread(self.sym, mi)
        mo = float(opt.bs_price(S1, K, max(self.mleft[k_ex] - 1, 0.5), self.iv[i], call))
        po = max(mo - half_spread(self.sym, mo), 0)
        return {"arm": arm, "sym": self.sym, "day": self.day[i], "signal_time": b_idx[j], "side": int(s),
                "entry_time": idx[i], "entry": S0, "atr": a, "stop": stop, "exit_time": idx[k_ex],
                "exit": S1, "exit_reason": reason, "exit_px": px, "R": R, "minutes": int(k_ex - i + 1),
                "usd_share": s * (S1 - S0), "hit15": hit15, "strike_model": K, "opt_model": 100 * (po - pi)}

    # ---- the three arms -------------------------------------------------------------------------
    def scalp_signals(self, lo=9 * 60 + 42, hi=15 * 60 + 22):
        """(3m bar index, side) of every chart-rule signal whose bar starts lo..hi (New York minutes).
        Shared with paperbot (which passes the whole session and applies its own hours), so live = research."""
        n = np.arange(len(self.b))
        si = n[self.flip & (self.m3 >= lo) & (self.m3 <= hi)]
        out = []
        for f in si:
            s = int(self.raw_trend[f])
            turn = self.turn_up if s > 0 else self.turn_dn
            if turn[f] or (f >= 1 and turn[f - 1]):               # turn on the flip bar or 1 before
                out.append((int(f), s))
        return out

    def scalp(self):
        out = []
        for f, s in self.scalp_signals():
            tr = self.trade("scalp", f, s, "C")
            if tr:
                out.append(tr)
        return out

    def _first_bars(self):
        first = pd.Series(np.arange(len(self.b))).groupby(self.day3).min()
        for dd, f in first.items():
            if dd < self.lo.normalize() or f < 1 or self.m3[f] != 570 or self.day3[f - 1] == dd:
                continue
            yield dd, int(f)

    def day_start(self):
        out = []
        for dd, f in self._first_bars():
            s = int(self.trend[f - 1])
            if s == 0:
                continue
            j = f
            while j < len(self.b) and self.day3[j] == dd and j - f < DAY_START_MAX and self.m3[j] <= 630:
                body_ok = (self.C3[j] < self.O3[j]) if s < 0 else (self.C3[j] > self.O3[j])
                if body_ok and np.sign(self.slope[j]) == s:
                    tr = self.trade("day_start", j, s, "SATS")
                    if tr:
                        out.append(tr)
                    break
                j += 1
        return out

    def open_cont(self):
        out = []
        for dd, f in self._first_bars():
            gap = self.O3[f] / self.C3[f - 1] - 1
            carried = self.trend[f - 1]
            H1, L1 = self.H3[f], self.L3[f]
            j, sig, side = f + 1, None, 0
            while j < len(self.b) and self.day3[j] == dd and self.m3[j] <= 630:
                if self.C3[j] < L1:
                    sig, side = j, -1
                    break
                if self.C3[j] > H1:
                    sig, side = j, 1
                    break
                j += 1
            if sig is None or not (abs(gap) >= OPEN_GAP and np.sign(gap) == carried == side):
                continue
            tr = self.trade("open_cont", sig, side, "TD", stop_px=(H1 if side < 0 else L1))
            if tr:
                out.append(tr)
        return out


class TfCtx:
    """The chart rule's signal on other candle sizes (Joyeb 2026-12-15: 5-minute). Same steps as _Ctx:
    SATS flip kept by a SuperSmoother 12/26 turn on the flip bar or 1 before, ATR of the same candles.
    Moved here from research/bot_filters.py so the paper bot and the research share it."""
    scalp_signals = _Ctx.scalp_signals

    def __init__(self, d, tf):
        t = d.index.hour * 60 + d.index.minute
        self.b = b = resample(d[(t >= 570) & (t < 960)], tf)
        r = sats._run(b, tf_minutes=tf)
        self.raw_trend = r["trend"].to_numpy()
        flip = ((r["trend"] != r["trend"].shift(1)) & r["warm"]).to_numpy().copy()
        flip[:300] = False
        self.flip = flip
        self.A3 = atr(b).to_numpy()
        o_ = np.asarray(F.osc(b["close"], "ss", 12, 26), float)
        sl = np.diff(o_, prepend=o_[0])
        self.turn_up = (sl > 0) & (np.roll(sl, 1) <= 0)
        self.turn_dn = (sl < 0) & (np.roll(sl, 1) >= 0)
        self.m3 = np.asarray(b.index.hour * 60 + b.index.minute)

    def twin_signals(self):
        """(bar index, side) of the chart's two-colour triangles (sats-brain overlay 'both', Joyeb 2026-12-17): a
        scalp signal whose Ultimate Smoother 12/26 also turned the same way on the bar or 1 before."""
        o_ = np.asarray(F.osc(self.b["close"], "us", 12, 26), float)
        sl = np.diff(o_, prepend=o_[0])
        up, dn = (sl > 0) & (np.roll(sl, 1) <= 0), (sl < 0) & (np.roll(sl, 1) >= 0)
        out = []
        for j, s in self.scalp_signals(0, 24 * 60):
            u = up if s > 0 else dn
            if u[j] or (j >= 1 and u[j - 1]):
                out.append((j, s))
        return out


def run_symbol(sym: str, d_all: pd.DataFrame, lo, arms=ARMS, iv_from_lo: bool = False) -> pd.DataFrame:
    """All trades of the chosen arms for one symbol.
    d_all = 1-min bars (New York time, naive index) INCLUDING warm-up history before `lo`;
    only trades entered at or after `lo` are returned. iv_from_lo=True copies the research scripts
    (their volatility estimate started at `lo`); leave it False for forward use."""
    ctx = _Ctx(sym, d_all, lo, iv_from_lo=iv_from_lo)
    rows = []
    for arm in arms:
        rows += getattr(ctx, arm)()
    out = pd.DataFrame(rows, columns=COLUMNS)
    return out.sort_values(["entry_time", "arm"], kind="stable").reset_index(drop=True)
