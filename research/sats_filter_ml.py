"""Walk-forward ML filter for SATS 3m signals (DEV years 2019-2023 only).

For each test year Y in 2020..2023: train on all signals before Y (all 5 symbols pooled),
predict Y. Out-of-sample predictions are then judged:
  - AUC (0.5 = no skill)
  - win rate / 30-min outcome (ATR) by predicted-probability bucket
  - modeled option P&L of the top-ranked signals vs all signals (lab.scalp)
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

META = {"side", "sym", "decision", "win", "r30", "mfe", "mae", "atr"}
DEV_END = 2024


def load():
    d = pd.read_csv(ROOT / "research" / "sats_signals_dataset.csv.gz", index_col=0, parse_dates=["decision"])
    d.index = pd.to_datetime(d.index)
    d["year"] = d.index.year
    d["is_etf"] = d["sym"].isin(["SPY", "QQQ", "IWM"]).astype(int)
    return d


def features(d):
    return [c for c in d.columns if c not in META | {"year"}]


def hgb():
    return HistGradientBoostingClassifier(max_iter=300, learning_rate=0.04, max_leaf_nodes=15,
                                          min_samples_leaf=200, l2_regularization=1.0, random_state=0)


def walk_forward(d, model_fn, feats, years):
    p = pd.Series(np.nan, index=range(len(d)))
    d = d.reset_index()
    for y in years:
        tr, te = d[d.year < y], d[d.year == y]
        m = model_fn().fit(tr[feats], tr["win"])
        p.loc[te.index] = m.predict_proba(te[feats])[:, 1]
    return p.to_numpy()


if __name__ == "__main__":
    pd.set_option("display.width", 220)
    d = load()
    dev = d[d.year < DEV_END].copy()
    feats = features(dev)
    years = [2020, 2021, 2022, 2023]
    dev["p_hgb"] = walk_forward(dev, hgb, feats, years)
    lr = lambda: make_pipeline(StandardScaler(), LogisticRegression(C=0.1, max_iter=3000))
    devf = dev.copy(); devf[feats] = devf[feats].fillna(devf[feats].median())
    dev["p_lr"] = walk_forward(devf, lr, feats, years)
    oos = dev[dev.year.isin(years)].copy()
    print(f"OOS signals {len(oos):,} ({years[0]}-{years[-1]}), base win rate {100*oos.win.mean():.1f}%, "
          f"avg 30-min outcome {oos.r30.mean():+.3f} ATR\n")
    for col in ["p_hgb", "p_lr"]:
        print(f"[{col}] OOS AUC overall {roc_auc_score(oos.win, oos[col]):.3f} | by year:",
              {y: round(roc_auc_score(g.win, g[col]), 3) for y, g in oos.groupby("year")},
              "| by symbol:", {s: round(roc_auc_score(g.win, g[col]), 3) for s, g in oos.groupby("sym")})
    oos["bucket"] = oos.groupby("year")["p_hgb"].transform(lambda x: pd.qcut(x.rank(method="first"), 10, labels=False)) + 1
    t = oos.groupby("bucket").agg(n=("win", "size"), win_rate=("win", lambda x: 100 * x.mean()),
                                  r30=("r30", "mean"), mfe=("mfe", "mean"), mae=("mae", "mean"))
    print("\nOOS by model decile (10 = model's most confident 'good' signals):")
    print(t.round(3).to_string())
    oos.to_csv(ROOT / "research" / "sats_filter_oos_dev.csv.gz", compression="gzip")

    # what the model learned: permutation importance on the last fold
    tr, te = dev[dev.year < 2023], dev[dev.year == 2023]
    m = hgb().fit(tr[feats], tr["win"])
    imp = permutation_importance(m, te[feats], te["win"], scoring="roc_auc", n_repeats=3, random_state=0, n_jobs=1)
    s = pd.Series(imp.importances_mean, index=feats).sort_values(ascending=False)
    print("\nMost useful features (drop in AUC when scrambled, 2023 fold):")
    print(s.head(12).round(4).to_string())
    # simple one-feature checks for the top features
    print("\nWin rate by top feature (quintiles, OOS):")
    for k in s.head(5).index:
        q = pd.qcut(oos[k].rank(method="first"), 5, labels=["Q1 low", "Q2", "Q3", "Q4", "Q5 high"])
        print(f"  {k:24s}", (oos.groupby(q, observed=True).win.mean() * 100).round(1).to_dict())
