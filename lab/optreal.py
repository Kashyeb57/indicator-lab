"""Real option prices for ledger trades, from Alpaca's historical option data (free plan).

lab/options.py is a Black-Scholes MODEL (IV = 1.15 x realized vol). This module replaces the model
price with what the contract actually traded at: for each trade it finds the listed at-the-money
contract (0DTE for the index ETFs, that week's last expiry for single stocks, the same choice as the
research scripts) and reads its 1-minute trade bars at the entry and exit minute.

Limits, stated plainly:
- Alpaca has historical option TRADES and BARS (from Feb 2024) but no historical bid/ask quotes.
  Prices here are trade prints. The bid-ask cost is still the lab's model (lab.forward.half_spread)
  charged on each side, so 'net' = real prints minus a modelled spread; 'gross' = prints only.
- A contract that did not trade within LOOK minutes of the entry or exit is reported, not guessed.
Read-only: contract lists and market data. Keys come from .env and are never printed.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd

from .forward import SINGLE, half_spread

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data" / "options"
CONTRACTS_URL = "https://paper-api.alpaca.markets/v2/options/contracts"
BARS_URL = "https://data.alpaca.markets/v1beta1/options/bars"
LOOK = 3            # minutes a print may be away from the entry / exit minute
BAND = 0.10         # strikes fetched: +/- 10% around the reference price
OPT_COLUMNS = ["occ", "expiry", "dte", "strike", "opt_in", "opt_out", "opt_in_lag", "opt_out_lag",
               "opt_gross", "opt_net", "opt_status"]


def read_env(path=ROOT / ".env"):
    env = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    return env


class Client:
    """Small GET client: auth headers, paging, and a pause when the rate limit runs low."""

    def __init__(self, env=None):
        env = env or read_env()
        if not env.get("ALPACA_API_KEY") or not env.get("ALPACA_SECRET_KEY"):
            raise SystemExit("Missing ALPACA_API_KEY / ALPACA_SECRET_KEY in .env")
        self._h = {"APCA-API-KEY-ID": env["ALPACA_API_KEY"], "APCA-API-SECRET-KEY": env["ALPACA_SECRET_KEY"]}
        self.calls = 0

    def get(self, url, params):
        req = urllib.request.Request(url + "?" + urllib.parse.urlencode(params), headers=self._h)
        for attempt in range(6):
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    self.calls += 1
                    left = r.headers.get("X-Ratelimit-Remaining")
                    if left is not None and int(left) < 10:
                        time.sleep(8)
                    return json.loads(r.read())
            except urllib.error.HTTPError as e:
                if e.code == 429 or e.code >= 500:
                    time.sleep(5 * (attempt + 1))
                    continue
                raise
            except (urllib.error.URLError, TimeoutError):
                time.sleep(5 * (attempt + 1))
        raise RuntimeError("Alpaca request failed after 6 tries")

    def contracts(self, **params):
        out, token = [], None
        while True:
            p = dict(params, limit=1000)
            if token:
                p["page_token"] = token
            d = self.get(CONTRACTS_URL, p)
            out += d.get("option_contracts") or []
            token = d.get("next_page_token")
            if not token:
                return out

    def bars(self, occ, start, end):
        out, token = [], None
        while True:
            p = dict(symbols=occ, timeframe="1Min", start=start, end=end, limit=10000)
            if token:
                p["page_token"] = token
            d = self.get(BARS_URL, p)
            out += (d.get("bars") or {}).get(occ) or []
            token = d.get("next_page_token")
            if not token:
                return out


def _contracts_for_day(client, sym, day, call, ref_px, today):
    """Listed contracts of one type expiring within 10 days of `day`, strikes near ref_px (disk cache)."""
    kind = "call" if call else "put"
    path = CACHE / "contracts" / f"{sym}_{day:%Y%m%d}_{kind}.json"
    if path.exists():
        d = json.loads(path.read_text())
        if d["lo"] <= ref_px <= d["hi"]:
            return d["contracts"]
    lo, hi = ref_px * (1 - BAND), ref_px * (1 + BAND)
    base = dict(underlying_symbols=sym, type=kind, expiration_date_gte=f"{day:%Y-%m-%d}",
                expiration_date_lte=f"{day + pd.Timedelta(days=10):%Y-%m-%d}",
                strike_price_gte=f"{lo:.2f}", strike_price_lte=f"{hi:.2f}")
    rows = []
    # expired contracts are 'inactive', live ones 'active'; only a recent day can still have live ones
    recent = day + pd.Timedelta(days=10) >= today
    for status in (("inactive", "active") if recent else ("inactive",)):
        rows += client.contracts(status=status, **base)
    cs = sorted({(c["expiration_date"], float(c["strike_price"]), c["symbol"]) for c in rows})
    if day < today:                                 # a past day's listing no longer changes
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"lo": lo, "hi": hi, "contracts": cs}))
    return [list(c) for c in cs]


def choose(contracts, sym, day, spot):
    """The research scripts' contract: ATM strike; 0DTE for ETFs, the week's last expiry for single stocks.
    Falls back to the nearest later expiry when that one is not listed. Returns (occ, expiry, strike) or None."""
    exps = sorted({pd.Timestamp(c[0]) for c in contracts})
    exps = [e for e in exps if e >= day]
    if not exps:
        return None
    if sym in SINGLE:
        friday = day + pd.Timedelta(days=4 - day.weekday())
        week = [e for e in exps if e <= friday]
        exp = week[-1] if week else exps[0]
    else:
        exp = exps[0]
    strikes = [(abs(c[1] - spot), c[1], c[2]) for c in contracts if pd.Timestamp(c[0]) == exp]
    if not strikes:
        return None
    _, k, occ = min(strikes)
    return occ, exp, k


def _day_bars(client, occ, day, today):
    """One contract's 1-min trade bars for one session, indexed by New York minute (disk cache)."""
    path = CACHE / "bars" / f"{occ}_{day:%Y%m%d}.csv"
    if path.exists():
        return pd.read_csv(path, index_col=0, parse_dates=True)
    ny = lambda h, m: (day + pd.Timedelta(hours=h, minutes=m)).tz_localize("America/New_York").tz_convert("UTC")
    end = min(ny(16, 1), pd.Timestamp.now(tz="UTC") - pd.Timedelta(minutes=16))   # free plan: no OPRA data newer than 15 min (403)
    raw = client.bars(occ, ny(9, 30).strftime("%Y-%m-%dT%H:%M:%SZ"), end.strftime("%Y-%m-%dT%H:%M:%SZ"))
    df = pd.DataFrame(raw, columns=["t", "o", "h", "l", "c", "v", "n", "vw"])
    df.index = pd.to_datetime(df.pop("t"), utc=True).dt.tz_convert("America/New_York").dt.tz_localize(None)
    df.index.name = "time"
    if day < today:
        path.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(path)
    return df


