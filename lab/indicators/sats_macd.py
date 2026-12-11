"""SATS + Adaptive MACD on one chart, drawn like Joyeb's TradingView setup (his Inputs + Style screenshots).

Price pane : SATS SuperTrend line + SATS BUY/SELL labels (same as the 'sats' indicator).
Lower pane : Adaptive MACD Final, Inputs: 12/26/close/9, EMA/EMA, ATR 14, slope 0.5, strong curve 0.2,
             inflection 0.065, RSI 14 / MA 9 / diff 6.5.
             Style (as in his screenshots):
               MACD Cross Up (BUY)    green triangle up, pane bottom  + green background on that bar
               MACD Cross Down (SELL) red triangle down, pane top     + red background on that bar
               False Strong Signal    OFF (unchecked)
               Convex Up / Down       green / pink square on the MACD line
               False Convexity (RSI)  red diamond on the MACD line (drawn as a red dot: the chart has no diamond)
               Inflection Point       cross, green (curve > 0) / white (drawn as small dots: no cross shape)
               Slope Zero Cross       yellow COLUMNS (histogram style) from 0 to the MACD value
               Histogram              4 colours (transparent, like his swatches)
               MACD blue, Signal orange, dashed grey zero line
             Labels the Pine always draws: strong rise/fall arrows (hidden when RSI diverging),
             "BUY (→0) ✅" / "SELL (→0) ❌".
Signals/position follow SATS.
"""
import numpy as np
import pandas as pd

from . import adaptive_macd, sats

DISPLAY_NAME = "SATS + Adaptive MACD (slope turns)"
DEFAULTS = {"fast": 12, "slow": 26, "signal_len": 9, "atr_len": 14, "slope_mult": 0.5, "strong_curve_mult": 0.2,
            "inflection_mult": 0.065, "rsi_len": 14, "rsi_ma_len": 9, "rsi_diff_threshold": 6.5}
GRID = {}
PANE = "price"
PANE_SPLIT = 0.58          # lower pane starts 58% down the chart
# draw order = column order in compute()
LINE_PANES = {k: "lower" for k in ("bg", "hist", "slope_x", "zero", "macd", "signal", "edge_lo", "edge_hi")}
LINE_SCALES = {"bg": "oscbg", "edge_lo": "oscbg", "edge_hi": "oscbg"}   # 0..1 scale filling the lower pane
LINE_TYPES = {"bg": "histogram", "hist": "histogram", "slope_x": "vline"}   # vline = thin line from 0 to value
SLOPE_LOOKBACK = 0   # SATS BUY kept only if MACD slope crossed UP on that SAME bar (SELL: crossed DOWN)
LINE_STYLES = {"zero": 2}  # dashed
LINE_WIDTHS = {"zero": 1}
COLORS = {**sats.COLORS, "macd": "#2962FF", "signal": "#FF6D00", "slope_x": "#FFEB3B",
          "zero": "rgba(120,123,134,0.5)", "edge_lo": "rgba(0,0,0,0)", "edge_hi": "rgba(0,0,0,0)"}
GREEN, RED = "rgba(76,175,80,0.85)", "rgba(242,54,69,0.85)"
NOTE = ("SATS BUY/SELL shown only when the MACD slope turned the same way on that same bar. "
        "Lower pane = your Adaptive MACD (TradingView inputs + style). Yellow line = slope zero cross. "
        "Squares = convex up/down, red dot = false convexity, small green/white dots = inflection.")


def _macd(df, **params):
    p = {k: v for k, v in {**DEFAULTS, **params}.items() if k in adaptive_macd.DEFAULTS}
    return adaptive_macd.compute_all(df, **p)


def compute(df: pd.DataFrame, **params) -> pd.DataFrame:
    out = sats.compute(df)
    m = _macd(df, **params)
    up, dn = m["cross_up"].fillna(False), m["cross_down"].fillna(False)
    out["bg"] = np.where(up | dn, 1.0, np.nan)                       # bgcolor(..., 85) on cross bars
    out["bg_color"] = np.where(up, "rgba(76,175,80,0.15)", "rgba(242,54,69,0.15)")
    h, hp = m["hist"], m["hist"].shift(1)
    out["hist"] = h
    out["hist_color"] = np.where(h >= 0, np.where(hp < h, "rgba(38,166,128,0.5)", "rgba(178,223,219,0.5)"),
                                 np.where(hp < h, "rgba(255,205,210,0.5)", "rgba(255,82,82,0.5)"))
    out["slope_x"] = m["macd"].where(m["slope_zero_cross"].fillna(False))
    out["zero"] = 0.0
    out["macd"] = m["macd"]
    out["signal"] = m["signal"]
    out["edge_lo"] = 0.04
    out["edge_hi"] = 0.96
    return out


