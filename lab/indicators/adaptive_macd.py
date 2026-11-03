"""Adaptive MACD Final (Inflection-Filtered) — Joyeb's indicator, Python port.

Original Pine v5: pine/adaptive_macd_final.pine. Faithful to the Pine logic:
MACD(12,26,9, EMA), slope = MACD - MACD[1], curve = slope - slope[1], ATR(14)-scaled thresholds,
RSI(14) vs its SMA(9) "divergence" filter.
Signals the original draws:
  - MACD cross up / down            (BUY / SELL labels)
  - strong_rise / strong_fall       (arrows; hidden when RSI is diverging)
  - buy_confirm / sell_confirm      ("BUY (→0) ✅" / "SELL (→0) ❌": strong move + slope decelerating)
  - convexity / inflection markers
"""
import numpy as np
import pandas as pd

DEFAULTS = {"fast": 12, "slow": 26, "signal_len": 9, "atr_len": 14, "slope_mult": 0.5, "strong_curve_mult": 0.2,
            "inflection_mult": 0.1, "rsi_len": 14, "rsi_ma_len": 9, "rsi_diff_threshold": 6.5,
            "mode": "cross"}   # signal(): "cross" = MACD/signal crosses, "confirm" = BUY(→0)/SELL(→0)
GRID = {"mode": ["cross", "confirm"]}
PANE = "lower"
COLORS = {"macd": "#2962FF", "signal": "#FF6D00"}


def _rma(x: pd.Series, n: int) -> pd.Series:
    """Pine ta.rma: SMA seed then Wilder smoothing."""
    v = x.to_numpy(float); out = np.full(len(v), np.nan)
    ok = np.where(~np.isnan(v))[0]
    if len(ok) >= n:
        s = ok[0] + n - 1
        out[s] = v[ok[0]:s + 1].mean()
        for i in range(s + 1, len(v)):
            out[i] = (v[i] + (n - 1) * out[i - 1]) / n
    return pd.Series(out, index=x.index)


def _ema(x: pd.Series, n: int) -> pd.Series:
    """Pine ta.ema: alpha 2/(n+1), seeded with the first value's SMA (first n values)."""
    v = x.to_numpy(float); out = np.full(len(v), np.nan)
    ok = np.where(~np.isnan(v))[0]
    if len(ok) >= n:
        s = ok[0] + n - 1
        out[s] = v[ok[0]:s + 1].mean()
        a = 2 / (n + 1)
        for i in range(s + 1, len(v)):
            out[i] = a * v[i] + (1 - a) * out[i - 1]
    return pd.Series(out, index=x.index)


def _cross_up(a, b):
    return (a > b) & (a.shift(1) <= b.shift(1))


def _cross_down(a, b):
    return (a < b) & (a.shift(1) >= b.shift(1))


def compute_all(df: pd.DataFrame, **params) -> pd.DataFrame:
    p = {**DEFAULTS, **params}
    c = df["close"]
    macd = _ema(c, p["fast"]) - _ema(c, p["slow"])
    sig = _ema(macd, p["signal_len"])
    hist = macd - sig
    slope = macd - macd.shift(1)
    curve = slope - slope.shift(1)
    pc = c.shift(1)
    tr = pd.concat([df["high"] - df["low"], (df["high"] - pc).abs(), (df["low"] - pc).abs()], axis=1).max(axis=1)
    tr.iloc[0] = df["high"].iloc[0] - df["low"].iloc[0]
    atr = _rma(tr, p["atr_len"])
    d = c.diff()
    up = _rma(d.clip(lower=0), p["rsi_len"]); dn = _rma((-d).clip(lower=0), p["rsi_len"])
    rsi = 100 - 100 / (1 + up / dn)
    rsi = rsi.where(dn != 0, 100.0)
    rsi_ma = rsi.rolling(p["rsi_ma_len"]).mean()
    rsi_div = (rsi - rsi_ma).abs() > p["rsi_diff_threshold"]
    s0, s1, s2 = slope, slope.shift(1), slope.shift(2)
    appr_up = (s0 > 0) & (s1 > 0) & (s2 > 0) & (s0.abs() < s1.abs()) & (s1.abs() < s2.abs())
    appr_dn = (s0 < 0) & (s1 < 0) & (s2 < 0) & (s0.abs() < s1.abs()) & (s1.abs() < s2.abs())
    strong_rise = (curve > atr * p["strong_curve_mult"]) & (slope > atr * p["slope_mult"])
    strong_fall = (curve < -atr * p["strong_curve_mult"]) & (slope < -atr * p["slope_mult"])
    zero = pd.Series(0.0, index=df.index)
    convex_up = _cross_up(curve, zero); convex_dn = _cross_down(curve, zero)
    slope_zero_cross = _cross_up(slope, zero) | _cross_down(slope, zero)
    infl = (convex_up | convex_dn) & (curve.abs() > atr * p["inflection_mult"]) & ~slope_zero_cross
    return pd.DataFrame({
        "macd": macd, "signal": sig, "hist": hist, "slope": slope, "curve": curve, "atr": atr, "rsi": rsi,
        "rsi_diverging": rsi_div, "approaching_zero_up": appr_up, "approaching_zero_down": appr_dn,
        "strong_rise": strong_rise, "strong_fall": strong_fall,
        "buy_confirm": strong_rise & appr_up, "sell_confirm": strong_fall & appr_dn,
        "cross_up": _cross_up(macd, sig), "cross_down": _cross_down(macd, sig),
        "convex_up": convex_up & (curve.abs() > atr * p["inflection_mult"]),
        "convex_down": convex_dn & (curve.abs() > atr * p["inflection_mult"]),
        "inflection": infl, "slope_zero_cross": slope_zero_cross,
    }, index=df.index)


def compute(df, **params):
    r = compute_all(df, **params)
    return r[["macd", "signal"]]


def _events(r, mode):
    if mode == "confirm":
        return r["buy_confirm"], r["sell_confirm"]
    return r["cross_up"], r["cross_down"]


def signal(df, **params):
    p = {**DEFAULTS, **params}
    r = compute_all(df, **params)
    up, dn = _events(r, p["mode"])
    pos = pd.Series(np.nan, index=df.index)
    pos[up.fillna(False)] = 1.0
    pos[dn.fillna(False)] = -1.0
    return pos.ffill().fillna(0.0)


def markers(df, **params):
    p = {**DEFAULTS, **params}
    r = compute_all(df, **params)
    up, dn = _events(r, p["mode"])
    rows = [(t, "buy", "BUY" if p["mode"] == "cross" else "BUY (→0)") for t in r.index[up.fillna(False)]]
    rows += [(t, "sell", "SELL" if p["mode"] == "cross" else "SELL (→0)") for t in r.index[dn.fillna(False)]]
    return pd.DataFrame(sorted(rows), columns=["time", "side", "text"])
