"""200 EMA Filtered Parabolic SAR — rebuilt from the public description (source is protected on TradingView).
Description: "Parabolic SAR with the 200 EMA to determine long and short trends. Only long signals are given when
the price is above the 200 MA and shorts when it is below. Signals are further filtered using ADX."
Joyeb's settings: EMA 7 / 21 (optional) / 200, PSAR 0.02 / 0.02 / 0.2, ADX smoothing 14, DI length 14, threshold 20.
Rules used here (best reading of the description):
  BUY  : PSAR flips BELOW price on this bar AND close > EMA200 AND ADX > threshold
  SELL : PSAR flips ABOVE price on this bar AND close < EMA200 AND ADX > threshold
  EXIT long  : PSAR flips back above price (while long)      EXIT short: PSAR flips back below price
PSAR = TradingView ta.sar (Pine reference implementation); ADX = ta.dmi (RMA smoothing).
"""
import numpy as np
import pandas as pd

DISPLAY_NAME = "200 EMA Filtered Parabolic SAR"
DEFAULTS = {"ma_fast": 7, "ma_med": 21, "ma_slow": 200, "show_21": 0, "psar_start": 0.02, "psar_inc": 0.02,
            "psar_max": 0.2, "adx_smooth": 14, "di_len": 14, "adx_threshold": 20.0}
GRID = {"adx_threshold": [0, 15, 20, 25, 30]}
PANE = "price"
LINE_TYPES = {"psar": "dots"}
COLORS = {"ema_fast": "rgba(178,181,190,0.8)", "ema_med": "#9E9D24", "ema_slow": "#F23645"}
NOTE = ("Rebuilt from the TradingView description (source is protected): BUY when Parabolic SAR flips below price, "
        "price above EMA 200 and ADX > 20; SELL mirror. EXIT when SAR flips back. Dots = SAR (green long / blue short).")


def psar(high, low, close, start=0.02, inc=0.02, mx=0.2):
    """TradingView ta.sar, line-for-line port of the Pine reference implementation. Returns (sar, is_below)."""
    h, l, c = np.asarray(high, float), np.asarray(low, float), np.asarray(close, float)
    n = len(c); out = np.full(n, np.nan); below = np.zeros(n, bool)
    result = maxmin = acc = np.nan; is_below = False
    for i in range(1, n):
        first = False
        if i == 1:
            if c[1] > c[0]:
                is_below, maxmin, result = True, h[1], l[0]
            else:
                is_below, maxmin, result = False, l[1], h[0]
            first, acc = True, start
        result = result + acc * (maxmin - result)
        if is_below:
            if result > l[i]:
                first, is_below = True, False
                result = max(h[i], maxmin); maxmin = l[i]; acc = start
        else:
            if result < h[i]:
                first, is_below = True, True
                result = min(l[i], maxmin); maxmin = h[i]; acc = start
        if not first:
            if is_below:
                if h[i] > maxmin:
                    maxmin = h[i]; acc = min(acc + inc, mx)
            else:
                if l[i] < maxmin:
                    maxmin = l[i]; acc = min(acc + inc, mx)
        if is_below:
            result = min(result, l[i - 1])
            if i > 1: result = min(result, l[i - 2])
        else:
            result = max(result, h[i - 1])
            if i > 1: result = max(result, h[i - 2])
        out[i] = result; below[i] = is_below
    return out, below


def _rma(x, n):
    v = np.asarray(x, float); out = np.full(len(v), np.nan)
    ok = np.where(~np.isnan(v))[0]
    if len(ok) >= n:
        s = ok[0] + n - 1; out[s] = np.nanmean(v[ok[0]:s + 1])
        for i in range(s + 1, len(v)):
            out[i] = (v[i] + (n - 1) * out[i - 1]) / n if not np.isnan(v[i]) else out[i - 1]
    return out


