"""Check what Alpaca option data this account can access (keys from .env, never printed)."""
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from alpaca_download import read_env

env = read_env()
H = {"APCA-API-KEY-ID": env["ALPACA_API_KEY"], "APCA-API-SECRET-KEY": env["ALPACA_SECRET_KEY"]}


def get(url, params):
    req = urllib.request.Request(url + "?" + urllib.parse.urlencode(params), headers=H)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return 200, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:200]


# 1) contract list (expired contracts too) for MU around a past Friday
code, d = get("https://paper-api.alpaca.markets/v2/options/contracts",
              dict(underlying_symbols="MU", expiration_date="2024-06-14", status="inactive", limit=5))
print("contracts (expired, MU 2024-06-14):", code, [c["symbol"] for c in d.get("option_contracts", [])][:3] if code == 200 else d)
sym = d["option_contracts"][0]["symbol"] if code == 200 and d.get("option_contracts") else None

# 2) historical 1-minute bars for one expired contract
if sym:
    code, b = get("https://data.alpaca.markets/v1beta1/options/bars",
                  dict(symbols=sym, timeframe="1Min", start="2024-06-10", end="2024-06-15", limit=1000))
    bars = b.get("bars", {}).get(sym, []) if code == 200 else []
    print("1-min bars for", sym, ":", code, f"{len(bars)} bars", bars[:1] if bars else b if code != 200 else "")

# 3) earliest available history
code, b = get("https://data.alpaca.markets/v1beta1/options/bars",
              dict(symbols="SPY240102C00475000", timeframe="1Min", start="2024-01-02", end="2024-01-03", limit=5))
print("SPY 0DTE Jan 2, 2024:", code, len(b.get("bars", {}).get("SPY240102C00475000", [])) if code == 200 else b)
code, b = get("https://data.alpaca.markets/v1beta1/options/bars",
              dict(symbols="SPY240216C00500000", timeframe="1Min", start="2024-02-16", end="2024-02-17", limit=5))
print("SPY 0DTE Feb 16, 2024:", code, len(b.get("bars", {}).get("SPY240216C00500000", [])) if code == 200 else b)

# 4) live quotes (bid/ask) access
code, q = get("https://data.alpaca.markets/v1beta1/options/snapshots/MU", dict(feed="indicative", limit=1))
print("latest option snapshot (indicative feed):", code, "ok" if code == 200 else q)
