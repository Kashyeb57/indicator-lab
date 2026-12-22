"""Paper bot: trades the chart rule in an Alpaca PAPER account, one cycle per run (cron, every minute).

Entry (Joyeb 2026-12-19, research/bot_5m_twin.py): the chart's TWO-COLOUR triangle on 5m candles
(lab.forward.TfCtx.twin_signals): a SATS flip kept by a SuperSmoother 12/26 turn on the flip candle or 1 before
(the old 3m rule, now on 5m) and an Ultimate Smoother 12/26 turn the same way on that candle or 1 before. Entry at
market right after the 5m candle closes. Exits on 5m candles too (Joyeb 2026-12-19, "we will drop the 3 min"): a 5m
candle CLOSES past the 1 ATR stop (ATR of the 5m signal candle; a wick through it does not count), the 5m SATS trend flips
against the trade (the chart's grey FLAT circle or an opposite triangle), or the day's cutoff; no time limit (the
30 minutes went on 2026-12-19, Joyeb: "when trend is on my side, why should I get out"). Take profit off for now
(Joyeb 2026-12-19; it was the position up $300 a contract on MU options, checked every run).
Hours, by the signal candle's close: stock and options from 8:30 CT, stock to 2:55 CT, options to 2:20 CT; the end of
each window is also that sleeve's cutoff (all its trades closed by then). On a half day both cutoffs move earlier with
the close: a 12:00 CT close means stock 11:55, options 11:20 CT (Joyeb, 2026-12-22).
Bars: Alpaca IEX 1-min, last 10 days (gives the same signals as long history, checked Oct-Dec 2026).

Sleeves, each switched on/off by the owner on the website (all OFF until he switches them on):
  stock    SPY and MU, 1 share a trade, long or short (no stop order at the broker: the bot checks closes)
  mu_opt   MU calls (long signal) / puts (short signal) at the nearest expiry
  (SPY options removed, Joyeb 2026-12-19)
  Options: 1 contract a trade at the strike nearest the price (at the money); no loss limits (Joyeb, 2026-12-13,
  size 1 on 2026-12-15). On expiry day Alpaca takes no OPENING orders after 15:15
  New York and auto-liquidates from 15:30; closing orders are still accepted. Their stop is
  on the underlying's 5m close, like stock.

Safety: the only trading URL is Alpaca's PAPER endpoint (no live-money path). Client order ids are unique per
signal, so a repeated run cannot enter twice. A position the bot did not record halts its sleeve. Switching a
sleeve off stops new entries; open trades still exit by their rules.
Research found no proven edge for this rule (PROGRESS.md): this is a forward test with paper fills.
"""
from __future__ import annotations

import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from lab.forward import TfCtx
from lab.optreal import read_env

ROOT = Path(__file__).resolve().parents[1]
NY = ZoneInfo("America/New_York")
PAPER = "https://paper-api.alpaca.markets/v2"        # PAPER only: no live-money URL exists in this file
DATA = "https://data.alpaca.markets"
SITE = "https://joyebkashyeb.com.np/_m"
SYMBOLS = ("SPY", "MU")
SLEEVES = {"stock": SYMBOLS, "mu_opt": ("MU",)}      # spy_opt removed (Joyeb, 2026-12-19)
STOCK_QTY = 1                                     # shares a trade (Joyeb, 2026-12-15; was $10,000 worth)
OPT_QTY = 1                                       # contracts a trade, at the money (Joyeb, 2026-12-15; was 2)
TAKE_PROFIT = {}                                  # $ a contract; off for now (Joyeb, 2026-12-19; was {"mu_opt": 300})
# Signal bar close, minutes after midnight New York: from .. cut; cut also closes the sleeve's trades for the day.
STOCK_FROM, STOCK_CUT = 9 * 60 + 30, 15 * 60 + 55     # 8:30-2:55 CT
OPT_FROM, OPT_CUT = 9 * 60 + 30, 15 * 60 + 20         # 8:30-2:20 CT (from 8:30: Joyeb, 2026-12-19)
LATE = pd.Timedelta(minutes=2)                    # a signal older than this is skipped (run was late)
GAMMA_IV = {"SPY": 0.15, "MU": 0.45}              # the site badge's fixed-IV formula
OCC = re.compile(r"^([A-Z]{1,6})(\d{6})([CP])(\d{8})$")
UA = "JoyebPaperBot/0.1"
CT = ZoneInfo("America/Chicago")