def _kept_events(df, **params):
    """SATS signals that the MACD slope supports: a same-direction slope zero cross on the signal bar
    or within the previous SLOPE_LOOKBACK bars. Unsupported SATS signals are dropped."""
    r, ev = sats._signals(df)
    if not len(ev):
        return ev
    sl = _macd(df, **params)["slope"]
    k = SLOPE_LOOKBACK + 1
    up = ((sl > 0) & (sl.shift(1) <= 0)).astype(float).rolling(k, min_periods=1).max() > 0
    dn = ((sl < 0) & (sl.shift(1) >= 0)).astype(float).rolling(k, min_periods=1).max() > 0
    t = ev["trend"].to_numpy()
    ok = np.where(t == 1, up.reindex(ev.index).to_numpy(), dn.reindex(ev.index).to_numpy())
    return ev[ok.astype(bool)]


def signal(df: pd.DataFrame, **params) -> pd.Series:
    """Stop-and-reverse on the SATS signals the MACD slope supports."""
    ev = _kept_events(df, **params)
    pos = pd.Series(np.nan, index=df.index)
    pos.loc[ev.index] = ev["trend"].astype(float).to_numpy()
    return pos.ffill().fillna(0.0)


def markers(df: pd.DataFrame, **params) -> pd.DataFrame:
    ev = _kept_events(df, **params)
    return pd.DataFrame({
        "time": ev.index,
        "side": np.where(ev["trend"] == 1, "buy", "sell"),
        "text": [("BUY " if t == 1 else "SELL ") + f"{s:.0f}" for t, s in zip(ev["trend"], ev["score"])],
    })


def osc_markers(df: pd.DataFrame, **params) -> pd.DataFrame:
    """Lower-pane markers: (time, series, color, text, position, shape, size)."""
    m = _macd(df, **params)
    b = lambda c: m[c].fillna(False).astype(bool)
    rsi_div = b("rsi_diverging")
    false_strong = (b("strong_rise") | b("strong_fall")) & rsi_div
    convex = b("convex_up") | b("convex_down")              # already |curve| > inflection threshold
    false_conv = convex & rsi_div
    rows = []

    def add(mask, series, color, text="", position="inBar", shape="circle", size=0.5):
        rows.extend((t, series, color, text, position, shape, size) for t in m.index[mask])

    add(b("cross_up"), "edge_lo", GREEN, shape="arrowUp", size=1)            # triangle up, bottom
    add(b("cross_down"), "edge_hi", RED, shape="arrowDown", size=1)          # triangle down, top
    add(b("strong_rise") & ~false_strong, "macd", "rgba(76,175,80,0.75)", position="belowBar", shape="arrowUp", size=0.6)
    add(b("strong_fall") & ~false_strong, "macd", "rgba(255,82,82,0.75)", position="aboveBar", shape="arrowDown", size=0.6)
    add(b("buy_confirm"), "macd", "#00E676", "BUY (→0) ✅", "belowBar", "arrowUp", 1)
    add(b("sell_confirm"), "macd", "#FF5252", "SELL (→0) ❌", "aboveBar", "arrowDown", 1)
    add(b("convex_up") & ~false_conv, "macd", "#4CAF50", shape="square", size=0.6)
    add(b("convex_down") & ~false_conv, "macd", "#E91E63", shape="square", size=0.6)
    add(false_conv, "macd", "#F23645", size=0.9)                             # diamond -> dot
    infl = b("inflection")
    add(infl & (m["curve"] > 0), "macd", "#4CAF50", size=0.3)               # cross -> small dot
    add(infl & (m["curve"] <= 0), "macd", "#FFFFFF", size=0.3)
    return pd.DataFrame(sorted(rows, key=lambda r: r[0]),
                        columns=["time", "series", "color", "text", "position", "shape", "size"])
