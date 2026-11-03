import sys; sys.path.insert(0,'.')
import pandas as pd
from multiprocessing import Pool
from run_qv import run, stats
JOBS = [(s, y, m) for s in ["META", "SPY", "QQQ", "AMD", "MU", "IWM"] for y in range(2019, 2027) for m in ["strong_regime", "peak_relaxed"]]
def job(a):
    s, y, m = a
    t = run(s, f"{y}-01-01", f"{y+1}-01-01", mode=m)
    t["year"], t["mode"] = y, m
    return t
if __name__ == "__main__":
    with Pool(2) as p:
        out = pd.concat(p.map(job, JOBS, chunksize=1))
    out.to_csv("qv_all_trades.csv", index=False)
    print("DONE", len(out))
