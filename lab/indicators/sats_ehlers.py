"""SATS + Ehlers (audio-style) filter oscillator — a separate, new indicator (sats_macd is unchanged).

Price pane : SATS line; SATS BUY/SELL shown ONLY when the filter oscillator's slope turns the same way
             on that same bar (same rule as sats_macd, but with a low-lag DSP filter instead of EMAs).
Lower pane : the filter oscillator (blue), dashed zero line, thin yellow line at every slope turn.
Filters (lab/filters.py): ss = SuperSmoother, bw2/bw3 = 2/3-pole Butterworth, ema = classic MACD,
             bp = Ehlers bandpass (keeps cycles near `bp_period` bars).
Research: research/ehlers_filters.py (DEV 2019-2023).
"""
import numpy as np
import pandas as pd

from .. import filters as F
from . import sats

DISPLAY_NAME = "SATS + Ehlers filter (audio-style)"
DEFAULTS = {"kind": "ss", "fast": 12, "slow": 26, "period": 10, "poles": 2, "hp": 48, "lp": 10, "delta": 0.3,
            "use_volume": 0, "use_velocity": 0, "vel_atr_min": 0.3, "vol_len": 20,
            "before": 0,   # also accept a turn this many bars BEFORE the SATS bar (&p=before:1)
            "show_skipped": 1,   # grey dot where SATS flipped but the filter dropped it (&p=show_skipped:0 to hide)
            "open_cont": 0,      # opening continuation layer (research/opening_continuation.py, passed holdout on price)
            "open_gap": 0.02,    # minimum |gap| for the OPEN signal
            "open_details": 0,   # 1 = also show 09:30 carried-trend label, first-candle lines, stop/exit labels
            "day_start": 0,      # fresh start each day: signal on the first candle whose body agrees with SATS
            "day_start_max": 2,  # look at the first N candles of the day (2 = 09:30 or 09:33)
            "day_start_ss": 1}   # also require the SuperSmoother slope to point the same way
SKIP_COLOR = "#787B86"
# optional extra checks (URL): &p=use_volume:1  (bar volume > vol_len-bar average)
#                              &p=use_velocity:1 (EMA-9 velocity > vel_atr_min ATR in the signal direction)
GRID = {"kind": ["ema", "ss", "bw2", "bw3", "lp", "macd", "roof", "bp"], "poles": [1, 2, 3, 4]}
# Change settings from the address bar, e.g.  &p=kind:lp,poles:4,period:10   (24 dB/oct low-pass, cutoff 10)
#   kind: ss|bw2|bw3|ema (MACD-style fast/slow), lp (low-pass of price: period, poles 1-4 = 6/12/18/24 dB/oct),
#         macd (fast/slow at poles), roof (high-pass hp + SuperSmoother lp), bp (bandpass period, delta = bandwidth)
PANE = "price"
PANE_SPLIT = 0.58
LINE_PANES = {k: "lower" for k in ("turn", "zero", "osc")}
LINE_TYPES = {"turn": "vline"}
LINE_STYLES = {"zero": 2, "open_hi": 2, "open_lo": 2}
LINE_WIDTHS = {"zero": 1}
COLORS = {**sats.COLORS, "osc": "#2962FF", "turn": "#FFEB3B", "zero": "rgba(120,123,134,0.5)",
          "open_hi": "rgba(255,152,0,0.55)", "open_lo": "rgba(255,152,0,0.55)"}
OPEN_COLOR, CARRY_COLOR = "#FF9800", "#B0BEC5"


