"""Stage 2: can a model pick better SATS signals than the rule filters? (DEV split only)

Candidates: every SATS long signal with the structural fixes (band 1.5x, chop fix), no entry filter.
Label: did the trade (stop / TP1-2-3 thirds / breakeven / timeout) finish with R > 0?
Model: logistic regression on signal-time features, trained walk-forward by TIME, pooled
across the 10 dev symbols: fold k is predicted by a model trained only on folds < k.
Compared on the same out-of-sample folds against the stage-1 rule filters.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "research"))
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

import sats_pro_research as R
from lab import metrics
from lab.exits import ExitRules, simulate
from lab.indicators import sats

FEATURES = ["tqi", "er", "volz", "rsi", "band_atr", "vol_ratio", "tqi_struct", "tqi_mom", "score",
            "d_ema100", "d_ema200", "slope100", "ret20"]
EXIT = dict(tp_r=(1.0, 2.0, 3.0), breakeven_after_tp1=True, timeout_bars=100, long_only=True, **R.COST)
N_FOLDS = 5


def features(df, r):
    atrp = (r["raw_atr"] / df["close"]).replace(0, np.nan)
    e100 = df["close"].ewm(span=100, adjust=False).mean()
    e200 = df["close"].ewm(span=200, adjust=False).mean()
    f = r[["tqi", "er", "volz", "rsi", "band_atr", "vol_ratio", "tqi_struct", "tqi_mom"]].copy()
    f["d_ema100"] = (df["close"] / e100 - 1) / atrp
    f["d_ema200"] = (df["close"] / e200 - 1) / atrp
    f["slope100"] = (e100 / e100.shift(10) - 1) / atrp
    f["ret20"] = (df["close"] / df["close"].shift(20) - 1) / atrp
    return f


def candidates(tf, sym):
    df = R.load(tf, sym, "dev")
    r = sats._run(df, band_scale=1.5, fix_no_chop_shrink=True)
    ev = R.events_from(df, r, "none", 0.0)
    ev["enter"] = True
    res = simulate(df, ev, ExitRules(**EXIT))
    f = features(df, r)
    longs = ev[ev["side"] > 0].copy()
    feats = f.loc[longs.index].assign(score=r["score"][longs.index])
    # match each long signal to its trade (entered at the next bar's open)
    nxt = {df.index[i]: df.index[i + 1] for i in range(len(df) - 1)}
    tr = res.trades.set_index("entry_time")
    longs["R"] = [tr["R"].get(nxt.get(t), np.nan) for t in longs.index]
    out = pd.concat([longs, feats], axis=1).dropna(subset=["R"])
    out["sym"], out["tf"] = sym, tf
    return df, r, ev, out


def main():
    pd.set_option("display.width", 220)
    for tf in ["1h", "1d", "15m"]:
        data = {s: candidates(tf, s) for s in R.DEV}
        allc = pd.concat([d[3] for d in data.values()]).sort_index()
        allc = allc.replace([np.inf, -np.inf], np.nan).dropna(subset=FEATURES)
        # time folds on the pooled candidates
        edges = allc.index.sort_values()[np.linspace(0, len(allc) - 1, N_FOLDS + 1).astype(int)]
        allc["fold"] = np.clip(np.searchsorted(edges[1:-1], allc.index, side="right"), 0, N_FOLDS - 1)
        allc["p"] = np.nan
        for k in range(1, N_FOLDS):
            tr, te = allc[allc.fold < k], allc[allc.fold == k]
            if len(tr) < 50 or tr["R"].gt(0).nunique() < 2:
                continue
            m = make_pipeline(StandardScaler(), LogisticRegression(C=0.3, max_iter=2000))
            m.fit(tr[FEATURES], tr["R"] > 0)
            allc.loc[allc.fold == k, "p"] = m.predict_proba(te[FEATURES])[:, 1]
        oos = allc.dropna(subset=["p"])
        oos_start = oos.index.min()

        # signal-level comparison on OOS folds
        print(f"\n===== {tf}: {len(allc)} long candidates, OOS from {oos_start:%Y-%m-%d} ({len(oos)} signals) =====")
        q = pd.qcut(oos["p"], 4, labels=["Q1 low p", "Q2", "Q3", "Q4 high p"])
        print("avg R by model-probability quartile (out-of-sample):")
        print(oos.groupby(q, observed=True)["R"].agg(["size", "mean", lambda x: (x > 0).mean()])
              .rename(columns={"<lambda_0>": "win"}).round(3).to_string())
        print("correlation(p, R):", round(oos["p"].corr(oos["R"]), 3),
              "| correlation(original score, R):", round(oos["score"].corr(oos["R"]), 3))

        # strategy-level comparison on the OOS period, per symbol
        thr = oos["p"].median()
        rows = []
        for s, (df, r, ev, c) in data.items():
            dfo = df[df.index >= oos_start]
            evo = ev[ev.index >= oos_start].copy()
            variants = {
                "all longs (structural fixes only)": pd.Series(True, index=evo.index),
                "rule filter (ema100 + ER>=0.2)": R.events_from(df, r, "ema100", 0.2)["enter"].reindex(evo.index).fillna(False),
            }
            pmap = oos[oos.sym == s]["p"]
            variants["ML filter (p > median)"] = pd.Series([pmap.get(t, 0) > thr for t in evo.index], index=evo.index)
            variants["rule + ML"] = variants["rule filter (ema100 + ER>=0.2)"] & variants["ML filter (p > median)"]
            for name, en in variants.items():
                e2 = evo.assign(enter=en.astype(bool).to_numpy())
                res = simulate(dfo, e2, ExitRules(**EXIT))
                sc = metrics.scorecard(res, R.PPY[tf])
                rows.append(dict(variant=name, sym=s, sharpe=sc["sharpe"], ret=sc["total_return_%"],
                                 dd=sc["max_drawdown_%"], trades=sc["trades"],
                                 avgR=res.trades["R"].mean() if len(res.trades) else np.nan))
            bh = metrics.scorecard(R.backtest.buy_and_hold(dfo, **R.COST), R.PPY[tf])
            rows.append(dict(variant="buy & hold", sym=s, sharpe=bh["sharpe"], ret=bh["total_return_%"],
                             dd=bh["max_drawdown_%"], trades=1, avgR=np.nan))
        t = pd.DataFrame(rows).groupby("variant").agg(med_sharpe=("sharpe", "median"), pos=("sharpe", lambda x: (x > 0).mean()),
                                                     med_ret=("ret", "median"), med_dd=("dd", "median"),
                                                     trades=("trades", "sum"), avgR=("avgR", "median"))
        print("\nOOS strategy results (median across 10 dev symbols):")
        print(t.round(3).to_string())
        m = make_pipeline(StandardScaler(), LogisticRegression(C=0.3, max_iter=2000)).fit(allc[FEATURES], allc["R"] > 0)
        coef = pd.Series(m[-1].coef_[0], index=FEATURES).sort_values()
        print("model weights (standardized; + = more likely to win):", coef.round(2).to_dict())


if __name__ == "__main__":
    main()
