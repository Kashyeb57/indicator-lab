"""Forward ledger: run the three frozen rules on every NEW session and keep the trades in one file.

  python research/forward_ledger.py            update bars, add new trades, price their options, print the score
  python research/forward_ledger.py show       print the score only (no downloads)
  python research/forward_ledger.py backfill   real option prices for the 2024+ day_start / open_cont trades that
                                               were already reported with MODEL prices (descriptive, no new verdict)

Run it any time after the close (or days later: it catches up). Rules = lab/forward.py, pre-registered in
PROGRESS.md on 2026-11-09 before the first forward session. Nothing here places an order.
Files: research/forward_ledger.csv (the ledger, append-only), data/forward/ (1-min bars from 2026-11-04,
gitignored), data/options/ (contract lists + option bars cache, gitignored).
"""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))
import numpy as np
import pandas as pd

from lab import forward, optreal

SYMS = ["SPY", "QQQ", "IWM", "MU", "AMD"]
FORWARD_START = "2026-11-10"      # first session after the pre-registration
WARM_START = "2026-08-03"         # fixed, so every run rebuilds the same SATS state
CHECKPOINT = 60                   # sessions; the pass rule is read once, there
COST_BPS = 2.0                    # stock round trip, basis points (pre-registered; spread + slippage, no commission)
LEDGER = ROOT / "research" / "forward_ledger.csv"
FWD = ROOT / "data" / "forward"
KEY = ["arm", "sym", "signal_time"]
TIMES = ["day", "signal_time", "entry_time", "exit_time"]


def ny_now():
    return pd.Timestamp.now(tz="America/New_York").tz_localize(None)


def update_bars(sym, client_env):
    """Append complete sessions of 1-min bars (SIP, split-adjusted, 09:30-15:59) to data/forward/."""
    from alpaca_download import fetch
    path = FWD / f"{sym}_1m.csv.gz"
    old = pd.read_csv(path, index_col=0, parse_dates=True) if path.exists() else None
    start = (old.index[-1] + pd.Timedelta(minutes=1)) if old is not None and len(old) else pd.Timestamp("2026-11-04")
    start_utc = start.tz_localize("America/New_York").tz_convert("UTC")
    end_utc = datetime.now(timezone.utc) - timedelta(minutes=20)     # free plan: SIP needs a 15-min delay
    if start_utc >= end_utc:
        return old
    rows = fetch(sym, start_utc.isoformat(), end_utc.isoformat(), client_env["ALPACA_API_KEY"],
                 client_env["ALPACA_SECRET_KEY"], "sip")
    if not rows:
        return old
    df = pd.DataFrame(rows)
    df["time"] = pd.to_datetime(df["t"], utc=True).dt.tz_convert("America/New_York").dt.tz_localize(None)
    df = df.rename(columns={"o": "open", "h": "high", "l": "low", "c": "close", "v": "volume"})
    df = df.set_index("time")[["open", "high", "low", "close", "volume"]].sort_index().between_time("09:30", "15:59")
    now = ny_now()
    if now < now.normalize() + pd.Timedelta(hours=16, minutes=20):   # today's session is not complete yet
        df = df[df.index < now.normalize()]
    out = pd.concat([old, df]) if old is not None else df
    out = out[~out.index.duplicated()].sort_index()
    FWD.mkdir(parents=True, exist_ok=True)
    out.to_csv(path, compression="gzip")
    return out