def _open_layer(df, **params):
    """Opening continuation (passed the 2024+ holdout on price, NOT on options):
    09:30 label = SATS trend carried from yesterday + gap %; first 3m candle high/low as dashed lines;
    OPEN signal = |gap| >= open_gap, gap direction == carried SATS trend, and a 3m bar (09:33-10:30 start)
    CLOSES beyond the first candle in that direction. Stop = first candle's other extreme; exit 15:55."""
    p = {**DEFAULTS, **params}
    n = len(df); idx = df.index
    hi = np.full(n, np.nan); lo = np.full(n, np.nan)
    col = np.array([COLORS["open_hi"]] * n, dtype=object)
    pos = np.zeros(n); marks = []
    if n < 3 or (idx[1] - idx[0]) >= pd.Timedelta(hours=1):
        return hi, lo, col, pos, marks
    r = sats._run(df)
    tr = np.where(r["warm"], r["trend"], 0).astype(int)
    o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    day = idx.normalize(); mins = idx.hour * 60 + idx.minute
    newday = np.r_[True, day[1:] != day[:-1]]
    for f in np.flatnonzero(newday & (mins == 570)):
        if f < 1:
            continue
        end = f
        while end + 1 < n and day[end + 1] == day[f]:
            end += 1
        hi[f:end + 1] = h[f]; lo[f:end + 1] = l[f]; col[f] = "rgba(0,0,0,0)"   # no connector between days
        gap = o[f] / c[f - 1] - 1; car = int(tr[f - 1])
        word = {1: "LONG", -1: "SHORT"}.get(car, "FLAT")
        if p["open_details"]:
            marks.append((idx[f], "buy" if car == 1 else "sell",
                          f"{'▲' if car == 1 else '▼' if car == -1 else '•'} SATS carried {word} · gap {gap:+.1%}", CARRY_COLOR))
        if car == 0 or abs(gap) < p["open_gap"] or np.sign(gap) != car:
            continue
        for j in range(f + 1, end + 1):
            if mins[j] > 630:
                break
            if (car == -1 and c[j] < l[f]) or (car == 1 and c[j] > h[f]):
                if p["open_details"]:
                    marks.append((idx[j], "sell" if car == -1 else "buy", "OPEN ▼" if car == -1 else "OPEN ▲", OPEN_COLOR))
                else:   # simple: looks like a normal SATS label
                    marks.append((idx[j], "sell" if car == -1 else "buy", "SELL open" if car == -1 else "BUY open", None))
                stop = h[f] if car == -1 else l[f]
                k, ex = j + 1, None
                while k <= end:
                    if (car == -1 and h[k] >= stop) or (car == 1 and l[k] <= stop):
                        ex = (k, "OPEN STOP"); break
                    if mins[k] + 3 >= 955:
                        ex = (k, "OPEN EXIT 15:55"); break
                    k += 1
                pos[j:(ex[0] if ex else end + 1)] = car
                if ex and p["open_details"]:
                    marks.append((idx[ex[0]], "buy" if car == -1 else "sell", ex[1], OPEN_COLOR))
                break
    return hi, lo, col, pos, marks
NOTE = ("SATS BUY/SELL shown only when the SuperSmoother turns the same way on that bar. Grey dot = SATS flipped "
        "but the filter dropped it (signal goes FLAT if it was against your position). "
        "Lower pane = filter oscillator, thin yellow line = its slope turn.")


FILTER_KEYS = ("kind", "fast", "slow", "period", "poles", "hp", "lp", "delta")


def _osc(df, **params):
    p = {k: v for k, v in {**DEFAULTS, **params}.items() if k in FILTER_KEYS}
    kind = p.pop("kind")
    return F.design(df["close"], kind, **p)


def _turns(df, **params):
    o = _osc(df, **params)
    sl = o.diff()
    up = (sl > 0) & (sl.shift(1) <= 0)
    dn = (sl < 0) & (sl.shift(1) >= 0)
    return o, up.fillna(False), dn.fillna(False)


def compute(df: pd.DataFrame, **params) -> pd.DataFrame:
    out = sats.compute(df)
    o, up, dn = _turns(df, **params)
    out["turn"] = o.where(up | dn)
    out["zero"] = 0.0
    out["osc"] = o
    if {**DEFAULTS, **params}["open_cont"] and {**DEFAULTS, **params}["open_details"]:
        hi, lo, col, _, _ = _open_layer(df, **params)
        out["open_hi"] = hi; out["open_hi_color"] = col
        out["open_lo"] = lo; out["open_lo_color"] = col
    return out


def _kept_events(df, **params):
    r, ev = sats._signals(df)
    if not len(ev):
        return ev
    _, up, dn = _turns(df, **params)
    p = {**DEFAULTS, **params}
    k = int(p["before"]) + 1
    if k > 1:   # turn on the SATS bar or up to `before` bars earlier (no look-ahead: only past bars)
        up = up.astype(float).rolling(k, min_periods=1).max() > 0
        dn = dn.astype(float).rolling(k, min_periods=1).max() > 0
    t = ev["trend"].to_numpy()
    ok = np.where(t == 1, up.reindex(ev.index).to_numpy(), dn.reindex(ev.index).to_numpy()).astype(bool)
    if p["use_volume"]:
        v = df["volume"]
        ok &= (v > v.rolling(int(p["vol_len"])).mean()).reindex(ev.index).fillna(False).to_numpy()
    if p["use_velocity"]:
        c = df["close"]; e9 = c.ewm(span=9, adjust=False).mean(); pc = c.shift(1)
        tr = pd.concat([df["high"] - df["low"], (df["high"] - pc).abs(), (df["low"] - pc).abs()], axis=1).max(axis=1)
        vel = ((e9 - e9.shift(2)) / 2) / tr.ewm(alpha=1 / 14, adjust=False).mean()
        ok &= (t * vel.reindex(ev.index).fillna(0).to_numpy()) > p["vel_atr_min"]
    return ev[ok]


