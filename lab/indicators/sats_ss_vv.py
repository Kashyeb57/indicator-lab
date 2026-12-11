"""SATS + SuperSmoother + volume — separate indicator (Joyeb, 2026-11-04; velocity removed at his request).

A SATS BUY/SELL is shown only when ALL of these hold on the signal bar:
  1. SuperSmoother 12/26 oscillator slope turns the same way on that same bar
  2. bar volume > its 20-bar average
Other SATS flips are shown as small grey dots so you still see them.
Lower pane: SuperSmoother oscillator + thin yellow line at each slope turn (same as sats_ehlers).
Research: research/ss_vv.py ("SS + volume" row): DEV hit 35.3%, holdout hit 35.2%, options lose. A watch tool, not a proven edge.
Change the volume window from the address bar: &p=vol_len:30
"""
import numpy as np
import pandas as pd

from . import sats, sats_ehlers

DISPLAY_NAME = "SATS + SuperSmoother + volume"
DEFAULTS = {"kind": "ss", "fast": 12, "slow": 26, "vol_len": 20}
GRID = {"vol_len": [10, 20, 30]}
PANE = sats_ehlers.PANE
PANE_SPLIT = sats_ehlers.PANE_SPLIT
LINE_PANES = sats_ehlers.LINE_PANES
LINE_TYPES = sats_ehlers.LINE_TYPES
LINE_STYLES = sats_ehlers.LINE_STYLES
LINE_WIDTHS = sats_ehlers.LINE_WIDTHS
COLORS = sats_ehlers.COLORS
SKIP_COLOR = "#5d606b"
NOTE = ("SATS BUY/SELL only when: SuperSmoother turns same way on that bar + volume > 20-bar avg. "
        "Grey dots = SATS signals that failed. Watch tool, not a proven edge.")


def _ehl(params):
    p = {**DEFAULTS, **params}
    return {"kind": p["kind"], "fast": p["fast"], "slow": p["slow"]}


def compute(df: pd.DataFrame, **params) -> pd.DataFrame:
    return sats_ehlers.compute(df, **_ehl(params))


def _events(df, **params):
    """All SATS events + a boolean 'ok' column."""
    p = {**DEFAULTS, **params}
    r, ev = sats._signals(df)
    if not len(ev):
        return ev.assign(ok=pd.Series(dtype=bool))
    _, up, dn = sats_ehlers._turns(df, **_ehl(params))
    t = ev["trend"].to_numpy()
    ok = np.where(t == 1, up.reindex(ev.index).to_numpy(), dn.reindex(ev.index).to_numpy()).astype(bool)
    v = df["volume"]
    ok &= (v > v.rolling(int(p["vol_len"])).mean()).reindex(ev.index).fillna(False).to_numpy()
    return ev.assign(ok=ok)


def signal(df: pd.DataFrame, **params) -> pd.Series:
    ev = _events(df, **params)
    ev = ev[ev["ok"]] if len(ev) else ev
    pos = pd.Series(np.nan, index=df.index)
    if len(ev):
        pos.loc[ev.index] = ev["trend"].astype(float).to_numpy()
    return pos.ffill().fillna(0.0)


def markers(df: pd.DataFrame, **params) -> pd.DataFrame:
    ev = _events(df, **params)
    if not len(ev):
        return pd.DataFrame(columns=["time", "side", "text", "color"])
    t = ev["trend"].to_numpy()
    return pd.DataFrame({
        "time": ev.index,
        "side": np.where(t == 1, "buy", "sell"),
        "text": [(("BUY " if s == 1 else "SELL ") + f"{sc:.0f} ✓") if k else ""
                 for s, sc, k in zip(t, ev["score"], ev["ok"])],
        "color": [None if k else SKIP_COLOR for k in ev["ok"]],
    })