def bars_for(sym):
    hist = pd.read_csv(ROOT / "data" / "alpaca" / f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
    hist = hist[hist.index >= WARM_START]
    path = FWD / f"{sym}_1m.csv.gz"
    if path.exists():
        new = pd.read_csv(path, index_col=0, parse_dates=True)
        hist = pd.concat([hist, new[new.index > hist.index[-1]]])
    return hist


def add_cost(t):
    """Stock result in basis points of the entry price (1 bp = 0.01%), before and after the round-trip cost.
    R (ATR units) weights quiet days more; bps is what one share actually earned."""
    t = t.copy()
    t["bps"] = 1e4 * t["usd_share"] / t["entry"]
    t["bps_net"] = t["bps"] - COST_BPS
    return t


def price_options(t, client, label=""):
    """Fill the real-option columns for rows that do not have a final answer yet."""
    for c in optreal.OPT_COLUMNS:
        if c not in t.columns:
            t[c] = None
    today = ny_now().normalize()
    todo = t.index[t["opt_status"].isna() & (pd.to_datetime(t["day"]) < today)]
    for n, i in enumerate(todo, 1):
        res = optreal.price_trade(client, t.loc[i], today=today)
        for c, v in res.items():
            t.at[i, c] = v
        if n % 100 == 0:
            print(f"  {label}options priced: {n}/{len(todo)} ({client.calls} requests)", flush=True)
    return t


def score(t, title):
    print(f"\n{title}")
    if not len(t):
        print("  no trades yet")
        return
    ok = t[t["opt_status"] == "ok"]

    def line(g):
        o = g[g["opt_status"] == "ok"]
        return pd.Series({"n": len(g), "win%": (g.R > 0).mean(), "exp R": g.R.mean(), "stock bps": g.bps.mean(),
                          f"bps after {COST_BPS:g}": g.bps_net.mean(),
                          "opt n": len(o), "opt real net $": o.opt_net.astype(float).mean(),
                          "opt real gross $": o.opt_gross.astype(float).mean(), "opt model $": o.opt_model.mean()})

    fmt = {"n": "{:.0f}".format, "win%": "{:.1%}".format, "exp R": "{:+.3f}".format, "stock bps": "{:+.2f}".format,
           f"bps after {COST_BPS:g}": "{:+.2f}".format,
           "opt n": "{:.0f}".format, "opt real net $": "{:+.2f}".format, "opt real gross $": "{:+.2f}".format,
           "opt model $": "{:+.2f}".format}
    pd.set_option("display.width", 200)
    print(t.groupby("arm").apply(line, include_groups=False).to_string(formatters=fmt))
    print("\nby symbol:")
    print(t.groupby(["arm", "sym"]).apply(line, include_groups=False).to_string(formatters=fmt))
    miss = t["opt_status"].fillna("pending").value_counts()
    print("\noption price status:", ", ".join(f"{k} {v}" for k, v in miss.items()),
          f"| prints more than 1 min away: {int((ok.opt_in_lag.abs() > 1).sum() + (ok.opt_out_lag.abs() > 1).sum())}")


def read_ledger():
    if not LEDGER.exists():
        return pd.DataFrame(columns=forward.COLUMNS + ["bps", "bps_net"] + optreal.OPT_COLUMNS)
    return pd.read_csv(LEDGER, parse_dates=TIMES)


def forward_run(download=True):
    led = read_ledger()
    sessions = 0
    if download:
        env = optreal.read_env()
        client = optreal.Client(env)
        new_rows = []
        for sym in SYMS:
            update_bars(sym, env)
            t = add_cost(forward.run_symbol(sym, bars_for(sym), FORWARD_START))
            new_rows.append(t)
        cur = pd.concat(new_rows, ignore_index=True) if new_rows else led.iloc[:0]
        known = set(map(tuple, led[KEY].astype(str).to_numpy()))
        is_new = [tuple(r) not in known for r in cur[KEY].astype(str).to_numpy()]
        if len(led) and len(cur):                    # stored rows never change; say so if a rerun disagrees
            both = led.merge(cur, on=KEY, suffixes=("", "_now"))
            drift = int((~np.isclose(both.R, both.R_now)).sum())
            if drift:
                print(f"WARNING: {drift} stored trades would come out differently now (data revision?). Stored rows kept.")
        add = cur[is_new]
        led = pd.concat([led, add], ignore_index=True) if len(add) else led
        led = price_options(led, client)
        led = led.sort_values(["entry_time", "arm", "sym"], kind="stable").reset_index(drop=True)
        led.to_csv(LEDGER, index=False)
        print(f"{len(add)} new trades added; ledger has {len(led)} ({client.calls} option-data requests)")
    path = FWD / "SPY_1m.csv.gz"
    if path.exists():
        idx = pd.read_csv(path, index_col=0, parse_dates=True).index
        sessions = len(pd.unique(idx[idx >= FORWARD_START].normalize()))
    score(led, f"FORWARD LEDGER from {FORWARD_START}: {sessions} of {CHECKPOINT} sessions "
               f"({'CHECKPOINT REACHED - read the pass rule in PROGRESS.md' if sessions >= CHECKPOINT else 'running numbers, not a verdict'})")


def backfill():
    """Real prices for trades already reported with model prices (2024+; option data starts Feb 2024)."""
    out = ROOT / "research" / "forward_backfill_trades.csv"
    if out.exists():
        t = pd.read_csv(out, parse_dates=TIMES)
    else:
        parts = []
        for sym in SYMS:
            d = pd.read_csv(ROOT / "data" / "alpaca" / f"{sym}_1m.csv.gz", index_col=0, parse_dates=True)
            parts.append(forward.run_symbol(sym, d[d.index >= "2023-11-01"], "2024-01-01",
                                            arms=("day_start", "open_cont"), iv_from_lo=True))
        t = add_cost(pd.concat(parts, ignore_index=True))
    client = optreal.Client()
    try:
        t = price_options(t, client, label="backfill ")
    finally:
        t.to_csv(out, index=False)                   # keep what was priced even if the run is interrupted
    score(t, "BACKFILL 2024-01 .. 2026-11-03 (same trades as the reported holdout; real option prints)")
    ok = t[t["opt_status"] == "ok"]
    print("\nsame trades, model vs real (only trades with real prints):")
    print(ok.groupby("arm").apply(lambda g: pd.Series({
        "n": len(g), "model $": g.opt_model.mean(), "real net $": g.opt_net.astype(float).mean(),
        "real gross $": g.opt_gross.astype(float).mean(), "premium paid $": 100 * g.opt_in.astype(float).mean(),
        "median real net $": g.opt_net.astype(float).median()}), include_groups=False).round(2).to_string())


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "run"
    if mode == "backfill":
        backfill()
    else:
        forward_run(download=(mode != "show"))