def _day_start_events(df, **params):
    """Fresh start each day (Joyeb 11-05): s = SATS trend carried from the last bar before 09:30.
    Signal on the first of the first `day_start_max` candles whose BODY points with s (red for SHORT,
    green for LONG) and, if day_start_ss, whose SuperSmoother slope points with s.
    Research: research/open_color.py ('up to 2 candles' + 'SS slope agrees', SATS exit):
    DEV +0.161 R, holdout +0.110 R (price edge held); options -0.79 / -6.15 USD per trade."""
    p = {**DEFAULTS, **params}
    n = len(df); idx = df.index
    if n < 3 or (idx[1] - idx[0]) >= pd.Timedelta(hours=1):
        return []
    r = sats._run(df)
    tr = np.where(r["warm"], r["trend"], 0).astype(int)
    o, c = df["open"].to_numpy(float), df["close"].to_numpy(float)
    osc, _, _ = _turns(df, **{k: v for k, v in p.items() if k in ("kind", "fast", "slow", "period", "poles", "hp", "lp", "delta")})
    slope = osc.diff().to_numpy()
    day = idx.normalize(); mins = idx.hour * 60 + idx.minute
    newday = np.r_[True, day[1:] != day[:-1]]
    out = []
    for f in np.flatnonzero(newday & (mins == 570)):
        if f < 1 or tr[f - 1] == 0:
            continue
        s = int(tr[f - 1])
        for j in range(f, min(f + int(p["day_start_max"]), n)):
            if day[j] != day[f]:
                break
            body = (c[j] < o[j]) if s < 0 else (c[j] > o[j])
            ss_ok = (not p["day_start_ss"]) or (np.sign(slope[j]) == s)
            if body and ss_ok:
                out.append((idx[j], s))
                break
    return out


def _all_events(df, **params):
    """All SATS flips with a 'kept' flag (kept = passed the filter)."""
    r, ev = sats._signals(df)
    kept = set(_kept_events(df, **params).index) if len(ev) else set()
    return ev.assign(kept=[t in kept for t in ev.index])


def signal(df: pd.DataFrame, **params) -> pd.Series:
    """Kept signal -> LONG/SHORT. A DROPPED SATS flip against the current position -> FLAT
    (the trend we were following is over even though the new direction wasn't confirmed)."""
    ev = _all_events(df, **params)
    items = list(zip(ev.index, ev["trend"].to_numpy(), ev["kept"].to_numpy()))
    if {**DEFAULTS, **params}["day_start"]:
        items += [(t, s, True) for t, s in _day_start_events(df, **params)]
        items.sort(key=lambda x: x[0])
    pos = pd.Series(np.nan, index=df.index)
    cur = 0
    for t, tr, k in items:
        if k:
            cur = int(tr)
        elif cur != 0 and int(tr) != cur:
            cur = 0
        pos.loc[t] = cur
    pos = pos.ffill().fillna(0.0)
    if {**DEFAULTS, **params}["open_cont"]:     # an active OPEN trade overrides the SATS position
        op = _open_layer(df, **params)[3]
        pos = pd.Series(np.where(op != 0, op, pos.to_numpy()), index=df.index)
    return pos


def markers(df: pd.DataFrame, **params) -> pd.DataFrame:
    p = {**DEFAULTS, **params}
    ev = _all_events(df, **params)
    if not p["show_skipped"]:
        ev = ev[ev["kept"]]
    t = ev["trend"].to_numpy()
    out = pd.DataFrame({
        "time": ev.index,
        "side": np.where(t == 1, "buy", "sell"),
        "text": [(("BUY " if tr == 1 else "SELL ") + f"{s:.0f}") if k else ""
                 for tr, s, k in zip(t, ev["score"], ev["kept"])],
        "color": [None if k else SKIP_COLOR for k in ev["kept"]],
    })
    if p["day_start"]:
        ds = _day_start_events(df, **params)
        if ds:
            out = pd.concat([out, pd.DataFrame([(t, "buy" if s == 1 else "sell", "BUY day" if s == 1 else "SELL day", None)
                                                for t, s in ds], columns=["time", "side", "text", "color"])], ignore_index=True)
    if p["open_cont"]:
        om = _open_layer(df, **params)[4]
        if om:
            out = pd.concat([out, pd.DataFrame(om, columns=["time", "side", "text", "color"])], ignore_index=True)
    return out.sort_values("time", kind="stable").reset_index(drop=True)
