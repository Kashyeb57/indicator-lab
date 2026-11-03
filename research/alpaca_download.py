"""Download years of 1-minute bars from Alpaca into data/alpaca/<SYMBOL>_1m.csv.gz

Keys are read from the private .env file in the repo root (ALPACA_API_KEY, ALPACA_SECRET_KEY).
They are never printed. Regular session only (09:30-15:59 New York time), split-adjusted.

Usage:  python research/alpaca_download.py [SPY QQQ IWM] [--start 2019-01-01]
"""
import gzip
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "alpaca"
URL = "https://data.alpaca.markets/v2/stocks/{sym}/bars"


def read_env(path=ROOT / ".env"):
    env = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def fetch(sym, start, end, key, secret, feed):
    params = dict(timeframe="1Min", start=start, end=end, limit=10000, adjustment="split", feed=feed)
    rows, token = [], None
    while True:
        if token:
            params["page_token"] = token
        req = urllib.request.Request(URL.format(sym=sym) + "?" + urllib.parse.urlencode(params),
                                     headers={"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": secret})
        for attempt in range(5):
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    data = json.loads(r.read())
                break
            except urllib.error.HTTPError as e:
                if e.code == 429:            # rate limit: back off
                    time.sleep(3 * (attempt + 1)); continue
                raise
        rows += data.get("bars") or []
        token = data.get("next_page_token")
        if not token:
            return rows


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    syms = args or ["SPY", "QQQ", "IWM"]
    start = sys.argv[sys.argv.index("--start") + 1] if "--start" in sys.argv else "2019-01-01"
    env = read_env()
    key, secret = env.get("ALPACA_API_KEY"), env.get("ALPACA_SECRET_KEY")
    if not key or not secret:
        sys.exit("Missing ALPACA_API_KEY / ALPACA_SECRET_KEY in .env")
    OUT.mkdir(parents=True, exist_ok=True)
    end_all = datetime.now(timezone.utc) - timedelta(minutes=20)   # free plan: no SIP data from the last 15 min
    for sym in syms:
        feed = "sip"
        frames = []
        y0 = pd.Timestamp(start, tz="UTC")
        while y0 < end_all:
            y1 = min(y0 + pd.DateOffset(months=3), pd.Timestamp(end_all))
            try:
                rows = fetch(sym, y0.isoformat(), y1.isoformat(), key, secret, feed)
            except urllib.error.HTTPError as e:
                if e.code == 403 and feed == "sip":
                    print("SIP not allowed on this plan -> using IEX feed", flush=True)
                    feed = "iex"; continue
                if e.code in (401, 403):
                    sys.exit(f"Alpaca refused the keys (HTTP {e.code}). Check .env.")
                raise
            if rows:
                frames.append(pd.DataFrame(rows))
            print(f"{sym} {y0:%Y-%m}..{y1:%Y-%m}: {len(rows):,} bars", flush=True)
            y0 = y1
        df = pd.concat(frames, ignore_index=True)
        df["time"] = pd.to_datetime(df["t"], utc=True).dt.tz_convert("America/New_York").dt.tz_localize(None)
        df = df.rename(columns={"o": "open", "h": "high", "l": "low", "c": "close", "v": "volume"})
        df = df.set_index("time")[["open", "high", "low", "close", "volume"]].sort_index()
        df = df[~df.index.duplicated()]
        df = df.between_time("09:30", "15:59")
        path = OUT / f"{sym}_1m.csv.gz"
        df.to_csv(path, compression="gzip")
        print(f"SAVED {sym}: {len(df):,} bars {df.index[0]} -> {df.index[-1]} (feed={feed})", flush=True)
    print("DONE")


if __name__ == "__main__":
    main()
