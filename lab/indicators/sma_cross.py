"""Template indicator: simple moving-average crossover.

Copy this file when porting a Pine Script indicator. Keep compute() matching the
Pine lines exactly (same formulas, same lengths) so parity checks pass.
"""
import pandas as pd

DEFAULTS = {"fast": 20, "slow": 50, "allow_short": False}
GRID = {"fast": [10, 20, 30], "slow": [50, 100, 200]}


def compute(df: pd.DataFrame, fast: int = 20, slow: int = 50, **_) -> pd.DataFrame:
    return pd.DataFrame({
        "fast_ma": df["close"].rolling(fast).mean(),   # Pine: ta.sma(close, fast)
        "slow_ma": df["close"].rolling(slow).mean(),
    })


def signal(df: pd.DataFrame, fast: int = 20, slow: int = 50, allow_short: bool = False, **_) -> pd.Series:
    if fast >= slow:
        return pd.Series(0.0, index=df.index)
    lines = compute(df, fast, slow)
    up = lines["fast_ma"] > lines["slow_ma"]
    pos = up.astype(float)
    if allow_short:
        pos = pos.where(up, -1.0)
    return pos.where(lines["slow_ma"].notna(), 0.0)
