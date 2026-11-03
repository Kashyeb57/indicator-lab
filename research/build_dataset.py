"""Download the research dataset to data/research/<tf>/<SYMBOL>.csv (run on a machine with internet).

DEV symbols are used for all development. HOLDOUT symbols are only touched once, for the final test.
"""
import sys
import time
from pathlib import Path

import yfinance as yf

DEV = ["MU", "NVDA", "AMD", "TSLA", "AAPL", "META", "COIN", "SPY", "QQQ", "XOM"]
HOLDOUT = ["MSFT", "AMZN", "GOOGL", "AVGO", "JPM", "NFLX", "IWM", "SMH", "CAT", "UNH"]
JOBS = {  # tf: (yahoo interval, kwargs)
    "5m": ("5m", dict(period="60d")),
    "15m": ("15m", dict(period="60d")),
    "1h": ("60m", dict(period="730d")),
    "1d": ("1d", dict(start="2010-01-01")),
}
OUT = Path(__file__).resolve().parent.parent / "data" / "research"

for tf, (interval, kw) in JOBS.items():
    (OUT / tf).mkdir(parents=True, exist_ok=True)
    for sym in DEV + HOLDOUT:
        path = OUT / tf / f"{sym}.csv"
        if path.exists() and "--refresh" not in sys.argv:
            continue
        for attempt in range(3):
            try:
                raw = yf.Ticker(sym).history(interval=interval, auto_adjust=True, prepost=False, **kw)
                df = raw.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]].dropna()
                if df.index.tz is not None:
                    df.index = df.index.tz_localize(None)
                df.index.name = "time"
                df.to_csv(path)
                print(tf, sym, len(df), df.index[0], "->", df.index[-1], flush=True)
                break
            except Exception as e:
                print("retry", tf, sym, e, flush=True)
                time.sleep(2)
print("DONE")
