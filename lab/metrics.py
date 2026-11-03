"""Performance scorecard for a backtest Result."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .backtest import Result


def scorecard(res: Result, periods_per_year: float = 252) -> dict:
    r = res.returns
    eq = res.equity
    years = max(len(r) / periods_per_year, 1e-9)
    total = float((1 + r).prod() - 1)

    vol = r.std() * np.sqrt(periods_per_year)
    downside = r[r < 0].std() * np.sqrt(periods_per_year)
    dd = eq / eq.cummax() - 1

    t = res.trades
    wins = t[t["return"] > 0]["return"]
    losses = t[t["return"] <= 0]["return"]

    return {
        "total_return_%": 100 * total,
        "cagr_%": 100 * ((1 + total) ** (1 / years) - 1) if total > -1 else -100.0,
        "sharpe": (r.mean() * periods_per_year) / vol if vol > 0 else 0.0,
        "sortino": (r.mean() * periods_per_year) / downside if downside > 0 else 0.0,
        "max_drawdown_%": 100 * dd.min(),
        "volatility_%": 100 * vol,
        "trades": int(len(t)),
        "win_rate_%": 100 * len(wins) / len(t) if len(t) else 0.0,
        "profit_factor": wins.sum() / -losses.sum() if losses.sum() < 0 else float("inf") if len(wins) else 0.0,
        "avg_trade_%": 100 * t["return"].mean() if len(t) else 0.0,
        "exposure_%": 100 * (res.position != 0).mean(),
    }


def compare(results: dict[str, Result], periods_per_year: float = 252) -> pd.DataFrame:
    """Side-by-side scorecards, e.g. {'my_indicator': res, 'buy_hold': bh}."""
    return pd.DataFrame({k: scorecard(v, periods_per_year) for k, v in results.items()}).round(3)