def price_at(bars: pd.DataFrame, t: pd.Timestamp, kind: str, look: int = LOOK):
    """Option price for a stock fill at minute `t`. kind = how the stock fill was taken:
    'o' the minute's open (entries, SATS-flip exits), 'c' its close (time exits), 'vw' inside it (stops).
    If the contract did not trade in that minute: the closest print within `look` minutes, earlier first
    for 'c'/'vw', later first for 'o'. Returns (price, lag in minutes) or (None, None)."""
    if len(bars) == 0:
        return None, None
    one = pd.Timedelta(minutes=1)
    if t in bars.index:
        return float(bars.at[t, kind]), 0
    before = [(t - k * one, "c", -k) for k in range(1, look + 1)]
    after = [(t + k * one, "o", k) for k in range(1, look + 1)]
    for when, col, lag in (after + before if kind == "o" else before + after):
        if when in bars.index:
            return float(bars.at[when, col]), lag
    return None, None


def price_trade(client, tr, today=None) -> dict:
    """Real option result for one ledger row (a mapping with sym, day, side, entry, entry_time,
    exit_time, exit_px). Money is per contract (x100)."""
    today = pd.Timestamp(today) if today is not None else pd.Timestamp.now(tz="America/New_York").tz_localize(None).normalize()
    out = dict.fromkeys(OPT_COLUMNS)
    sym, day, call = tr["sym"], pd.Timestamp(tr["day"]), tr["side"] > 0
    pick = choose(_contracts_for_day(client, sym, day, call, float(tr["entry"]), today), sym, day, float(tr["entry"]))
    if pick is None:
        out["opt_status"] = "no_contract"
        return out
    occ, exp, k = pick
    out.update(occ=occ, expiry=exp.strftime("%Y-%m-%d"), dte=(exp - day).days, strike=k)
    bars = _day_bars(client, occ, day, today)
    p_in, lag_in = price_at(bars, pd.Timestamp(tr["entry_time"]), "o")
    p_out, lag_out = price_at(bars, pd.Timestamp(tr["exit_time"]), tr["exit_px"])
    out.update(opt_in=p_in, opt_out=p_out, opt_in_lag=lag_in, opt_out_lag=lag_out)
    if p_in is None or p_out is None:
        out["opt_status"] = "no_print_entry" if p_in is None else "no_print_exit"
        return out
    out["opt_gross"] = 100 * (p_out - p_in)
    out["opt_net"] = 100 * (max(p_out - half_spread(sym, p_out), 0) - (p_in + half_spread(sym, p_in)))
    out["opt_status"] = "ok"
    return out
