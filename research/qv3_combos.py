"""SATS 3m signals filtered by 3 Quant Velocity parts, alone and in combinations (DEV 2019-2023).
V   = velocity agrees with the SATS signal (EMA9 slope; tested as written in ticks AND scaled by ATR)
G   = EMA9/EMA15 gap expanding
VOL = bar volume > 20-bar average
"""
import itertools, os, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np, pandas as pd
from lab.odte import atr, resample

DATA = Path(os.environ.get("ODATA", ROOT / "data" / "alpaca"))

ds = pd.read_csv(ROOT / "research" / "sats_signals_dataset.csv.gz", index_col=0, parse_dates=["decision"])
ds.index = pd.to_datetime(ds.index); ds = ds[ds.index < "2024-01-01"]
parts = []
for sym, g in ds.groupby("sym"):
    df1 = pd.read_csv(DATA / f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
    b = resample(df1[df1.index < "2024-01-01"], 3)
    c = b["close"]; e9 = c.ewm(span=9, adjust=False).mean(); e15 = c.ewm(span=15, adjust=False).mean()
    vel = (e9 - e9.shift(2)) / 2                                  # price units per bar (Pine linreg difference)
    a = atr(b)
    gap = (e9 - e15).abs()
    q = pd.DataFrame({"vel_ticks": vel / 0.01, "vel_atr": vel / a, "gap_exp": gap > gap.shift(1),
                      "vol_ok": b["volume"] > b["volume"].rolling(20).mean()}).reindex(g.index)
    s = np.sign(g["side"].to_numpy())
    parts.append(g[["sym", "win", "r30"]].assign(vt=q["vel_ticks"].to_numpy() * s, va=q["vel_atr"].to_numpy() * s,
                                                 G=q["gap_exp"].astype(bool).to_numpy(), VOL=q["vol_ok"].astype(bool).to_numpy()))
a = pd.concat(parts); a["year"] = a.index.year
base_win = 100 * a.win.mean()

def row(name, m):
    g = a[m]
    sy = 100 * g.groupby("sym").win.mean() - 100 * a.groupby("sym").win.mean()
    yr = 100 * g.groupby("year").win.mean() - 100 * a.groupby("year").win.mean()
    return dict(filter=name, signals=len(g), kept_pct=100 * len(g) / len(a), win=100 * g.win.mean(),
                vs_all=100 * g.win.mean() - base_win, r30_atr=g.r30.mean(),
                syms_better=f"{(sy > 0).sum()}/5", years_better=f"{(yr > 0).sum()}/5")

rows = [row("all SATS signals", a.win.notna())]
velocity_defs = {"V(ticks>18)": a.vt > 18, "V(>0)": a.va > 0, "V(>0.1 ATR)": a.va > 0.1,
                 "V(>0.2 ATR)": a.va > 0.2, "V(>0.3 ATR)": a.va > 0.3}
for vname, vm in velocity_defs.items():
    parts_ = {vname: vm, "G": a.G, "VOL": a.VOL}
    for k in (1, 2, 3):
        for combo in itertools.combinations(parts_, k):
            if vname != "V(>0.1 ATR)" and not any(c.startswith("V") for c in combo):
                continue                                           # G / VOL / G+VOL only printed once
            m = np.logical_and.reduce([parts_[c] for c in combo])
            rows.append(row(" + ".join(combo), m))
r = pd.DataFrame(rows).drop_duplicates("filter")
pd.set_option("display.width", 200)
print("SATS 3m, 2019-2023, SPY QQQ IWM MU AMD. win = 1.5 ATR target before 1 ATR stop in 30 min. Random entries ~34%.")
print(r.round(2).to_string(index=False))
r.to_csv(ROOT / "research" / "qv3_combos_dev.csv", index=False)
