"""Command-line entry point.

Examples:
    python run.py backtest sma_cross SPY
    python run.py backtest sma_cross BTC-USD --interval 1d --start 2018-01-01 --param fast=10 --param slow=100
    python run.py optimize sma_cross SPY
    python run.py walkforward sma_cross SPY --train 756 --test 252
"""
import argparse
import ast
from pathlib import Path

from lab import backtest, data, metrics, walkforward
from lab.indicators import get

REPORTS = Path(__file__).parent / "reports"


def parse_params(items):
    out = {}
    for item in items or []:
        k, v = item.split("=", 1)
        try:
            out[k] = ast.literal_eval(v)
        except (ValueError, SyntaxError):
            out[k] = v
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["backtest", "optimize", "walkforward"])
    p.add_argument("indicator")
    p.add_argument("symbol")
    p.add_argument("--interval", default="1d")
    p.add_argument("--start", default="2010-01-01")
    p.add_argument("--end", default=None)
    p.add_argument("--fee-bps", type=float, default=1.0)
    p.add_argument("--slippage-bps", type=float, default=2.0)
    p.add_argument("--param", action="append", help="override a parameter, e.g. --param fast=10")
    p.add_argument("--train", type=int, default=756, help="walk-forward training bars")
    p.add_argument("--test", type=int, default=252, help="walk-forward test bars")
    p.add_argument("--plot", action="store_true", help="save an equity-curve PNG to reports/")
    a = p.parse_args()

    ind = get(a.indicator)
    df = data.load(a.symbol, a.interval, a.start, a.end)
    ppy = data.PERIODS_PER_YEAR.get(a.interval, 252)
    if a.symbol.endswith("-USD"):           # crypto trades every day
        ppy = ppy * 365 / 252
    bt = dict(fee_bps=a.fee_bps, slippage_bps=a.slippage_bps)
    params = {**ind.DEFAULTS, **parse_params(a.param)}
    print(f"{a.indicator} on {a.symbol} {a.interval}: {df.index[0].date()} -> {df.index[-1].date()} ({len(df)} bars)\n")

    if a.mode == "backtest":
        res = backtest.run(df, ind.signal(df, **params), params=params, **bt)
        bh = backtest.buy_and_hold(df, **bt)
        print("params:", params)
        print(metrics.compare({a.indicator: res, "buy_and_hold": bh}, ppy).to_string())
        if a.plot:
            save_plot({a.indicator: res, "buy_and_hold": bh}, f"{a.indicator}_{a.symbol}_{a.interval}")
    elif a.mode == "optimize":
        table = walkforward.grid_search(df, ind, periods_per_year=ppy, **bt)
        print("IN-SAMPLE ONLY - these numbers are optimistic; confirm with walkforward.\n")
        print(table.head(15).round(3).to_string())
    else:
        res, windows = walkforward.walk_forward(df, ind, a.train, a.test, periods_per_year=ppy, **bt)
        bh = backtest.buy_and_hold(df.loc[res.returns.index], **bt)
        print(windows.round(3).to_string(), "\n")
        print("OUT-OF-SAMPLE (stitched test windows):")
        print(metrics.compare({a.indicator + "_wf": res, "buy_and_hold": bh}, ppy).to_string())
        if a.plot:
            save_plot({a.indicator + "_wf": res, "buy_and_hold": bh}, f"{a.indicator}_{a.symbol}_wf")


def save_plot(results, name):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    REPORTS.mkdir(exist_ok=True)
    fig, ax = plt.subplots(figsize=(10, 5))
    for label, res in results.items():
        (res.equity / res.equity.iloc[0]).plot(ax=ax, label=label)
    ax.set_title(name); ax.set_ylabel("growth of $1"); ax.legend(); ax.grid(alpha=0.3)
    out = REPORTS / f"{name}.png"
    fig.savefig(out, dpi=120, bbox_inches="tight")
    print(f"\nsaved {out}")


if __name__ == "__main__":
    main()
