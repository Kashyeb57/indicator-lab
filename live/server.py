"""Live chart server.

Start:  .venv\\Scripts\\python -m uvicorn live.server:app --port 8600
Then open http://localhost:8600
"""
from __future__ import annotations

import math
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from lab.indicators import REGISTRY
from . import feed

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Indicator Lab Live")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


def _t(ts: pd.Timestamp) -> int:
    # Exchange-local clock time encoded as UTC seconds, so the chart shows market time.
    return int((ts - pd.Timestamp("1970-01-01")) // pd.Timedelta(seconds=1))


def _num(x):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else round(float(x), 6)


@app.get("/")
def index():
    # no-cache so a browser always picks up a new version of the page
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache, no-store, must-revalidate"})


@app.get("/api/indicators")
def indicators():
    return [{"name": k, "defaults": v.DEFAULTS, "pane": getattr(v, "PANE", "price")}
            for k, v in REGISTRY.items()]


@app.get("/api/bars")
def get_bars(symbol: str, tf: str = "3m", indicator: str = "", limit: int = Query(1500, le=5000)):
    try:
        df = feed.bars(symbol.upper(), tf)
    except Exception as e:
        raise HTTPException(404, str(e))

    out = {"symbol": symbol.upper(), "tf": tf, "lines": {}, "markers": [], "position": 0}
    if indicator:
        ind = REGISTRY.get(indicator)
        if ind is None:
            raise HTTPException(404, f"unknown indicator {indicator}")
        params = dict(ind.DEFAULTS)
        lines = ind.compute(df, **params)
        sig = ind.signal(df, **params).fillna(0)

        # Markers: where the signal changes. An indicator may define markers(df, **p)
        # returning rows (time, side, text) to show its own labels (e.g. a score).
        if hasattr(ind, "markers"):
            mk = ind.markers(df, **params)
            marks = [{"time": _t(r.time), "side": r.side, "text": str(r.text)} for r in mk.itertuples()]
        else:
            chg = sig.diff().fillna(sig)
            marks = []
            for ts, d in chg[chg != 0].items():
                new = sig.loc[ts]
                side = "buy" if d > 0 else "sell"
                text = "BUY" if new > 0 else ("SELL" if new < 0 else ("EXIT" if d < 0 else "COVER"))
                marks.append({"time": _t(ts), "side": side, "text": text})
        out["markers"] = [m for m in marks if m["time"] >= _t(df.index[-limit:][0])]
        out["position"] = float(sig.iloc[-1])
        df_tail = df.iloc[-limit:]
        # NaN -> whitespace point (time only) so the chart shows a gap instead of joining segments
        lt = lines.loc[df_tail.index]
        out["lines"] = {}
        for c in [c for c in lt.columns if not c.endswith("_color")]:
            cols = lt[c + "_color"] if c + "_color" in lt.columns else None
            pts = []
            for k, (ts, v) in enumerate(lt[c].items()):
                if _num(v) is None:
                    pts.append({"time": _t(ts)})          # whitespace point
                    continue
                pt = {"time": _t(ts), "value": _num(v)}
                if cols is not None:
                    pt["color"] = cols.iloc[k]
                pts.append(pt)
            out["lines"][c] = pts
        out["pane"] = getattr(ind, "PANE", "price")
        out["colors"] = getattr(ind, "COLORS", {})

    df = df.iloc[-limit:]
    out["bars"] = [{"time": _t(ts), "open": _num(r.open), "high": _num(r.high), "low": _num(r.low),
                    "close": _num(r.close), "volume": _num(r.volume)} for ts, r in zip(df.index, df.itertuples())]
    last, prev_close = df["close"].iloc[-1], None
    try:
        daily = feed.bars(symbol.upper(), "1d")
        # previous close = last daily close strictly BEFORE the day of the latest bar
        # (Yahoo's daily series sometimes doesn't include today's row yet)
        before = daily[daily.index.normalize() < df.index[-1].normalize()]
        prev_close = float(before["close"].iloc[-1])
    except Exception:
        pass
    out["last"] = _num(last)
    out["change_pct"] = _num(100 * (last / prev_close - 1)) if prev_close else None
    out["updated"] = pd.Timestamp.now().strftime("%H:%M:%S")
    try:
        out.update({k: _num(v) if k != "asof" else v for k, v in feed.rvol(symbol.upper()).items()})
    except Exception:
        out["rvol"] = out["rvol_open"] = None
    return out


@app.get("/api/quotes")
def get_quotes(symbols: str):
    syms = [s.strip().upper() for s in symbols.split(",") if s.strip()][:40]
    q = feed.quotes(syms)
    try:
        rv = feed.rvol_many(syms)
        for row in q:
            row.update(rv.get(row["symbol"], {}))
    except Exception:
        pass
    return q
