"""Export what sats_ehlers_b1 says for a set of bars, as JSON, so the website's JavaScript port can be checked against it.
Usage: python research/export_sats_fixture.py synthetic OUT.json        seeded random bars (safe to publish)
       python research/export_sats_fixture.py MU 2026-09-01 OUT.json    real local 3m bars (private check only)
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd

from lab.indicators import sats, sats_ehlers, sats_ehlers_b1
from lab.odte import resample


def synthetic(days=12, seed=42):
    rng = np.random.default_rng(seed); frames = []; px = 150.0
    for k, d in enumerate(pd.bdate_range("2024-04-01", periods=days)):
        px *= 1 + rng.normal(0, 0.012)
        idx = pd.date_range(d + pd.Timedelta(hours=9, minutes=30), periods=130, freq="3min")
        drift = rng.normal(0, 0.03)
        c = px + np.cumsum(rng.normal(drift, 0.22, 130)); o = np.r_[px, c[:-1]]
        h = np.maximum(o, c) + rng.random(130) * 0.15; l = np.minimum(o, c) - rng.random(130) * 0.15
        v = rng.integers(200, 9000, 130) * (1 + 3 * (rng.random(130) > 0.93))
        frames.append(pd.DataFrame({"open": o, "high": h, "low": l, "close": c, "volume": v}, index=idx)); px = c[-1]
    return pd.concat(frames).round(2)


if sys.argv[1] == "synthetic":
    df, out = synthetic(), sys.argv[2]
else:
    d = pd.read_csv(ROOT / "data" / "alpaca" / f"{sys.argv[1]}_1m.csv.gz", index_col=0, parse_dates=True)
    df, out = resample(d[d.index >= sys.argv[2]], 3), sys.argv[3]

r = sats._run(df, tf_minutes=3)
osc, _, _ = sats_ehlers._turns(df)
ev = sats_ehlers._all_events(df, before=1)
day = sats_ehlers._day_start_events(df, **sats_ehlers_b1.DEFAULTS)
pos = sats_ehlers_b1.signal(df)
epoch = lambda ts: int(pd.Timestamp(ts).tz_localize("America/New_York").timestamp())
t = [epoch(x) for x in df.index]
json.dump({
    "note": "Reference output of the Python research port (sats_ehlers_b1) for these bars; see tests/sats-chart.test.mjs.",
    "tfMinutes": 3,
    "bars": [[t[i], *[float(x) for x in df.iloc[i][["open", "high", "low", "close"]]], int(df.iloc[i]["volume"])] for i in range(len(df))],
    "trend": [int(x) for x in r["trend"]],
    "line": [round(float(x), 6) for x in r["st_line"]],
    "warmup": int(np.argmax(r["warm"].to_numpy())),
    "osc": [round(float(x), 6) for x in osc],
    "flips": [[epoch(ts), int(tr), round(float(sc), 4), bool(k)] for ts, tr, sc, k in zip(ev.index, ev["trend"], ev["score"], ev["kept"])],
    "dayStart": [[epoch(ts), int(s)] for ts, s in day],
    "position": int(pos.iloc[-1]),
}, open(out, "w"), separators=(",", ":"))
print(len(df), "bars,", len(ev), "flips,", int(ev["kept"].sum()), "kept,", len(day), "day-start, position", int(pos.iloc[-1]))
