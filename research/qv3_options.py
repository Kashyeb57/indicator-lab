"""Option P&L (lab.scalp model) of SATS 3m signals filtered by velocity/volume combos, DEV 2019-2023."""
import os, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np, pandas as pd
from lab import options as opt
from lab.odte import atr, resample
from lab.scalp import ScalpRules, simulate, summary

DATA = Path(os.environ.get("ODATA", ROOT / "data" / "alpaca"))
ds = pd.read_csv(ROOT / "research" / "sats_signals_dataset.csv.gz", index_col=0, parse_dates=["decision"])
ds.index = pd.to_datetime(ds.index); ds = ds[ds.index < "2024-01-01"]
rows = []
for sym, g in ds.groupby("sym"):
    df1 = pd.read_csv(DATA / f"{sym}_1m.csv.gz", index_col=0, parse_dates=True); df1 = df1[df1.index < "2024-01-01"]
    b = resample(df1, 3); c = b["close"]; e9 = c.ewm(span=9, adjust=False).mean(); e15 = c.ewm(span=15, adjust=False).mean()
    va = ((e9 - e9.shift(2)) / 2 / atr(b)).reindex(g.index).to_numpy() * np.sign(g["side"].to_numpy())
    gap = (e9 - e15).abs(); G = (gap > gap.shift(1)).reindex(g.index).astype(bool).to_numpy()
    VOL = (b["volume"] > b["volume"].rolling(20).mean()).reindex(g.index).astype(bool).to_numpy()
    iv = opt.realized_iv(df1["close"])
    etf = sym in ("SPY", "QQQ", "IWM")
    for exits, ex in [("tgt1.5/stop1/30m", dict(tgt_atr=1.5, stop_atr=1.0, max_minutes=30)),
                      ("tgt2/stop1/30m", dict(tgt_atr=2.0, stop_atr=1.0, max_minutes=30))]:
        rules = ScalpRules(**ex, **({} if etf else dict(expiry="weekly", half_spread_pct=0.015, strike_step=None)))
        for name, m in [("all SATS", np.ones(len(g), bool)), ("G + VOL", G & VOL), ("V>0.2 + VOL", (va > 0.2) & VOL),
                        ("V>0.3", va > 0.3), ("V>0.3 + VOL", (va > 0.3) & VOL), ("V>0.3 + G + VOL", (va > 0.3) & G & VOL)]:
            sel = g[m]
            ev = pd.DataFrame({"time": sel.decision.to_numpy(), "side": sel.side.to_numpy(), "atr": sel.atr.to_numpy()})
            t = simulate(df1, ev, sym, rules, iv); s = summary(t)
            rows.append(dict(exits=exits, filter=name, sym=sym, trades=s.get("trades", 0), win=s.get("win_rate", np.nan),
                             avg_ret_pct=s.get("avg_ret", np.nan), avg_pnl=s.get("avg_pnl", np.nan), pf=s.get("profit_factor", np.nan)))
    print(sym, "done", flush=True)
r = pd.DataFrame(rows); r.to_csv(ROOT / "research" / "qv3_options_dev.csv", index=False)
pd.set_option("display.width", 200)
agg = r.groupby(["exits", "filter"]).agg(trades=("trades", "sum"), med_avg_ret_pct=("avg_ret_pct", "median"),
                                        med_pnl=("avg_pnl", "median"), med_pf=("pf", "median"),
                                        syms_profitable=("avg_pnl", lambda x: f"{(x > 0).sum()}/{len(x)}"))
print(agg.round(2).to_string())
