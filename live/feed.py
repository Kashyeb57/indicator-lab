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


_RANGE = {"5d": "5d", "30d": "1mo", "60d": "3mo", "730d": "2y", "10y": "10y", "max": "max"}


def _yahoo_direct(symbol: str, interval: str, period: str) -> pd.DataFrame:
    """Fallback when yfinance returns nothing: call Yahoo's chart API directly."""
    import requests
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
    r = requests.get(url, params={"interval": interval, "range": _RANGE.get(period, period),
                                  "includePrePost": "false"},
                     headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
    r.raise_for_status()
    res = r.json()["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    off = res["meta"].get("gmtoffset", 0)
    idx = pd.to_datetime([t + off for t in res["timestamp"]], unit="s")
    df = pd.DataFrame({k: q[k] for k in ("open", "high", "low", "close", "volume")}, index=idx)
    return df.dropna()


def bars(symbol: str, tf: str) -> pd.DataFrame:
    """OHLCV bars for symbol/timeframe, index = exchange-local naive timestamps."""
    if tf not in TIMEFRAMES:
        raise ValueError(f"timeframe must be one of {list(TIMEFRAMES)}")
    interval, period, rule = TIMEFRAMES[tf]

    def load():
        try:  # direct Yahoo chart API first (yfinance 1.7/1.8 returns empty and takes ~25s)
            df = _yahoo_direct(symbol, interval, period)
            if not df.empty:
                return df
        except Exception:
            pass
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


def _rvol_from_5m(df: pd.DataFrame, lookback: int = 20) -> dict:
    """Relative volume from 5-minute bars (regular session).
    rvol      = today's cumulative volume up to the latest bar / average cumulative volume up to the
                same time of day over the previous `lookback` sessions
    rvol_open = today's 09:30-09:35 volume / average of that bar over the previous `lookback` sessions
    """
    if df.empty:
        return {"rvol": None, "rvol_open": None}
    day = df.index.normalize()
    tod = df.index.hour * 60 + df.index.minute
    today = day.max()
    t_now = tod[day == today].max()
    cum = df["volume"].groupby(day).cumsum()
    upto = cum[tod <= t_now].groupby(day[tod <= t_now]).last()
    prev = upto[upto.index < today].tail(lookback)
    first = df["volume"][tod == 570].groupby(day[tod == 570]).sum()
    prev_first = first[first.index < today].tail(lookback)
    out = {"rvol": None, "rvol_open": None, "asof": f"{t_now // 60:02d}:{t_now % 60:02d}"}
    if today in upto.index and len(prev) >= 5 and prev.mean() > 0:
        out["rvol"] = float(upto[today] / prev.mean())
    if today in first.index and len(prev_first) >= 5 and prev_first.mean() > 0:
        out["rvol_open"] = float(first[today] / prev_first.mean())
    return out


def rvol(symbol: str) -> dict:
    def load():
        raw = yf.Ticker(symbol).history(period="30d", interval="5m", auto_adjust=True, prepost=False)
        if raw.empty:
            return {"rvol": None, "rvol_open": None}
        raw.index = raw.index.tz_localize(None) if raw.index.tz is not None else raw.index
        return _rvol_from_5m(raw.rename(columns=str.lower)[["volume"]])
    return _cached(("rvol", symbol), 60, load)


def rvol_many(symbols: list[str]) -> dict:
    def load():
        raw = yf.download(symbols, period="30d", interval="5m", auto_adjust=True, prepost=False,
                          progress=False, group_by="ticker", threads=True)
        out = {}
        for s in symbols:
            try:
                d = (raw[s] if len(symbols) > 1 else raw).rename(columns=str.lower)[["volume"]].dropna()
                d.index = d.index.tz_localize(None) if d.index.tz is not None else d.index
                out[s] = _rvol_from_5m(d)
            except Exception:
                out[s] = {"rvol": None, "rvol_open": None}
        return out
    return _cached(("rvol_many", tuple(symbols)), 60, load)
