"""'Beat the Market' noise-area intraday momentum (Zarattini, Aziz & Barbon 2024), DEV 2019-2023.

Rules follow the authors' published Python code (concretumgroup.com):
  move_open[t] = |close[t]/day_open - 1|
  sigma[t]     = mean of move_open at the same minute-of-day over the previous 14 sessions
  UB = max(day_open, prev_close) * (1 + sigma);  LB = min(day_open, prev_close) * (1 - sigma)
  At each checkpoint (every 30 minutes from the open):  +1 if close > UB and close > VWAP,
  -1 if close < LB and close < VWAP, else 0. Position applies from the next bar; flat at the close.
  Costs: $0.0035/share commission + $0.001/share slippage on every change (their assumptions).
Sizing here: 1x notional (the paper also tests volatility targeting with up to 4x leverage).

Three tests:
  A) the strategy itself on shares, per symbol, per year
  B) the same trades as 0DTE/weekly options (lab.options model)
  C) as a FILTER for SATS 3m signals: take a SATS signal only if price is outside the noise area
     in the signal's direction (and on the right side of VWAP)
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd

from lab import options as opt

DATA = Path(os.environ.get("ODATA", ROOT / "data" / "alpaca"))
SYMS = ["SPY", "QQQ", "IWM", "AMD", "MU", "META"]
END = "2024-01-01"


def noise_frame(df1):
    """Per-minute noise bands, VWAP and checkpoint signal (no look-ahead: sigma uses previous days only)."""
    d = df1.copy()
    day = d.index.normalize()
    d["mi"] = (d.index.hour * 60 + d.index.minute) - 570            # 0 = 09:30 bar
    d["day_open"] = d.groupby(day)["open"].transform("first")
    d["move"] = (d["close"] / d["day_open"] - 1).abs()
    piv = d.pivot_table(index=day, columns="mi", values="move")
    sig = piv.rolling(14, min_periods=13).mean().shift(1)            # previous 14 sessions only
    d["sigma"] = sig.stack().reindex(pd.MultiIndex.from_arrays([day, d["mi"]])).to_numpy()
    prev_close = d.groupby(day)["close"].last().shift(1)
    d["prev_close"] = prev_close.reindex(day).to_numpy()
    d["UB"] = np.maximum(d["day_open"], d["prev_close"]) * (1 + d["sigma"])
    d["LB"] = np.minimum(d["day_open"], d["prev_close"]) * (1 - d["sigma"])
    tp = (d["high"] + d["low"] + d["close"]) / 3
    d["vwap"] = (tp * d["volume"]).groupby(day).cumsum() / d["volume"].groupby(day).cumsum()
    raw = np.where((d.close > d.UB) & (d.close > d.vwap), 1, np.where((d.close < d.LB) & (d.close < d.vwap), -1, 0))
    d["raw_signal"] = raw
    check = ((d["mi"] + 1) % 30 == 0)                                # 09:59, 10:29, ... like the authors' code
    sigc = pd.Series(np.where(check, raw, np.nan), index=d.index)
    sigc[d["mi"] == 0] = 0                                           # start each day flat
    d["signal"] = sigc.groupby(day).ffill().fillna(0)
    d["pos"] = d["signal"].groupby(day).shift(1).fillna(0)           # applied from the next bar
    last = d["mi"] == d.groupby(day)["mi"].transform("max")
    d.loc[last, "signal"] = 0                                        # flat at the close
    return d


def strategy_returns(d):
    day = d.index.normalize()
    ret = d["close"].pct_change().where(d["mi"] > 0, 0.0).fillna(0)
    gross = d["pos"] * ret
    change = d["pos"].diff().abs().fillna(d["pos"].abs())
    eod = (d["mi"] == d.groupby(day)["mi"].transform("max")) & (d["pos"] != 0)
    trades = change + eod.astype(float)                              # closing at the end of the day
    cost = trades * (0.0045 / d["close"])
    daily = (gross - cost).groupby(day).sum()
    return daily, trades.groupby(day).sum()


def segments(d):
    """Contiguous same-direction positions -> trades (entry minute, exit minute, side)."""
    rows = []
    pos = d["pos"].to_numpy(); idx = d.index; day = idx.normalize()
    i = 0; n = len(pos)
    while i < n:
        if pos[i] != 0:
            j = i
            while j + 1 < n and pos[j + 1] == pos[i] and day[j + 1] == day[i]:
                j += 1
            rows.append((idx[i], idx[j], int(pos[i])))
            i = j + 1
        else:
            i += 1
    return pd.DataFrame(rows, columns=["entry", "exit", "side"])


def option_pnl(d, segs, sym, iv):
    """Buy ATM option at the entry minute's open, sell at the exit minute's close (model prices)."""
    etf = sym in ("SPY", "QQQ", "IWM")
    expiry = "0dte" if etf else "weekly"
    mins = pd.Series(opt.minutes_left_array(d.index, expiry), index=d.index)
    out = []
    for e, x, s in segs.itertuples(index=False):
        S0 = d.at[e, "open"]; S1 = d.at[x, "close"]; v = iv.get(e, np.nan)
        if not np.isfinite(v):
            continue
        step = 1.0 if etf else opt.auto_strike_step(S0)
        K = opt.atm_strike(S0, step, 0, s > 0)
        m0 = float(opt.bs_price(S0, K, mins[e], v, s > 0)); m1 = float(opt.bs_price(S1, K, max(mins[x] - 1, 0.5), v, s > 0))
        hs = (lambda m: (opt.COSTS.get(sym, 0.015) + opt.COMMISSION)) if etf else (lambda m: max(0.02, 0.015 * m) + opt.COMMISSION)
        p0 = m0 + hs(m0); p1 = max(m1 - hs(m1), 0)
        out.append(dict(entry=e, side=s, ret=p1 / p0 - 1, pnl=100 * (p1 - p0), minutes=(x - e).total_seconds() / 60 + 1))
    return pd.DataFrame(out)


if __name__ == "__main__":
    pd.set_option("display.width", 220)
    resA, resB, nf = [], [], {}
    for sym in SYMS:
        df1 = pd.read_csv(DATA / f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
        df1 = df1[df1.index < END]
        d = noise_frame(df1)
        d = d[d.index >= "2019-02-01"]                               # 14-session warm-up
        nf[sym] = d[["UB", "LB", "vwap", "raw_signal", "close"]]
        daily, ntr = strategy_returns(d)
        bh = d.groupby(d.index.normalize())["close"].last().pct_change().fillna(0)
        yr = daily.groupby(daily.index.year).sum()
        resA.append(dict(sym=sym, ann_ret_pct=100 * daily.mean() * 252, sharpe=daily.mean() / daily.std() * np.sqrt(252),
                         maxdd_pct=100 * ((1 + daily).cumprod() / (1 + daily).cumprod().cummax() - 1).min(),
                         years_pos=f"{(yr > 0).sum()}/{len(yr)}", by_year={y: round(100 * v, 1) for y, v in yr.items()},
                         trades_per_day=ntr.mean() / 2, bh_sharpe=bh.mean() / bh.std() * np.sqrt(252)))
        iv = opt.realized_iv(df1["close"])
        segs = segments(d)
        o = option_pnl(d, segs, sym, iv)
        resB.append(dict(sym=sym, trades=len(o), avg_minutes=o.minutes.mean(), win=100 * (o.ret > 0).mean(),
                         avg_ret_pct=100 * o.ret.mean(), avg_pnl=o.pnl.mean(),
                         pf=o.pnl[o.pnl > 0].sum() / -o.pnl[o.pnl < 0].sum()))
        print(sym, "done", flush=True)

    print("\n=== A) Noise-area strategy on SHARES, 2019-2023, after the paper's costs (1x size) ===")
    print(pd.DataFrame(resA).round(2).to_string(index=False))
    print("\n=== B) Same trades as OPTIONS (0DTE SPY/QQQ/IWM, weekly stocks; model prices) ===")
    print(pd.DataFrame(resB).round(2).to_string(index=False))

    # ---- C) as a SATS filter
    ds = pd.read_csv(ROOT / "research" / "sats_signals_dataset.csv.gz", index_col=0, parse_dates=["decision"])
    ds = ds[ds.decision < END]
    rows = []
    for sym, g in ds.groupby("sym"):
        if sym not in nf:
            continue
        n = nf[sym]
        # state of the PREVIOUS completed minute before the decision (no look-ahead)
        st = n.reindex(g["decision"] - pd.Timedelta(minutes=1), method="ffill")
        out_dir = np.where(g.side.to_numpy() > 0, st["close"].to_numpy() > st["UB"].to_numpy(),
                           st["close"].to_numpy() < st["LB"].to_numpy())
        vw_ok = np.where(g.side.to_numpy() > 0, st["close"].to_numpy() > st["vwap"].to_numpy(),
                         st["close"].to_numpy() < st["vwap"].to_numpy())
        inside = (st["close"].to_numpy() <= st["UB"].to_numpy()) & (st["close"].to_numpy() >= st["LB"].to_numpy())
        rows.append(g.assign(outside=out_dir, vwap_ok=vw_ok, inside=inside))
    s = pd.concat(rows)
    print("\n=== C) SATS 3m signals filtered by the noise area (2019-2023, 5 symbols) ===")
    out = []
    for name, m in [("all SATS signals", s.win.notna()), ("price INSIDE noise area (chop)", s.inside),
                    ("outside noise area, signal direction", s.outside), ("outside + VWAP agrees", s.outside & s.vwap_ok)]:
        g = s[m]
        out.append(dict(filter=name, signals=len(g), share=100 * len(g) / len(s), win_rate=100 * g.win.mean(), r30_atr=g.r30.mean(),
                        per_sym_win={k: round(100 * v, 1) for k, v in g.groupby("sym").win.mean().items()}))
    print(pd.DataFrame(out).round(3).to_string(index=False))