# ---------------------------------------------------------------- transport
def http(method, url, headers=None, params=None, body=None, timeout=20):
    if params:
        url += "?" + urllib.parse.urlencode(params)
    h = {"Accept": "application/json", "User-Agent": UA, **(headers or {})}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        h["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, method=method, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
    return json.loads(raw) if raw else {}


class Alpaca:
    """The paper account. Writes are skipped (printed) in dry-run mode."""

    def __init__(self, key, secret, dry=False):
        self.h = {"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": secret}
        self.dry = dry

    def get(self, path, **p):
        return http("GET", PAPER + path, self.h, p)

    def data(self, path, **p):
        return http("GET", DATA + path, self.h, p)

    def post(self, path, body):
        if self.dry:
            print("DRY-RUN would POST", path, json.dumps(body))
            return {"id": "dry"}
        return http("POST", PAPER + path, self.h, body=body)

    def delete(self, path):
        if self.dry:
            print("DRY-RUN would DELETE", path)
            return {}
        return http("DELETE", PAPER + path, self.h)


class Site:
    """The website: the owner's on/off switches, the public GEX rows, and where the report goes."""

    def __init__(self, token=None, dry=False):
        self.token, self.dry = token, dry

    def control(self):
        return http("GET", SITE + "/bot/control")["control"]

    def gex(self, sym):
        return http("GET", SITE + "/gex", params={"symbol": sym, "exp": "day"}).get("rows") or []

    def publish(self, report):
        if self.dry or not self.token:
            return
        http("POST", SITE + "/bot/report", {"Authorization": "Bearer " + self.token}, body=report)


def err_text(e):
    if isinstance(e, urllib.error.HTTPError):
        try:
            body = e.read().decode("utf-8", "replace")[:200]
        except Exception:
            body = ""
        return f"HTTP {e.code} {body}".strip()
    return f"{type(e).__name__}: {e}"[:200]


# ---------------------------------------------------------------- market data and the rule
def fetch_bars(api, now):
    """1-min IEX bars of the last 10 days per symbol, New York clock (naive index)."""
    rows, tok = {s: [] for s in SYMBOLS}, None
    start = (now - timedelta(days=10)).strftime("%Y-%m-%dT%H:%M:%SZ")
    while True:
        p = dict(symbols=",".join(SYMBOLS), timeframe="1Min", start=start, feed="iex", limit=10000,
                 adjustment="raw")
        if tok:
            p["page_token"] = tok
        r = api.data("/v2/stocks/bars", **p)
        for s, bs in (r.get("bars") or {}).items():
            rows.setdefault(s, []).extend(bs)
        tok = r.get("next_page_token")
        if not tok:
            break
    out = {}
    for s, bs in rows.items():
        df = pd.DataFrame(bs)
        if df.empty:
            out[s] = pd.DataFrame(columns=["open", "high", "low", "close", "volume"])
            continue
        idx = pd.DatetimeIndex(pd.to_datetime(df["t"], utc=True).dt.tz_convert(NY).dt.tz_localize(None))
        out[s] = pd.DataFrame({"open": df["o"].to_numpy(float), "high": df["h"].to_numpy(float),
                               "low": df["l"].to_numpy(float), "close": df["c"].to_numpy(float),
                               "volume": df["v"].to_numpy(float)}, index=idx).sort_index()
    return out


def last_signal(sym, d1, now_ny):
    """(side, atr, bar_end) if the last COMPLETED 5m candle is a two-colour triangle, else None (atr: that candle's)."""
    cut = now_ny.floor("5min")
    d = d1[d1.index < cut]
    if len(d) < 1000:                                        # SATS needs a few sessions of history
        return None
    c5 = TfCtx(d, 5)
    j = len(c5.b) - 1
    if j < 0 or c5.b.index[j] != cut - pd.Timedelta(minutes=5):
        return None
    for f, s in c5.twin_signals():                           # the whole session; the sleeves apply their hours
        if f == j and c5.A3[j] > 0:
            return s, float(c5.A3[j]), cut
    return None


def bars5(sym, d1, now_ny):
    """Completed 5m candles by start, with the SATS trend: +1 up / -1 down (the chart line's green / red)."""
    c5 = TfCtx(d1[d1.index < now_ny.floor("5min")], 5)
    return c5.b.assign(trend=c5.raw_trend)


def net_gamma(rows, S, mins, iv):
    """Net dealer gamma in $ (same formula as the site badge, src/components/Terminal/gamma.mjs)."""
    v = iv * math.sqrt(mins / (390 * 252))
    g = 0.0
    for r in rows:
        d1 = (math.log(S / r["k"]) + 0.5 * v * v) / v
        g += (r["coi"] - r["poi"]) * math.exp(-0.5 * d1 * d1) / math.sqrt(2 * math.pi) / (S * v) * 100 * S * S * 0.01
    return g


def gamma_musd(site, sym, spot, now_ny):
    """Today's-expiry net gamma in $M at entry, or None (no same-day expiry, or the site did not answer)."""
    try:
        rows = site.gex(sym)
    except Exception:
        return None
    day = now_ny.strftime("%Y-%m-%d")
    today = [r for r in rows if datetime.fromtimestamp(r["e"] / 1000, NY).strftime("%Y-%m-%d") == day]
    if sum((r["coi"] > 0) + (r["poi"] > 0) for r in today) < 10:
        return None
    mins = max(960 - (now_ny.hour * 60 + now_ny.minute), 5)
    return round(net_gamma(today, spot, mins, GAMMA_IV[sym]) / 1e6, 2)


def pick_contract(api, sym, call, spot, day):
    """Nearest expiry from today (SPY: today only), strike nearest the price."""
    lte = day if sym == "SPY" else day + timedelta(days=10)
    r = api.get("/options/contracts", underlying_symbols=sym, type="call" if call else "put", status="active",
                expiration_date_gte=day.isoformat(), expiration_date_lte=lte.isoformat(),
                strike_price_gte=f"{spot * 0.95:.2f}", strike_price_lte=f"{spot * 1.05:.2f}", limit=1000)
    cs = r.get("option_contracts") or []
    if not cs:
        return None
    exp = min(c["expiration_date"] for c in cs)
    cs = [c for c in cs if c["expiration_date"] == exp]
    return min(cs, key=lambda c: (abs(float(c["strike_price"]) - spot), float(c["strike_price"])))["symbol"]


def ct(ts_ny):
    """New York clock time (naive) as Central Time text, for messages Joyeb reads."""
    return pd.Timestamp(ts_ny).tz_localize(NY).tz_convert(CT).strftime("%H:%M CT")


# ---------------------------------------------------------------- ledger
def sleeve_of(asset):
    m = OCC.match(asset)
    if not m:
        return "stock"
    return {"SPY": "spy_opt", "MU": "mu_opt"}.get(m.group(1), "other")


def round_trips(fills):
    """Closed trades from fills, average cost, $ P&L (options x100). A trade = from flat to flat."""
    open_, done = {}, []
    for f in sorted(fills, key=lambda f: (f["transaction_time"], f["id"])):
        sym, px = f["symbol"], float(f["price"])
        q = float(f["qty"]) * (1 if f["side"] == "buy" else -1)
        m = 100 if OCC.match(sym) else 1
        while abs(q) > 1e-9:
            t = open_.get(sym)
            if t is None:
                open_[sym] = {"side": 1 if q > 0 else -1, "qty": abs(q), "avg": px, "open": f["transaction_time"],
                              "pnl": 0.0, "out_q": 0.0, "out_usd": 0.0}
                q = 0.0
            elif (q > 0) == (t["side"] > 0):
                t["avg"] = (t["avg"] * t["qty"] + px * abs(q)) / (t["qty"] + abs(q))
                t["qty"] += abs(q)
                q = 0.0
            else:
                c = min(abs(q), t["qty"])
                t["pnl"] += t["side"] * (px - t["avg"]) * c * m
                t["qty"] -= c
                t["out_q"] += c
                t["out_usd"] += c * px
                q += c if q < 0 else -c
                if t["qty"] <= 1e-9:
                    done.append({"asset": sym, "sleeve": sleeve_of(sym), "side": t["side"], "qty": t["out_q"],
                                 "entry": round(t["avg"], 4), "exit": round(t["out_usd"] / t["out_q"], 4),
                                 "open": t["open"], "close": f["transaction_time"], "pnl": round(t["pnl"], 2)})
                    del open_[sym]
    return done


def sleeve_stats(done, today):
    st = {k: {"n": 0, "wins": 0, "total": 0.0, "today": 0.0} for k in SLEEVES}
    for t in done:
        s = st.get(t["sleeve"])
        if s is None:
            continue
        s["n"] += 1
        s["wins"] += t["pnl"] > 0
        s["total"] = round(s["total"] + t["pnl"], 2)
        if pd.Timestamp(t["close"]).tz_convert(NY).strftime("%Y-%m-%d") == today:
            s["today"] = round(s["today"] + t["pnl"], 2)
    return st


# ---------------------------------------------------------------- one cycle
def cycle(api, site, state, now, bars=None):
    """Read everything, exit what is due, enter on a fresh signal, publish the report. Mutates state."""
    events = state.setdefault("events", [])
    trades = state.setdefault("trades", {})
    fills = state.setdefault("fills", [])
    seen = state.setdefault("signals", {})
    now_ny = pd.Timestamp(now).tz_convert(NY).tz_localize(None)
    today = now_ny.strftime("%Y-%m-%d")

    def log(msg):
        events.append({"t": now.isoformat(timespec="seconds"), "m": msg})
        print(ct(now_ny), msg, flush=True)

    try:
        control = {k: bool(v) for k, v in site.control().items() if k in SLEEVES}
        if not state.get("control_ok", True):
            log("website switches readable again")
        state["control_ok"] = True
    except Exception as e:
        control = {}                                           # unreadable switches = no new entries
        if state.get("control_ok", True):
            log(f"cannot read the website switches ({err_text(e)}): no new entries until they answer")
        state["control_ok"] = False

    clock = api.get("/clock")
    account = api.get("/account")
    state.setdefault("start_equity", float(account["equity"]))
    positions = {p["symbol"]: p for p in api.get("/positions")}
    open_orders = api.get("/orders", status="open", limit=500)

    if clock.get("is_open"):
        close = pd.Timestamp(clock["next_close"]).tz_convert(NY)     # today's close while the market is open
        early = 16 * 60 - (close.hour * 60 + close.minute)            # half day: minutes before the usual close
        bars = bars if bars is not None else fetch_bars(api, now)
        signals = {}
        for sym in SYMBOLS:
            d1 = bars.get(sym)
            sig = last_signal(sym, d1, now_ny) if d1 is not None and len(d1) else None
            if sig:
                signals[sym] = sig
                side, a, end = sig
                end_iso = end.tz_localize(NY).isoformat()
                if seen.get(sym, {}).get("t") != end_iso:
                    seen[sym] = {"t": end_iso, "side": side, "atr": round(a, 4)}
                    log(f"{sym} chart signal {'LONG' if side > 0 else 'SHORT'} (5m two-colour bar ending {ct(end)}, ATR {a:.2f})")

        # --- positions the bot did not record halt their sleeve
        mine = {t["asset"] for t in trades.values()}
        halted = {sleeve_of(a) for a in positions if a not in mine}
        for s in sorted(halted):
            if state.get("halt_logged", {}).get(s) != today:
                state.setdefault("halt_logged", {})[s] = today
                log(f"{s}: a position the bot did not open is in the account; no new {s} trades until it is closed")

        # --- exits
        b5 = {}
        for key, t in list(trades.items()):
            sleeve, sym = key.split(":")
            asset = t["asset"]
            if asset not in positions:
                waiting = any(o["symbol"] == asset for o in open_orders if o.get("client_order_id") == t["cid"])
                if not waiting and now - datetime.fromisoformat(t["entry_time"]) > timedelta(seconds=90):
                    log(f"{key}: position gone (never filled, or closed outside the bot)")
                    del trades[key]
                continue
            reason = None
            tp = TAKE_PROFIT.get(sleeve, 0) * t["qty"]
            # shortcut: Alpaca's position P/L, checked once a minute; the market sell can fill below it
            if tp and float(positions[asset].get("unrealized_pl") or 0) >= tp:
                reason = f"take profit (up ${tp:,.0f})"
            elif pd.Timestamp(now) >= pd.Timestamp(t["due"]):
                reason = "day cutoff"
            else:                                              # 5m candles closed after the signal candle
                b = b5[sym] = b5[sym] if sym in b5 else bars5(sym, bars[sym], now_ny)
                since = b[b.index >= pd.Timestamp(t["signal_end"]).tz_convert(NY).tz_localize(None)]
                if ((since["close"] - t["stop"]) * t["side"] <= 0).any():
                    reason = "stop (5m candle closed past 1 ATR)"
                elif (since["trend"] != t["side"]).any():
                    reason = "SATS flipped against it (grey FLAT / opposite triangle)"
            if reason:
                try:
                    for o in [o for o in open_orders if o["symbol"] == asset]:
                        api.delete(f"/orders/{o['id']}")               # an order still open would hold the shares
                    for _ in range(10):
                        if api.dry or not api.get("/orders", status="open", symbols=asset):
                            break
                        time.sleep(1)
                    api.delete(f"/positions/{asset}")
                    log(f"{key}: exit {asset} ({reason})")
                    del trades[key]
                except urllib.error.HTTPError as e:
                    if e.code == 404:                                # already flat: the stop filled first
                        log(f"{key}: already flat at exit time")
                        del trades[key]
                    else:
                        log(f"{key}: exit failed, retry next minute ({err_text(e)})")
                except Exception as e:
                    log(f"{key}: exit failed, retry next minute ({err_text(e)})")

        # --- entries
        for sleeve, syms in SLEEVES.items():
            if not control.get(sleeve) or sleeve in halted:
                continue
            for sym in syms:
                key, sig = f"{sleeve}:{sym}", signals.get(sym)
                if not sig or key in trades or now_ny - sig[2] > LATE or (sleeve == "stock" and sym in positions):
                    continue
                side, a, end = sig
                d1 = bars[sym]
                px = float(d1["close"].iloc[-1])
                cid = f"pb-{sleeve}-{sym}-{int(end.tz_localize(NY).timestamp())}"
                end_min = end.hour * 60 + end.minute
                start, cut = (STOCK_FROM, STOCK_CUT) if sleeve == "stock" else (OPT_FROM, OPT_CUT)
                cut -= early
                if not start <= end_min < cut:
                    continue
                due = now_ny.normalize() + pd.Timedelta(minutes=cut)
                try:
                    if sleeve == "stock":
                        qty = STOCK_QTY
                        stop = round(px - side * a, 2)
                        body = {"symbol": sym, "qty": str(qty), "side": "buy" if side > 0 else "sell", "type": "market",
                                "time_in_force": "day", "client_order_id": cid}
                        asset = sym
                    else:
                        asset = pick_contract(api, sym, side > 0, px, now_ny.date())
                        if not asset:
                            log(f"{key}: no option contract found")
                            continue
                        qty, stop = OPT_QTY, round(px - side * a, 4)
                        body = {"symbol": asset, "qty": str(qty), "side": "buy", "type": "market",
                                "time_in_force": "day", "client_order_id": cid}
                    g = gamma_musd(site, sym, px, now_ny)
                    order = api.post("/orders", body)
                    trades[key] = {"asset": asset, "side": side, "qty": qty, "stop": stop, "atr": round(a, 4),
                                   "entry_time": now.isoformat(timespec="seconds"), "due": due.tz_localize(NY).isoformat(),
                                   "cid": cid, "order_id": order.get("id"), "gamma_musd": g, "price": px,
                                   "signal_end": end.tz_localize(NY).isoformat()}
                    log(f"{key}: ENTER {'buy' if body['side'] == 'buy' else 'sell short'} {qty} {asset} near {px:.2f}, "
                        f"stop {stop:.2f} on {sym}, exit by {ct(due)}")
                except urllib.error.HTTPError as e:
                    log(f"{key}: order rejected ({err_text(e)})")
                except Exception as e:
                    log(f"{key}: entry failed ({err_text(e)})")

    # --- ledger and report (also when the market is closed: the site shows the bot is alive)
    try:
        acts = api.get("/account/activities/FILL", direction="desc", page_size=100)
        known = {f["id"] for f in fills}
        fills += [{k: a.get(k) for k in ("id", "transaction_time", "symbol", "side", "qty", "price")}
                  for a in acts if a.get("id") not in known]
    except Exception as e:
        log(f"could not read fills ({err_text(e)})")
    done = round_trips(fills)
    del events[:-200]
    report = {
        "v": 1, "at": now.isoformat(timespec="seconds"), "market_open": bool(clock.get("is_open")),
        "control": control, "start_equity": state["start_equity"],
        "account": {k: float(account.get(k) or 0) for k in ("equity", "last_equity", "cash", "options_buying_power")},
        "positions": [{"asset": a, "sleeve": sleeve_of(a), "qty": float(p["qty"]), "avg": float(p["avg_entry_price"]),
                       "price": float(p.get("current_price") or 0), "upl": float(p.get("unrealized_pl") or 0)}
                      for a, p in positions.items()],
        "open": [{"key": k, **{f: t.get(f) for f in ("asset", "side", "qty", "stop", "due", "entry_time", "gamma_musd")}}
                 for k, t in trades.items()],
        "sleeves": sleeve_stats(done, today), "trades": done[-60:][::-1], "signals": seen,
        "events": events[-40:][::-1],
        "limits": {"stock_qty": STOCK_QTY, "opt_qty": OPT_QTY},
    }
    try:
        site.publish(report)
    except Exception as e:
        print("publish failed:", err_text(e), flush=True)
    return report


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    dry = "--dry-run" in argv
    env = read_env(Path(os.environ.get("PAPERBOT_ENV", ROOT / ".env")))
    if not env.get("ALPACA_API_KEY") or not env.get("ALPACA_SECRET_KEY"):
        raise SystemExit("Missing ALPACA_API_KEY / ALPACA_SECRET_KEY")
    sdir = Path(os.environ.get("PAPERBOT_DIR", ROOT / "paperbot_state"))
    sdir.mkdir(parents=True, exist_ok=True)
    if os.name == "posix":                                     # one cycle at a time (cron can overlap)
        import fcntl
        lock = open(sdir / "lock", "w")
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("previous cycle still running; skipped")
            return
    path = sdir / "state.json"
    state = json.loads(path.read_text()) if path.exists() else {}
    api = Alpaca(env["ALPACA_API_KEY"], env["ALPACA_SECRET_KEY"], dry=dry)
    site = Site(env.get("BOT_REPORT_TOKEN"), dry=dry)
    report = cycle(api, site, state, datetime.now(timezone.utc))
    if dry:
        print(json.dumps({k: report[k] for k in ("market_open", "control", "account", "positions", "open", "signals")},
                         indent=1))
        return
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state))
    os.replace(tmp, path)
