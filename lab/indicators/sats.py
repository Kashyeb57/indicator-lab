"""Self-Aware Trend System (SATS) — Python port.

Original Pine Script v6: "Self-Aware Trend System [WillyAlgoTrader]" v1.12.0
(author: Willy | WillyAlgoTrader). Reference copy in pine/sats_v1.12.0.pine.
Ported for private research/backtesting. Check the original's licence before
publishing this port.

What it is: an adaptive SuperTrend. Band width = ATR x multiplier, where the
multiplier adapts to a Trend Quality Index (TQI: efficiency, volume/volatility,
structure, momentum persistence). A flip of the SuperTrend = a BUY/SELL signal.
Each signal gets a 0-100 "score" (display only in the original — it never filters).

Port notes
- Faithful to the Pine logic bar by bar (stateful loop), including the
  character-flip rule and the smoothed asymmetric multipliers.
- Pine's ta.atr / ta.rsi use RMA (Wilder) seeded with an SMA; we do the same.
- Self-learning auto-calibration is OFF by default in the original; not ported.
- Extra parameters (prefixed fix_) are OFF by default = original behaviour.
  They exist to test improvements; see PROGRESS.md for results.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

PRESETS = {  # atr_len, base_mult, er_len, rsi_len, sl_mult
    "Scalping":    (10, 1.5, 14, 9, 1.0),
    "Default":     (14, 2.0, 20, 14, 1.5),
    "Swing":       (21, 2.5, 30, 21, 2.0),
    "Crypto 24/7": (14, 2.8, 20, 14, 2.5),
}

DEFAULTS = {
    "preset": "Auto", "tf_minutes": None,
    "atr_len": 13, "base_mult": 2.0, "er_len": 20, "rsi_len": 14, "sl_mult": 1.5,
    "use_adaptive": True, "adapt_strength": 0.5, "atr_baseline_len": 100,
    "use_tqi": True, "quality_strength": 0.4, "quality_curve": 1.5, "mult_smooth": True,
    "use_asym": True, "asym_strength": 0.5, "use_eff_atr": True,
    "use_char_flip": True, "char_flip_min_age": 5, "char_flip_high": 0.55, "char_flip_low": 0.25,
    "w_er": 0.35, "w_vol": 0.20, "w_struct": 0.25, "w_mom": 0.20,
    "struct_len": 20, "mom_len": 10,
    "pivot_len": 3, "rsi_os": 30, "rsi_ob": 70, "rsi_lookback": 20, "vol_len": 20,
    "allow_short": True,
    # --- experimental fixes (all off = original script) ---
    "fix_score_direction": False,   # momentum/break score rewards moves WITH the signal
    "min_score": 0,                 # only act on flips scoring >= this
    "fix_no_chop_shrink": False,    # efficiency-weighted ATR can't shrink bands below 1x ATR
    "confirm_bars": 1,              # flip must hold this many closes before it counts
    "band_scale": 1.0,              # multiplies band width (1.0 = original)
}
GRID = {"min_score": [0, 25, 35, 45], "confirm_bars": [1, 2], "fix_no_chop_shrink": [False, True]}
COLORS = {"st_bull": "#00E676", "st_bear": "#FF5252"}
PANE = "price"

# Pine constants
ER_LOW, ER_HIGH = 0.25, 0.50
TQI_MULT_FLOOR, TQI_MULT_RANGE = 0.6, 0.8
ASYM_TIGHTEN_MAX, ASYM_WIDEN_MAX = 0.3, 0.4
MULT_SMOOTH_ALPHA = 0.15
BYPASS_SCORE = 12.0


# ---------------------------------------------------------------- helpers
def _rma(x: np.ndarray, n: int) -> np.ndarray:
    """Pine ta.rma: SMA seed of the first n valid values, then Wilder smoothing."""
    out = np.full(len(x), np.nan)
    valid = np.where(~np.isnan(x))[0]
    if len(valid) < n:
        return out
    start = valid[0]
    seed = start + n - 1
    out[seed] = np.mean(x[start:seed + 1])
    a = 1.0 / n
    for i in range(seed + 1, len(x)):
        out[i] = a * x[i] + (1 - a) * out[i - 1]
    return out


def _atr(h, l, c, n):
    pc = np.r_[np.nan, c[:-1]]
    tr = np.where(np.isnan(pc), h - l, np.maximum(h - l, np.maximum(np.abs(h - pc), np.abs(l - pc))))
    return _rma(tr, n)


def _rsi(c, n):
    d = np.r_[np.nan, np.diff(c)]
    up = _rma(np.where(np.isnan(d), np.nan, np.maximum(d, 0)), n)
    dn = _rma(np.where(np.isnan(d), np.nan, np.maximum(-d, 0)), n)
    with np.errstate(divide="ignore", invalid="ignore"):
        rsi = np.where(dn == 0, 100.0, np.where(up == 0, 0.0, 100 - 100 / (1 + up / dn)))
    return np.where(np.isnan(up) | np.isnan(dn), np.nan, rsi)


def _map_clamp(v, in_lo, in_hi, out_lo, out_hi):
    t = np.clip(np.where(in_hi - in_lo != 0, (v - in_lo) / (in_hi - in_lo), 0.0), 0, 1)
    return out_lo + t * (out_hi - out_lo)


def _pivots(x: np.ndarray, n: int, high: bool) -> np.ndarray:
    """Pine ta.pivothigh/pivotlow(x, n, n): value appears n bars after the pivot."""
    out = np.full(len(x), np.nan)
    for i in range(2 * n, len(x)):
        c = i - n
        left, right = x[c - n:c], x[c + 1:c + n + 1]
        if high and x[c] > left.max() and x[c] >= right.max():
            out[i] = x[c]
        if not high and x[c] < left.min() and x[c] <= right.min():
            out[i] = x[c]
    return out


def _resolve(df, p):
    tfm = p["tf_minutes"]
    if tfm is None:
        d = pd.Series(df.index).diff().median()
        tfm = d.total_seconds() / 60 if pd.notna(d) else 1440
    preset = p["preset"]
    if preset == "Auto":
        preset = "Scalping" if tfm <= 5 else ("Default" if tfm <= 240 else "Swing")
    if preset in PRESETS:
        atr_len, base_mult, er_len, rsi_len, sl_mult = PRESETS[preset]
    else:
        atr_len, base_mult, er_len, rsi_len, sl_mult = p["atr_len"], p["base_mult"], p["er_len"], p["rsi_len"], p["sl_mult"]
    return preset, atr_len, base_mult, er_len, rsi_len, sl_mult


# ---------------------------------------------------------------- core
def _run(df: pd.DataFrame, **params) -> pd.DataFrame:
    p = {**DEFAULTS, **params}
    preset, atr_len, base_mult, er_len, rsi_len, sl_mult = _resolve(df, p)
    o = df["open"].to_numpy(float); h = df["high"].to_numpy(float)
    l = df["low"].to_numpy(float); c = df["close"].to_numpy(float)
    v = df["volume"].to_numpy(float)
    n = len(c)
    S = pd.Series

    raw_atr = np.nan_to_num(_atr(h, l, c, atr_len), nan=0.0)
    base = S(raw_atr).rolling(p["atr_baseline_len"]).mean().to_numpy()
    atr_baseline = np.where(np.isnan(base), raw_atr, base)
    vol_ratio = np.where(atr_baseline != 0, raw_atr / np.where(atr_baseline == 0, 1, atr_baseline), 1.0)

    change = np.abs(c - S(c).shift(er_len).to_numpy())
    noise = S(np.abs(np.r_[np.nan, np.diff(c)])).rolling(er_len).sum().to_numpy()
    er = np.where((noise != 0) & ~np.isnan(change) & ~np.isnan(noise), change / np.where(noise == 0, 1, noise), 0.0)

    eff_factor = 0.5 + 0.5 * er
    if p["fix_no_chop_shrink"]:
        eff_factor = np.maximum(eff_factor, 1.0)
    atr_val = raw_atr * eff_factor if p["use_eff_atr"] else raw_atr

    # TQI
    tqi_er = np.clip(er, 0, 1)
    has_volume = np.maximum.accumulate((~np.isnan(v)) & (v > 0))
    vmean = S(v).rolling(p["vol_len"]).mean().to_numpy()
    vstd = S(v).rolling(p["vol_len"]).std(ddof=0).to_numpy()
    volz_raw = np.where((vstd != 0) & ~np.isnan(vstd), (v - vmean) / np.where(vstd == 0, 1, vstd), 0.0)
    tqi_vol = np.where(has_volume, _map_clamp(np.nan_to_num(volz_raw), -1, 2, 0, 1), _map_clamp(vol_ratio, 0.6, 1.8, 0, 1))
    shi = S(h).rolling(p["struct_len"]).max().to_numpy()
    slo = S(l).rolling(p["struct_len"]).min().to_numpy()
    rng = shi - slo
    price_pos = np.where((rng != 0) & ~np.isnan(rng), (c - slo) / np.where(rng == 0, 1, rng), 0.5)
    tqi_struct = np.clip(np.abs(price_pos - 0.5) * 2, 0, 1)
    m = p["mom_len"]
    wchg = c - S(c).shift(m).to_numpy()
    upm = np.nan_to_num(S((c > np.r_[np.nan, c[:-1]]).astype(float)).rolling(m).sum().to_numpy())
    dnm = np.nan_to_num(S((c < np.r_[np.nan, c[:-1]]).astype(float)).rolling(m).sum().to_numpy())
    tqi_mom = np.where(wchg > 0, upm / m, np.where(wchg < 0, dnm / m, 0.0))
    wsum = p["w_er"] + p["w_vol"] + p["w_struct"] + p["w_mom"] or 1.0
    tqi = (tqi_er * p["w_er"] + tqi_vol * p["w_vol"] + tqi_struct * p["w_struct"] + tqi_mom * p["w_mom"]) / wsum \
        if p["use_tqi"] else np.full(n, 0.5)
    tqi = np.clip(tqi, 0, 1)

    # multipliers
    legacy = 1 + p["adapt_strength"] * (0.5 - er) if p["use_adaptive"] else np.ones(n)
    q = p["quality_strength"]
    qdev = np.power(1 - tqi, p["quality_curve"]) if p["use_tqi"] else np.full(n, 0.5)
    tqi_mult = 1 - q + q * (TQI_MULT_FLOOR + TQI_MULT_RANGE * qdev)
    sym = base_mult * p["band_scale"] * legacy * tqi_mult
    act_raw, pas_raw = sym.copy(), sym.copy()
    if p["use_tqi"] and p["use_asym"]:
        act_raw = sym * (1 - p["asym_strength"] * tqi * ASYM_TIGHTEN_MAX)
        pas_raw = sym * (1 + p["asym_strength"] * tqi * ASYM_WIDEN_MAX)
    act = np.empty(n); pas = np.empty(n)
    a = MULT_SMOOTH_ALPHA if p["mult_smooth"] else 1.0
    act[0], pas[0] = act_raw[0], pas_raw[0]
    for i in range(1, n):
        act[i] = act[i - 1] * (1 - a) + act_raw[i] * a
        pas[i] = pas[i - 1] * (1 - a) + pas_raw[i] * a

    # char-flip window high of TQI
    cfw = max(p["char_flip_min_age"], 3)
    tqi_whigh = S(tqi).rolling(cfw).max().to_numpy()
    c_cfw = S(c).shift(cfw).to_numpy()

    # RSI + pivots + score inputs
    rsi = np.nan_to_num(_rsi(c, rsi_len), nan=50.0)
    rsi_lo = S(rsi).rolling(p["rsi_lookback"]).min().to_numpy()
    rsi_hi = S(rsi).rolling(p["rsi_lookback"]).max().to_numpy()
    piv_h = _pivots(h, p["pivot_len"], True)
    piv_l = _pivots(l, p["pivot_len"], False)
    volz = np.where(has_volume, volz_raw, 0.0)

    warmup = max(50, atr_len, p["atr_baseline_len"], er_len, rsi_len, p["rsi_lookback"], p["vol_len"],
                 p["pivot_len"] * 2 + 1, m, p["struct_len"]) + 10

    lower = np.full(n, np.nan); upper = np.full(n, np.nan)
    trend = np.ones(n, dtype=int); score = np.full(n, np.nan)
    sl = np.full(n, np.nan)
    char_flip = np.zeros(n, dtype=bool)
    band_width = np.full(n, np.nan)
    trend_start = 0
    last_ph = last_pl = np.nan
    src = c
    for i in range(n):
        prev = trend[i - 1] if i > 0 else 1
        lm = act[i] if prev == 1 else pas[i]
        um = pas[i] if prev == 1 else act[i]
        lr = src[i] - lm * atr_val[i]
        ur = src[i] + um * atr_val[i]
        if i == 0 or np.isnan(lower[i - 1]):
            lower[i] = lr
        else:
            lower[i] = max(lr, lower[i - 1]) if c[i - 1] > lower[i - 1] else lr
        if i == 0 or np.isnan(upper[i - 1]):
            upper[i] = ur
        else:
            upper[i] = min(ur, upper[i - 1]) if c[i - 1] < upper[i - 1] else ur

        pfu = i > 0 and prev == -1 and c[i] > upper[i - 1]
        pfd = i > 0 and prev == 1 and c[i] < lower[i - 1]
        age = i - trend_start
        base_cf = (p["use_char_flip"] and p["use_tqi"] and age >= p["char_flip_min_age"]
                   and tqi_whigh[i] > p["char_flip_high"] and tqi[i] < p["char_flip_low"])
        cfd = base_cf and prev == 1 and c[i] < c_cfw[i]
        cfu = base_cf and prev == -1 and c[i] > c_cfw[i]
        trend[i] = 1 if (pfu or cfu) else (-1 if (pfd or cfd) else prev)
        if i > 0 and trend[i] != prev:
            trend_start = i
            char_flip[i] = not (pfu or pfd)   # flipped by TQI collapse, not by a price break
        band_width[i] = (um if trend[i] == -1 else lm) * atr_val[i] / raw_atr[i] if raw_atr[i] > 0 else np.nan

        if not np.isnan(piv_h[i]): last_ph = piv_h[i]
        if not np.isnan(piv_l[i]): last_pl = piv_l[i]

        if i > 0 and trend[i] != trend[i - 1]:
            is_buy = trend[i] == 1
            # score (Pine calcScoreBreakdown), evaluated on the flip bar
            if p["fix_score_direction"]:
                dir_move = (c[i] - c[i - 3]) if is_buy else (c[i - 3] - c[i])
            else:  # original: rewards price having moved AGAINST the signal
                dir_move = (c[i - 3] - c[i]) if is_buy else (c[i] - c[i - 3])
            av = atr_val[i] if atr_val[i] != 0 else np.nan
            mom_s = _map_clamp(np.nan_to_num(dir_move / av), 0.3, 2.0, 0, 17)
            er_s = _map_clamp(er[i], 0.15, 0.7, 0, 17)
            vol_s = _map_clamp(volz[i], 0, 3, 0, 17) if has_volume[i] else BYPASS_SCORE
            depth = max(0.0, p["rsi_os"] - rsi_lo[i]) if is_buy else max(0.0, rsi_hi[i] - p["rsi_ob"])
            rsi_s = _map_clamp(np.nan_to_num(depth), 0, 15, 0, 17)
            piv = last_pl if is_buy else last_ph
            pdist = abs(c[i] - piv) if not np.isnan(piv) else 0.0
            t = np.clip(np.nan_to_num(pdist / av), 0, 1.5) / 1.5
            struct_s = 16 - t * (16 - 6)
            if p["fix_score_direction"]:
                brk = max(0.0, c[i] - upper[i - 1]) if is_buy else max(0.0, lower[i - 1] - c[i])
            else:  # original: how far price was on the WRONG side of the band the bar before
                brk = max(0.0, upper[i - 1] - c[i - 1]) if is_buy else max(0.0, c[i - 1] - lower[i - 1])
            brk_s = _map_clamp(np.nan_to_num(brk / av), 0, 1, 0, 16)
            score[i] = mom_s + er_s + vol_s + rsi_s + struct_s + brk_s

            # stop like the original: beyond last pivot by sl_mult*ATR, capped at 4 ATR
            if is_buy:
                base_sl = last_pl if not np.isnan(last_pl) else l[i]
                s = min(base_sl - sl_mult * atr_val[i], c[i] - sl_mult * atr_val[i])
                sl[i] = max(s, c[i] - max(4.0, sl_mult) * atr_val[i])
            else:
                base_sl = last_ph if not np.isnan(last_ph) else h[i]
                s = max(base_sl + sl_mult * atr_val[i], c[i] + sl_mult * atr_val[i])
                sl[i] = min(s, c[i] + max(4.0, sl_mult) * atr_val[i])

    st_line = np.where(trend == 1, lower, upper)
    warm = np.arange(n) >= warmup
    return pd.DataFrame({
        "trend": trend, "st_line": st_line, "score": score, "sl": sl, "tqi": tqi, "er": er,
        "atr": atr_val, "raw_atr": raw_atr, "char_flip": char_flip, "band_atr": band_width,
        "rsi": rsi, "volz": volz, "vol_ratio": vol_ratio, "tqi_struct": tqi_struct, "tqi_mom": tqi_mom, "mult_active": act, "mult_passive": pas, "warm": warm,
    }, index=df.index).assign(preset=preset)


def _signals(df, **params):
    """Bars where a counted BUY/SELL fires, after optional filters."""
    p = {**DEFAULTS, **params}
    r = _run(df, **params)
    flip = (r["trend"] != r["trend"].shift(1)) & r["warm"]
    flip.iloc[0] = False
    events = r[flip][["trend", "score", "sl"]].copy()
    k = int(p["confirm_bars"])
    if k > 1:  # trend must still be the same k-1 bars later; signal dated at confirmation bar
        tr = r["trend"].to_numpy()
        idx = r.index
        keep, when = [], []
        for ts in events.index:
            i = idx.get_loc(ts)
            j = i + k - 1
            if j < len(tr) and (tr[i:j + 1] == tr[i]).all():
                keep.append(ts); when.append(idx[j])
        events = events.loc[keep]
        events.index = pd.Index(when, name=idx.name)
    if p["min_score"] > 0:
        events = events[events["score"] >= p["min_score"]]
    return r, events


# ---------------------------------------------------------------- lab interface
def compute(df: pd.DataFrame, **params) -> pd.DataFrame:
    r = _run(df, **params)
    line = r["st_line"].where(r["warm"])
    color = np.where(r["trend"] == 1, COLORS["st_bull"], COLORS["st_bear"])
    # "<name>_color" columns colour each point of "<name>" on the live chart (like Pine plot colors)
    return pd.DataFrame({"st_line": line, "st_line_color": color}, index=df.index)


def signal(df: pd.DataFrame, **params) -> pd.Series:
    """Position after each bar: follows the counted signals (stop-and-reverse)."""
    p = {**DEFAULTS, **params}
    r, ev = _signals(df, **params)
    pos = pd.Series(np.nan, index=df.index)
    pos.loc[ev.index] = ev["trend"].astype(float).to_numpy()
    pos = pos.ffill().fillna(0.0)
    if not p["allow_short"]:
        pos = pos.clip(lower=0)
    return pos


def markers(df: pd.DataFrame, **params) -> pd.DataFrame:
    r, ev = _signals(df, **params)
    return pd.DataFrame({
        "time": ev.index,
        "side": np.where(ev["trend"] == 1, "buy", "sell"),
        "text": [("BUY " if t == 1 else "SELL ") + f"{s:.0f}" for t, s in zip(ev["trend"], ev["score"])],
    })