def adx(df, di_len=14, adx_smooth=14):
    """TradingView ta.dmi -> ADX."""
    h, l, c = df["high"].to_numpy(float), df["low"].to_numpy(float), df["close"].to_numpy(float)
    up = np.r_[np.nan, np.diff(h)]; down = -np.r_[np.nan, np.diff(l)]
    plus_dm = np.where((up > down) & (up > 0), up, 0.0); minus_dm = np.where((down > up) & (down > 0), down, 0.0)
    pc = np.r_[np.nan, c[:-1]]
    tr = np.nanmax(np.vstack([h - l, np.abs(h - pc), np.abs(l - pc)]), axis=0); tr[0] = h[0] - l[0]
    trur = _rma(tr, di_len)
    plus = 100 * _rma(plus_dm, di_len) / trur; minus = 100 * _rma(minus_dm, di_len) / trur
    s = plus + minus
    return pd.Series(100 * _rma(np.abs(plus - minus) / np.where(s == 0, 1, s), adx_smooth), index=df.index)


def _frame(df, **params):
    p = {**DEFAULTS, **params}
    c = df["close"]
    ema = lambda n: c.ewm(span=n, adjust=False).mean()
    sar, below = psar(df["high"], df["low"], c, p["psar_start"], p["psar_inc"], p["psar_max"])
    a = adx(df, int(p["di_len"]), int(p["adx_smooth"]))
    e200 = ema(int(p["ma_slow"]))
    below_s = pd.Series(below, index=df.index)
    flip_up = below_s & ~below_s.shift(1, fill_value=below[0])
    flip_dn = ~below_s & below_s.shift(1, fill_value=below[0])
    warm = pd.Series(np.arange(len(df)) >= int(p["ma_slow"]), index=df.index)
    buy = flip_up & (c > e200) & (a > p["adx_threshold"]) & warm
    sell = flip_dn & (c < e200) & (a > p["adx_threshold"]) & warm
    # position: enter on buy/sell, exit on the opposite SAR flip
    pos = np.zeros(len(df)); cur = 0; ex_long = np.zeros(len(df), bool); ex_short = np.zeros(len(df), bool)
    fu, fd, b_, s_ = flip_up.to_numpy(), flip_dn.to_numpy(), buy.to_numpy(), sell.to_numpy()
    for i in range(len(df)):
        if cur == 1 and fd[i]:
            cur = 0; ex_long[i] = True
        elif cur == -1 and fu[i]:
            cur = 0; ex_short[i] = True
        if b_[i]: cur = 1
        elif s_[i]: cur = -1
        pos[i] = cur
    return pd.DataFrame({"sar": sar, "below": below, "ema_fast": ema(int(p["ma_fast"])), "ema_med": ema(int(p["ma_med"])),
                         "ema_slow": e200, "adx": a, "buy": buy, "sell": sell, "exit_long": ex_long,
                         "exit_short": ex_short, "pos": pos}, index=df.index)


def compute(df: pd.DataFrame, **params) -> pd.DataFrame:
    p = {**DEFAULTS, **params}
    f = _frame(df, **params)
    out = pd.DataFrame({"psar": f["sar"], "psar_color": np.where(f["below"], "#4CAF50", "#1E3A8A")}, index=df.index)
    out["ema_fast"] = f["ema_fast"]
    if p["show_21"]:
        out["ema_med"] = f["ema_med"]
    out["ema_slow"] = f["ema_slow"]
    return out


def signal(df: pd.DataFrame, **params) -> pd.Series:
    return pd.Series(_frame(df, **params)["pos"].to_numpy(), index=df.index)


def markers(df: pd.DataFrame, **params) -> pd.DataFrame:
    f = _frame(df, **params)
    rows = [(t, "buy", "BUY", None) for t in f.index[f["buy"]]]
    rows += [(t, "sell", "SELL", None) for t in f.index[f["sell"]]]
    rows += [(t, "sell", "EXIT", "#FFFFFF") for t in f.index[f["exit_long"]]]
    rows += [(t, "buy", "EXIT", "#FFFFFF") for t in f.index[f["exit_short"]]]
    return pd.DataFrame(sorted(rows, key=lambda r: r[0]), columns=["time", "side", "text", "color"])
