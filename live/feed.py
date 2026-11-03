"""Live market data feed (Yahoo Finance, polled).

Yahoo intraday data for US stocks is close to real time but can lag a little;
treat it as a research feed. A true tick feed (Finnhub / Alpaca websocket) can be
plugged in here later without touching the rest of the app.
"""
from __future__ import annotations

import threading
import time

import pandas as pd
import yfinance as yf

# timeframe -> (yahoo interval to download, history period, resample rule or None)
TIMEFRAMES = {
    "1m":  ("1m",  "5d",   None),
    "3m":  ("1m",  "5d",   "3min"),
    "5m":  ("5m",  "30d",  None),
    "15m": ("15m", "60d",  None),
    "30m": ("30m", "60d",  None),
    "1h":  ("60m", "730d", None),
    "4h":  ("60m", "730d", "4h"),
    "1d":  ("1d",  "10y",  None),
    "1w":  ("1wk", "max",  None),
}

_cache: dict = {}
_lock = threading.Lock()
TTL = 10  # seconds a download is reused before refreshing


def _cached(key, ttl, fn):
    now = time.time()
    with _lock:
        hit = _cache.get(key)
        if hit and now - hit[0] < ttl:
            return hit[1]
    val = fn()
    with _lock:
        _cache[key] = (now, val)
    return val


def bars(symbol: str, tf: str) -> pd.DataFrame:
    """OHLCV bars for symbol/timeframe, index = exchange-local naive timestamps."""
    if tf not in TIMEFRAMES:
        raise ValueError(f"timeframe must be one of {list(TIMEFRAMES)}")
    interval, period, rule = TIMEFRAMES[tf]

    def load():
        raw = yf.Ticker(symbol).history(period=period, interval=interval, auto_adjust=True, prepost=False)
        if raw.empty:
            raise ValueError(f"No data for {symbol}")
        df = raw.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]].dropna()
        if df.index.tz is not None:
            df.index = df.index.tz_localize(None)  # keep exchange-local clock time
        return df

    df = _cached(("bars", symbol, interval, period), TTL, load)
    if rule:
        # 4h bars start at the 9:30 open like TradingView; minute bins align naturally
        kw = {"origin": "start_day", "offset": "9h30min"} if rule == "4h" else {}
        df = (df.resample(rule, **kw)
                .agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"})
                .dropna())
    return df


def quotes(symbols: list[str]) -> list[dict]:
    """Last price and % change vs previous close for a watchlist."""
    def load():
        out = []
        raw = yf.download(symbols, period="5d", interval="1d", auto_adjust=True,
                          progress=False, group_by="ticker", threads=True)
        for s in symbols:
            try:
                c = (raw[s] if len(symbols) > 1 else raw)["Close"].dropna()
                last, prev = float(c.iloc[-1]), float(c.iloc[-2])
                out.append({"symbol": s, "last": last, "change_pct": 100 * (last / prev - 1)})
            except Exception:
                out.append({"symbol": s, "last": None, "change_pct": None})
        return out

    return _cached(("quotes", tuple(symbols)), 20, load)
