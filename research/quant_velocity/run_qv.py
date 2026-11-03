import sys, os, io, contextlib, tempfile
sys.path.insert(0, "/mnt/user-data/outputs/indicator-lab"); sys.path.insert(0, ".")
import numpy as np, pandas as pd
import qv_modes as Q
from lab.odte import resample

def bars5(sym, start, end, warm_days=10):
    df = pd.read_csv(f"/home/claude/adata/{sym}_1m.csv.gz", index_col=0, parse_dates=True)
    s0 = pd.Timestamp(start) - pd.Timedelta(days=warm_days)
    df = df[(df.index >= s0) & (df.index < end)]
    return resample(df, 5)

def run(sym, start, end, mode="strong_regime", cost_bps_side=3.0):
    b = bars5(sym, start, end)
    f = b.reset_index().rename(columns={b.index.name or "index": "timestamp"})
    f.columns = ["timestamp", "open", "high", "low", "close", "volume"]
    path = tempfile.mktemp(suffix=".csv"); f.to_csv(path, index=False)
    with contextlib.redirect_stdout(io.StringIO()):
        Q.run_backtest(symbol=sym, mode=mode, overrides={"data_path": path}, generate_plots=False, save_outputs=False)
    t = Q.LAST_TRADES.copy() if hasattr(Q, "LAST_TRADES") else pd.DataFrame()
    os.remove(path)
    if t.empty:
        return t
    t["entry_time"] = f["timestamp"].iloc[t.entry_idx.to_numpy()].to_numpy()
    t["exit_time"] = f["timestamp"].iloc[t.exit_idx.to_numpy()].to_numpy()
    t = t[t.entry_time >= pd.Timestamp(start)]
    t["net_pct"] = t.pnl_pct - 2 * cost_bps_side / 1e4
    t["sym"] = sym
    return t

def stats(t):
    if t.empty: return dict(trades=0)
    g, n = t.pnl_pct, t.net_pct
    pf = lambda x: x[x > 0].sum() / -x[x <= 0].sum() if (x <= 0).any() else np.inf
    return dict(trades=len(t), win=100*(g > 0).mean(), avg_gross=100*g.mean(), pf_gross=pf(g),
                ret_gross=100*((1+g).prod()-1), avg_net=100*n.mean(), pf_net=pf(n), ret_net=100*((1+n).prod()-1),
                hold_bars=(t.exit_idx - t.entry_idx).mean())
