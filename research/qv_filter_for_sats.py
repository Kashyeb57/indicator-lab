"""Does Joyeb's Quant Velocity (base Pine, as written) filter SATS 3m signals? DEV 2019-2023 only.
Each QV condition is evaluated on the SATS signal bar, in the SATS signal's direction."""
import os, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np, pandas as pd
from lab.odte import resample

DATA = Path(os.environ.get("ODATA", ROOT / "data" / "alpaca"))
MINTICK = 0.01

def qv_frame(b):
    c = b["close"]
    e9 = c.ewm(span=9, adjust=False).mean(); e15 = c.ewm(span=15, adjust=False).mean(); e200 = c.ewm(span=200, adjust=False).mean()
    vel = ((e9 - e9.shift(2)) / 2) / MINTICK                # OLS slope of the last 3 points = Pine linreg difference
    spread = e9 - e15
    d = c.diff(); up = d.clip(lower=0).ewm(alpha=1/14, adjust=False).mean(); dn = (-d).clip(lower=0).ewm(alpha=1/14, adjust=False).mean()
    rsi = 100 - 100 / (1 + up / dn)
    rng = b["high"] - b["low"]
    hist = (c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean())
    hist = hist - hist.ewm(span=9, adjust=False).mean()
    return pd.DataFrame({
        "ema_up": e9 > e15, "vel": vel, "expanding": spread.abs() > spread.abs().shift(1),
        "above200": c > e200, "vol_ok": b["volume"] > b["volume"].rolling(20).mean(), "rsi": rsi,
        "angle_ok": ((e200 - e200.shift(1)) / MINTICK).abs() > 0.05,
        "strong_buy": c > b["low"] + 0.6 * rng, "strong_sell": c < b["high"] - 0.6 * rng,
        "fade_long": (hist > 0) & (hist.shift(1) - hist >= 0.1), "fade_short": (hist < 0) & (hist - hist.shift(1) >= 0.1)})

if __name__ == "__main__":
    ds = pd.read_csv(ROOT / "research" / "sats_signals_dataset.csv.gz", index_col=0, parse_dates=["decision"])
    ds.index = pd.to_datetime(ds.index); ds = ds[ds.index < "2024-01-01"]
    parts = []
    for sym, g in ds.groupby("sym"):
        df1 = pd.read_csv(DATA / f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
        q = qv_frame(resample(df1[df1.index < "2024-01-01"], 3)).reindex(g.index)
        s = g["side"].to_numpy() > 0
        f = pd.DataFrame(index=g.index)
        f["EMA9/15 agrees"] = np.where(s, q.ema_up, ~q.ema_up.astype(bool))
        f["velocity agrees (> 18 ticks)"] = np.where(s, q.vel > 18, q.vel < -18)
        f["EMA gap expanding"] = q["expanding"].astype(bool)
        f["200 EMA trend agrees"] = np.where(s, q.above200, ~q.above200.astype(bool))
        f["volume > 20-bar avg"] = q.vol_ok.astype(bool)
        f["RSI agrees (>50 / <50)"] = np.where(s, q.rsi > 50, q.rsi < 50)
        f["200 EMA angle ok"] = q.angle_ok.astype(bool)
        f["strong candle close"] = np.where(s, q.strong_buy, q.strong_sell)
        f["NO MACD fade against it"] = ~np.where(s, q.fade_long, q.fade_short)
        f["ALL QV entry conditions"] = f.iloc[:, :8].all(axis=1)
        parts.append(pd.concat([g[["sym", "win", "r30"]], f], axis=1))
        print(sym, "done", flush=True)
    a = pd.concat(parts)
    rows = [dict(filter="all SATS signals", signals=len(a), share_pct=100.0, win_rate=100 * a.win.mean(), r30_atr=a.r30.mean())]
    for col in a.columns[3:]:
        g = a[a[col]]; h = a[~a[col]]
        rows.append(dict(filter=col, signals=len(g), share_pct=100 * len(g) / len(a), win_rate=100 * g.win.mean(),
                         r30_atr=g.r30.mean(), win_when_NOT=100 * h.win.mean()))
    pd.set_option("display.width", 200)
    print("\nSATS 3m signals, 2019-2023, SPY QQQ IWM MU AMD — win = 1.5 ATR target before 1 ATR stop within 30 min")
    print(pd.DataFrame(rows).round(3).to_string(index=False))
    best = a[a["ALL QV entry conditions"]]
    print("\nALL-conditions subset by symbol (win %):", (100 * best.groupby("sym").win.mean()).round(1).to_dict(),
          "| count:", best.groupby("sym").size().to_dict())
