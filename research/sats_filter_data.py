"""Dataset for the SATS signal filter: one row per SATS 3m signal, features known AT the signal,
label = what the stock did in the next 30 minutes (from 1-minute bars).

Decision time = the 3m signal bar's close; entry = that minute's open (1-min data).
Label (same rules as the option tests): +1 if price reaches 1.5 ATR in the signal direction before
1 ATR against, 0 otherwise (stop or 30-min timeout). Also stores the 30-min outcome in ATR (r30).
All features are SIGNED by the signal side (+ = in favour of the trade), so calls and puts share one model.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd

from lab.indicators import sats
from lab.odte import atr, resample, vwap

DATA = Path(os.environ.get("ODATA", ROOT / "data" / "alpaca"))
SYMS = ["SPY", "QQQ", "IWM", "MU", "AMD"]
TGT, STOP, HORIZON = 1.5, 1.0, 30


def load(sym):
    return pd.read_csv(DATA / f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)


def trend_asof(bars, tf, decision_times):
    """SATS trend of the last COMPLETED tf-minute bar at each decision time."""
    r = sats._run(bars, tf_minutes=tf)
    closed = pd.Series(r["trend"].to_numpy(), index=bars.index + pd.Timedelta(minutes=tf)).sort_index()
    closed = closed[~closed.index.duplicated(keep="last")]
    return closed.reindex(decision_times, method="ffill").to_numpy()


def build(sym, spy_trend3=None):
    df1 = load(sym)
    b3 = resample(df1, 3)
    r = sats._run(b3, tf_minutes=3)
    a3 = atr(b3)
    vw = vwap(b3)
    day = b3.index.normalize()
    flip = (r["trend"] != r["trend"].shift(1)) & r["warm"]
    flip.iloc[0] = False
    sig = b3.index[flip]
    side = r["trend"][flip].to_numpy()
    dec = sig + pd.Timedelta(minutes=3)
    keep = (dec.normalize() == sig.normalize()) & (dec.hour * 60 + dec.minute >= 9 * 60 + 45) & \
           (dec.hour * 60 + dec.minute <= 15 * 60 + 25)
    sig, side, dec = sig[keep], side[keep], dec[keep]
    f = pd.DataFrame(index=sig)
    f["side"] = side
    f["sym"] = sym
    f["decision"] = dec
    c = b3["close"]; o = b3["open"]; h = b3["high"]; l = b3["low"]
    A = a3.loc[sig].to_numpy()
    s = side

    # --- SATS internals
    for k in ["tqi", "er", "score", "band_atr", "vol_ratio", "volz", "tqi_struct", "tqi_mom"]:
        f[k] = r[k].loc[sig].to_numpy()
    f["rsi_signed"] = (r["rsi"].loc[sig].to_numpy() - 50) * s
    f["char_flip"] = r["char_flip"].loc[sig].astype(int).to_numpy()
    flips_series = flip.astype(int)
    f["flips_last20"] = flips_series.rolling(20).sum().loc[sig].to_numpy()       # whipsaw density
    f["flips_today"] = flips_series.groupby(day).cumsum().loc[sig].to_numpy()
    pos = pd.Series(np.arange(len(b3)), index=b3.index)
    flip_pos = pos[flip]
    prev_flip = flip_pos.shift(1).reindex(sig).to_numpy()
    f["bars_since_prev_flip"] = pos.loc[sig].to_numpy() - prev_flip
    f["dist_line_atr"] = (c.loc[sig].to_numpy() - r["st_line"].shift(1).loc[sig].to_numpy()) * s / A

    # --- price action of the signal bar
    rng = (h - l).loc[sig].to_numpy()
    f["bar_range_atr"] = rng / A
    f["bar_body_signed"] = (c - o).loc[sig].to_numpy() * s / np.where(rng > 0, rng, np.nan)
    f["close_loc_signed"] = ((c - l) / (h - l).replace(0, np.nan) - 0.5).loc[sig].to_numpy() * s
    for n in (5, 10, 20):
        f[f"ret{n}_signed"] = (c / c.shift(n) - 1).loc[sig].to_numpy() * s / (A / c.loc[sig].to_numpy())

    # --- VWAP / session context
    f["vwap_dist_signed"] = (c - vw).loc[sig].to_numpy() * s / A
    vslope = vw - vw.groupby(day).shift(10)
    f["vwap_slope_signed"] = vslope.loc[sig].to_numpy() * s / A
    day_open = o.groupby(day).transform("first")
    day_hi = h.groupby(day).cummax(); day_lo = l.groupby(day).cummin()
    f["day_ret_signed"] = (c / day_open - 1).loc[sig].to_numpy() * s / (A / c.loc[sig].to_numpy())
    f["day_range_atr"] = (day_hi - day_lo).loc[sig].to_numpy() / A
    f["pos_in_day_range_signed"] = (((c - day_lo) / (day_hi - day_lo).replace(0, np.nan)) - 0.5).loc[sig].to_numpy() * s
    prev_close = c.groupby(day).last().shift(1)
    gap = (day_open.groupby(day).first() / prev_close - 1)
    f["gap_signed"] = gap.reindex(sig.normalize()).to_numpy() * s / (A / c.loc[sig].to_numpy())
    f["minute_of_day"] = (sig.hour * 60 + sig.minute - 570).to_numpy()
    f["weekday"] = sig.weekday
    f["atr_pct"] = A / c.loc[sig].to_numpy() * 100
    rv = b3["volume"]
    f["rel_volume"] = (rv / rv.rolling(130).mean()).loc[sig].to_numpy()
    f["vol_trend"] = (rv.rolling(5).mean() / rv.rolling(50).mean()).loc[sig].to_numpy()

    # --- higher timeframes (only completed bars)
    b15 = resample(df1, 15); b60 = resample(df1, 60)
    f["htf15_align"] = trend_asof(b15, 15, dec) * s
    f["htf60_align"] = trend_asof(b60, 60, dec) * s
    dclose = c.groupby(day).last()
    ema20d = dclose.ewm(span=20, adjust=False).mean()
    f["daily_trend_align"] = np.sign((dclose - ema20d).shift(1)).reindex(sig.normalize()).to_numpy() * s
    ema = c.ewm(span=50, adjust=False).mean()
    f["ema50_dist_signed"] = (c - ema).loc[sig].to_numpy() * s / A

    # --- market (SPY) agreement, for every symbol (SPY itself = 1 trivially)
    if spy_trend3 is not None:
        f["spy_align"] = spy_trend3.reindex(dec, method="ffill").to_numpy() * s

    # --- label from 1-minute path
    o1 = df1["open"].to_numpy(); h1 = df1["high"].to_numpy(); l1 = df1["low"].to_numpy(); c1 = df1["close"].to_numpy()
    p1 = pd.Series(np.arange(len(df1)), index=df1.index)
    d1 = df1.index.normalize().to_numpy()
    lab, r30, mfe, mae = [], [], [], []
    for t, sd, av in zip(dec, s, A):
        i = p1.get(t)
        if i is None or not av > 0:
            lab.append(np.nan); r30.append(np.nan); mfe.append(np.nan); mae.append(np.nan); continue
        e = o1[i]; tg = e + sd * TGT * av; st = e - sd * STOP * av
        out, last = 0, i
        for j in range(i, min(i + HORIZON, len(o1))):
            if d1[j] != d1[i]:
                break
            last = j
            if (l1[j] <= st) if sd > 0 else (h1[j] >= st):
                out = 0; break
            if (h1[j] >= tg) if sd > 0 else (l1[j] <= tg):
                out = 1; break
        seg = slice(i, last + 1)
        lab.append(out)
        r30.append(sd * (c1[last] - e) / av)
        mfe.append(((h1[seg].max() - e) if sd > 0 else (e - l1[seg].min())) / av)
        mae.append(((e - l1[seg].min()) if sd > 0 else (h1[seg].max() - e)) / av)
    f["win"] = lab; f["r30"] = r30; f["mfe"] = mfe; f["mae"] = mae; f["atr"] = A
    return f.dropna(subset=["win"])


if __name__ == "__main__":
    spy = load("SPY")
    b3 = resample(spy, 3)
    rs = sats._run(b3, tf_minutes=3)
    spy_trend3 = pd.Series(rs["trend"].to_numpy(), index=b3.index + pd.Timedelta(minutes=3))
    spy_trend3 = spy_trend3[~spy_trend3.index.duplicated(keep="last")].sort_index()
    parts = []
    for sym in SYMS:
        d = build(sym, spy_trend3)
        print(sym, len(d), "signals", f"win-rate {100*d.win.mean():.1f}%", flush=True)
        parts.append(d)
    out = pd.concat(parts)
    out.to_csv(ROOT / "research" / "sats_signals_dataset.csv.gz", compression="gzip")
    print("saved", len(out), "rows,", out.shape[1], "columns")
