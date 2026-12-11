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
    return [{"name": k, "defaults": v.DEFAULTS, "pane": getattr(v, "PANE", "price"),
             "label": getattr(v, "DISPLAY_NAME", k)}
            for k, v in REGISTRY.items()]


@app.get("/api/bars")
def get_bars(symbol: str, tf: str = "3m", indicator: str = "", limit: int = Query(1500, le=5000), p: str = ""):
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
        # overrides from the URL: p=key:value,key:value (cast to the default's type)
        for kv in [x for x in p.split(",") if ":" in x]:
            k, v = (t.strip() for t in kv.split(":", 1))
            if k in params:
                d0 = params[k]
                try:
                    params[k] = type(d0)(float(v)) if isinstance(d0, (int, float)) and not isinstance(d0, bool) else v
                except ValueError:
                    pass
        out["params"] = params
        # some indicators need more history than the chart's timeframe provides (e.g. 14 sessions):
        # compute them on SOURCE_TF bars and project onto the chart's bars
        src = df
        if getattr(ind, "SOURCE_TF", None) and tf in ("1m", "3m", "5m", "15m", "30m"):
            try:
                src = feed.bars(symbol.upper(), ind.SOURCE_TF)
            except Exception:
                src = df
        lines = ind.compute(src, **params)
        sig = ind.signal(src, **params).fillna(0)
        if src is not df:
            lines = lines.reindex(lines.index.union(df.index)).ffill().reindex(df.index)

        # Markers: where the signal changes. An indicator may define markers(df, **p)
        # returning rows (time, side, text) to show its own labels (e.g. a score).
        if hasattr(ind, "markers"):
            mk = ind.markers(src, **params)
            if src is not df and len(mk):
                # snap each marker to the chart bar that contains it
                pos = df.index.searchsorted(pd.DatetimeIndex(mk["time"]), side="right") - 1
                mk = mk[pos >= 0].assign(time=df.index[pos[pos >= 0]])
            has_color = "color" in mk.columns
            marks = []
            for r in mk.itertuples():
                m = {"time": _t(r.time), "side": r.side, "text": str(r.text)}
                if has_color and isinstance(r.color, str) and r.color:
                    m["color"] = r.color          # e.g. grey "skipped" dots
                marks.append(m)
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
        out["indicator_note"] = getattr(ind, "NOTE", "")
        out["line_panes"] = getattr(ind, "LINE_PANES", {})   # per-line pane override ("lower")
        out["line_types"] = getattr(ind, "LINE_TYPES", {})   # per-line type ("histogram")
        out["line_scales"] = getattr(ind, "LINE_SCALES", {})  # per-line price scale id
        out["line_styles"] = getattr(ind, "LINE_STYLES", {})  # 0 solid, 1 dotted, 2 dashed
        out["line_widths"] = getattr(ind, "LINE_WIDTHS", {})
        out["pane_split"] = getattr(ind, "PANE_SPLIT", None)
        # markers drawn on a lower-pane line (e.g. MACD slope zero crosses): rows (time, series, color, text)
        out["osc_markers"] = []
        if hasattr(ind, "osc_markers"):
            om = ind.osc_markers(src, **params)
            if src is not df and len(om):
                pos = df.index.searchsorted(pd.DatetimeIndex(om["time"]), side="right") - 1
                om = om[pos >= 0].assign(time=df.index[pos[pos >= 0]])
            t0 = _t(df.index[-limit:][0])
            out["osc_markers"] = [{**{k: (_num(v) if k == "size" else v) for k, v in r.items() if k != "time"},
                                   "time": _t(r["time"]), "text": str(r.get("text", ""))}
                                  for r in om.to_dict("records") if _t(r["time"]) >= t0]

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
