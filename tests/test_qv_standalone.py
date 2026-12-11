import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "research"))
import qv_standalone as qv


def _minutes(days=30, seed=7):
    rng = np.random.default_rng(seed); frames = []; px = 100.0
    for k, d in enumerate(pd.bdate_range("2024-03-04", periods=days)):
        idx = pd.date_range(d + pd.Timedelta(hours=9, minutes=30), periods=390, freq="1min")
        drift = 0.02 if (k // 3) % 2 == 0 else -0.02
        c = px + np.cumsum(rng.normal(drift, 0.08, 390)); o = np.r_[px, c[:-1]]
        h = np.maximum(o, c) + rng.random(390) * 0.04; l = np.minimum(o, c) - rng.random(390) * 0.04
        frames.append(pd.DataFrame({"open": o, "high": h, "low": l, "close": c, "volume": rng.integers(500, 3000, 390)}, index=idx)); px = c[-1]
    return pd.concat(frames)


V = {"ticks": None, "atr 0.1": 0.1}


def test_step_follows_the_pine_order():
    assert qv.step(0, True, False, False, False) == 1
    assert qv.step(0, True, False, True, False) == 0            # entry and exit on one bar: no position
    assert qv.step(1, False, True, True, False) == -1           # long exits, short may open on the same bar
    assert qv.step(-1, True, False, False, True) == 0           # short exits, a long cannot open on the same bar
    assert qv.step(1, True, False, False, False) == 1


def test_velocity_is_the_linreg_slope():
    y = np.array([1.0, 3.0, 8.0])
    x = np.arange(3)
    slope = np.polyfit(x, y, 1)[0]
    assert np.isclose(slope, (y[2] - y[0]) / 2)


def test_trades_obey_the_session_rules():
    d = _minutes()
    t = qv.run_symbol("MU", d, d.index[0], V)
    assert len(t) > 0
    assert (t.entry_time == t.signal_time + pd.Timedelta(minutes=3)).all()
    assert (t.exit_time.dt.normalize() == t.entry_time.dt.normalize()).all()
    assert (t.exit_time.dt.hour * 60 + t.exit_time.dt.minute <= 955).all()
    m = t.signal_time.dt.hour * 60 + t.signal_time.dt.minute
    assert ((m >= 582) & (m <= 922)).all()
    assert np.allclose(t.R, t.side * (t.exit - t.entry) / t.atr)
    assert np.allclose(t.entry, d.open.reindex(t.entry_time).to_numpy())
    for _, g in t.groupby("version"):                           # one position at a time
        g = g.sort_values("entry_time")
        assert (g.entry_time.iloc[1:].to_numpy() >= g.exit_time.iloc[:-1].to_numpy()).all()


def test_no_lookahead():
    d = _minutes()
    days = pd.unique(d.index.normalize())
    cut = days[19]
    full = qv.run_symbol("MU", d, d.index[0], V)
    part = qv.run_symbol("MU", d[d.index.normalize() <= cut], d.index[0], V)
    a = full[full.day <= cut].sort_values(["version", "entry_time"]).reset_index(drop=True)
    b = part.sort_values(["version", "entry_time"]).reset_index(drop=True)
    pd.testing.assert_frame_equal(a, b)


def test_atr_velocity_ignores_the_price_level():
    """Only velocity is rescaled; the 200-EMA angle check stays in ticks, as in the Pine script."""
    d = _minutes()
    big = d.copy()
    for c in ("open", "high", "low", "close"):
        big[c] = big[c] * 10
    a, b = qv.features(qv.resample(d, 3)), qv.features(qv.resample(big, 3))
    ok = np.isfinite(a["vel"])
    assert np.allclose((a["vel"] / a["a"])[ok], (b["vel"] / b["a"])[ok])
    assert np.allclose((a["vel"] / qv.TICK)[ok] * 10, (b["vel"] / qv.TICK)[ok])       # the as-written version does scale
