"""Data layer: download OHLCV bars and cache them locally.

Bars are cached as CSV in data/ so repeated tests are fast and reproducible.
Columns are always: open, high, low, close, volume (lowercase), indexed by timestamp.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

# How many bars per year each interval has (used for annualising metrics).
PERIODS_PER_YEAR = {
    "1d": 252, "1wk": 52, "1mo": 12,
    "1h": 252 * 6.5, "60m": 252 * 6.5, "30m": 252 * 13, "15m": 252 * 26, "5m": 252 * 78,
}


def _cache_path(symbol: str, interval: str, start: str | None, end: str | None) -> Path:
    safe = symbol.replace("/", "-").replace("^", "IDX_").replace("=", "_")
    return DATA_DIR / f"{safe}_{interval}_{start or 'max'}_{end or 'now'}.csv"


def load(symbol: str, interval: str = "1d", start: str | None = "2010-01-01",
         end: str | None = None, refresh: bool = False) -> pd.DataFrame:
    """Return OHLCV bars for `symbol`, using the local cache when present.

    Note: Yahoo limits intraday history (e.g. 15m ~ last 60 days, 1h ~ last 730 days).
    """
    path = _cache_path(symbol, interval, start, end)
    if path.exists() and not refresh:
        return pd.read_csv(path, index_col=0, parse_dates=True)

    import yfinance as yf  # imported lazily so the rest of the lab works offline

    raw = yf.download(symbol, start=start, end=end, interval=interval,
                      auto_adjust=True, progress=False, multi_level_index=False)
    if raw.empty:
        raise ValueError(f"No data returned for {symbol} ({interval})")
    df = raw.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]].dropna()
    df.index.name = "time"
    DATA_DIR.mkdir(exist_ok=True)
    df.to_csv(path)
    return df


def from_csv(path: str | Path) -> pd.DataFrame:
    """Load bars from your own CSV (e.g. a TradingView export). Needs a time column + OHLC."""
    df = pd.read_csv(path)
    df.columns = [c.strip().lower() for c in df.columns]
    tcol = next(c for c in df.columns if c in ("time", "date", "datetime", "timestamp"))
    if pd.api.types.is_numeric_dtype(df[tcol]):
        df[tcol] = pd.to_datetime(df[tcol], unit="s")
    else:
        df[tcol] = pd.to_datetime(df[tcol])
    df = df.set_index(tcol).sort_index()
    if "volume" not in df.columns:
        df["volume"] = 0.0
    return df
