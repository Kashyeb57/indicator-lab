"""Year-by-year summary of the rules that reached a holdout (aggregates only, safe to publish).

Reads the local per-trade files (git-ignored) and writes research/yearly_summary.csv:
rule, year, period (dev = 2019-2023, holdout = 2024+), n, exp_R, win_pct, opt_usd, ret_pct.
Run: python research/yearly_summary.py
"""
from pathlib import Path

import pandas as pd

R = Path(__file__).resolve().parent


def by_year(df, rule, opt_col="opt"):
    g = df.groupby("year")
    out = pd.DataFrame({
        "n": g.size(),
        "exp_R": g["R"].mean(),
        "win_pct": g["R"].apply(lambda r: (r > 0).mean() * 100),
        "opt_usd": g[opt_col].mean() if opt_col else float("nan"),
    }).reset_index()
    out.insert(0, "rule", rule)
    return out


def both(stem):
    return pd.concat([pd.read_csv(R / f"{stem}_dev_trades.csv"), pd.read_csv(R / f"{stem}_holdout_trades.csv")])


rows = []
oc = both("open_color")
rows.append(by_year(oc[(oc.wait == "up to 2 candles") & (oc.ss == "SS slope agrees") & (oc.exit == "SATS")], "day_start"))
co = both("opening_continuation")
rows.append(by_year(co[(co.rule == "CONT gap>=2%") & co.exit.str.startswith("TD")], "opening_continuation"))
qv = pd.concat([pd.read_csv(R / "qv_standalone_dev_trades.csv.gz"), pd.read_csv(R / "qv_standalone_holdout_trades.csv")])
qv = qv[qv.version == "atr 0.4"].assign(year=lambda d: pd.to_datetime(d.day).dt.year)
rows.append(by_year(qv, "quant_velocity", "opt_model"))
for sym in ("QQQ", "SPY", "AMD"):
    d = pd.read_csv(R / f"noise_area_holdout_daily_{sym}.csv", parse_dates=["time"])
    y = d.groupby(d.time.dt.year)["0"].apply(lambda r: ((1 + r).prod() - 1) * 100)
    rows.append(pd.DataFrame({"rule": f"noise_area_{sym}", "year": y.index, "n": d.groupby(d.time.dt.year).size().values, "ret_pct": y.values}))

# The chart rule ("scalp": SATS flip kept by a SuperSmoother turn on that bar or 1 before, exit C).
# lab/forward.py reproduces the research trades exactly (research/forward_parity.py); each period runs
# separately, as the research did, so the volatility estimate starts at that period's first day.
import sys
sys.path.insert(0, str(R.parent))
from lab import forward  # noqa: E402

scalp = []
for sym in ["SPY", "QQQ", "IWM", "MU", "AMD"]:
    d = pd.read_csv(R.parent / "data" / "alpaca" / f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
    for lo, hi in (("2019-01-01", "2024-01-01"), ("2024-01-01", None)):
        part = d[(d.index >= lo) & ((d.index < hi) if hi else True)]
        scalp.append(forward.run_symbol(sym, part, lo, arms=("scalp",), iv_from_lo=True))
sc = pd.concat(scalp).assign(year=lambda t: pd.to_datetime(t.day).dt.year)
for name, part in (("dev", sc[sc.year <= 2023]), ("holdout", sc[sc.year >= 2024])):
    print(f"chart rule {name}: {len(part)} trades, {part.R.mean():+.3f} R, options {part.opt_model.mean():+.2f}")
rows.append(by_year(sc, "chart_rule", "opt_model"))

out = pd.concat(rows, ignore_index=True)
out["period"] = out.year.map(lambda y: "dev" if y <= 2023 else "holdout")
assert set(out.period) <= {"dev", "holdout"} and out.year.between(2019, 2026).all()
out.round(4).to_csv(R / "yearly_summary.csv", index=False)
print(out.round(3).to_string(index=False))
