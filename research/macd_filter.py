"""Does Joyeb's Adaptive MACD help? DEV years 2019-2023 only.

1) As a FILTER for SATS 3m signals: add MACD features (signed by the SATS signal side) to the
   38-feature dataset and compare walk-forward AUC / top-decile outcome with vs without them.
   Also simple rules: take SATS signal only when MACD agrees.
2) As a SIGNAL on its own: MACD crosses on 3m, labelled exactly like SATS signals, vs random entries.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "research"))
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

import sats_filter_ml as F
from lab.indicators import adaptive_macd as am
from lab.odte import atr, resample

DATA = Path(os.environ.get("ODATA", ROOT / "data" / "alpaca"))
SYMS = ["SPY", "QQQ", "IWM", "MU", "AMD"]
TGT, STOP, HORIZON = 1.5, 1.0, 30


def macd_frame(sym):
    df1 = pd.read_csv(DATA / f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
    df1 = df1[df1.index < "2024-01-01"]
    b3 = resample(df1, 3)
    return df1, b3, am.compute_all(b3)


def label(df1, times, sides, atrs):
    o1 = df1["open"].to_numpy(); h1 = df1["high"].to_numpy(); l1 = df1["low"].to_numpy(); c1 = df1["close"].to_numpy()
    p1 = pd.Series(np.arange(len(df1)), index=df1.index); d1 = df1.index.normalize().to_numpy()
    win, r30 = [], []
    for t, sd, av in zip(times, sides, atrs):
        i = p1.get(t)
        if i is None or not av > 0:
            win.append(np.nan); r30.append(np.nan); continue
        e = o1[i]; tg = e + sd * TGT * av; st = e - sd * STOP * av; out = 0; last = i
        for j in range(i, min(i + HORIZON, len(o1))):
            if d1[j] != d1[i]:
                break
            last = j
            if (l1[j] <= st) if sd > 0 else (h1[j] >= st):
                break
            if (h1[j] >= tg) if sd > 0 else (l1[j] <= tg):
                out = 1; break
        win.append(out); r30.append(sd * (c1[last] - e) / av)
    return np.array(win, float), np.array(r30, float)


if __name__ == "__main__":
    pd.set_option("display.width", 220)
    d = F.load()
    dev = d[d.year < F.DEV_END].copy()
    base_feats = F.features(dev)

    # ---- MACD features at each SATS signal bar (signed by side)
    parts, standalone = [], []
    for sym in SYMS:
        df1, b3, r = macd_frame(sym)
        g = dev[dev.sym == sym]
        s = g["side"].to_numpy()
        m = r.reindex(g.index)
        A = g["atr"].to_numpy()
        x = pd.DataFrame(index=g.index)
        x["m_hist_signed"] = m["hist"].to_numpy() * s / A
        x["m_macd_signed"] = m["macd"].to_numpy() * s / A
        x["m_slope_signed"] = m["slope"].to_numpy() * s / A
        x["m_curve_signed"] = m["curve"].to_numpy() * s / A
        x["m_strong_aligned"] = np.where(s > 0, m["strong_rise"], m["strong_fall"]).astype(int)
        x["m_rsi_diverging"] = m["rsi_diverging"].astype(int).to_numpy()
        x["m_appr_zero_aligned"] = np.where(s > 0, m["approaching_zero_up"], m["approaching_zero_down"]).astype(int)
        cu = m["cross_up"].astype(int); cd = m["cross_down"].astype(int)
        # recent cross (last 5 bars) in the signal direction
        recent_up = r["cross_up"].astype(int).rolling(5).sum().reindex(g.index).to_numpy()
        recent_dn = r["cross_down"].astype(int).rolling(5).sum().reindex(g.index).to_numpy()
        x["m_recent_cross_aligned"] = np.where(s > 0, recent_up, recent_dn) - np.where(s > 0, recent_dn, recent_up)
        x["sym"] = sym
        parts.append(x)

        # ---- standalone MACD cross signals (decision at 3m bar close)
        a3 = atr(b3)
        for kind, up, dn in [("MACD cross", r["cross_up"], r["cross_down"]),
                             ("MACD strong (RSI-filtered)", r["strong_rise"] & ~r["rsi_diverging"], r["strong_fall"] & ~r["rsi_diverging"])]:
            idx = b3.index[(up | dn).fillna(False)]
            side = np.where(up.reindex(idx), 1, -1)
            dec = idx + pd.Timedelta(minutes=3)
            tod = dec.hour * 60 + dec.minute
            k = (dec.normalize() == idx.normalize()) & (tod >= 585) & (tod <= 925)
            w, r30 = label(df1, dec[k], side[k], a3.reindex(idx[k]).to_numpy())
            standalone.append(pd.DataFrame({"sym": sym, "kind": kind, "win": w, "r30": r30}))
        rng = np.random.default_rng(1)
        ridx = b3.index[rng.random(len(b3)) < 0.04]
        dec = ridx + pd.Timedelta(minutes=3); tod = dec.hour * 60 + dec.minute
        k = (dec.normalize() == ridx.normalize()) & (tod >= 585) & (tod <= 925)
        side = rng.choice([-1, 1], k.sum())
        w, r30 = label(df1, dec[k], side, a3.reindex(ridx[k]).to_numpy())
        standalone.append(pd.DataFrame({"sym": sym, "kind": "RANDOM", "win": w, "r30": r30}))
        print(sym, "done", flush=True)

    mx = pd.concat(parts)
    macd_feats = [c for c in mx.columns if c != "sym"]
    n0 = len(dev)
    dev = (dev.rename_axis("t").reset_index()
              .merge(mx.rename_axis("t").reset_index(), on=["t", "sym"], how="left", validate="one_to_one")
              .set_index("t"))
    assert len(dev) == n0, "join changed row count"

    print("\n=== 1a) SATS signals: simple MACD-agreement rules (2019-2023, all symbols) ===")
    rules = {
        "all SATS signals": pd.Series(True, index=dev.index),
        "MACD histogram agrees": dev.m_hist_signed > 0,
        "MACD histogram disagrees": dev.m_hist_signed < 0,
        "MACD slope agrees": dev.m_slope_signed > 0,
        "MACD crossed same way in last 5 bars": dev.m_recent_cross_aligned > 0,
        "strong rise/fall aligned": dev.m_strong_aligned == 1,
        "RSI NOT diverging": dev.m_rsi_diverging == 0,
        "RSI diverging": dev.m_rsi_diverging == 1,
        "hist agrees + slope agrees + RSI calm": (dev.m_hist_signed > 0) & (dev.m_slope_signed > 0) & (dev.m_rsi_diverging == 0),
    }
    rows = []
    for name, m in rules.items():
        g = dev[m.fillna(False)]
        rows.append(dict(rule=name, signals=len(g), share=100 * len(g) / len(dev), win_rate=100 * g.win.mean(),
                         r30_atr=g.r30.mean()))
    print(pd.DataFrame(rows).round(3).to_string(index=False))

    print("\n=== 1b) Walk-forward ML (train < year, test year), with vs without MACD features ===")
    years = [2020, 2021, 2022, 2023]
    for name, feats in [("38 base features", base_feats), ("base + 9 MACD features", base_feats + macd_feats),
                        ("MACD features only", macd_feats)]:
        p = F.walk_forward(dev, F.hgb, feats, years)
        o = dev.reset_index().assign(p=p)
        o = o[o.year.isin(years)]
        top = o[o.groupby("year")["p"].transform(lambda x: x >= x.quantile(0.9))]
        print(f"  {name:26s} AUC {roc_auc_score(o.win, o.p):.3f} | top 10%: win {100*top.win.mean():.1f}% "
              f"(all {100*o.win.mean():.1f}%), r30 {top.r30.mean():+.3f} ATR (all {o.r30.mean():+.3f})")

    print("\n=== 2) Adaptive MACD as its OWN signal on 3m (2019-2023), vs random entries ===")
    sa = pd.concat(standalone)
    t = sa.groupby(["kind", "sym"]).agg(n=("win", "size"), win_rate=("win", lambda x: 100 * x.mean()), r30=("r30", "mean"))
    print(t.round(3).unstack("sym").to_string())
    print(sa.groupby("kind").agg(n=("win", "size"), win_rate=("win", lambda x: 100 * x.mean()), r30=("r30", "mean")).round(3).to_string())
