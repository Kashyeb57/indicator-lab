import numpy as np
import pandas as pd
from lab.indicators import sats, sats_lab
from research.sats_input_grid import events

def frame():
    rng = np.random.default_rng(14)
    idx = pd.date_range("2020-01-02 09:30", periods=1500, freq="3min")
    c = 100 + np.cumsum(rng.normal(0, .3, len(idx)))
    return pd.DataFrame(dict(open=c, high=c+.2, low=c-.2, close=c+.03,
                             volume=rng.integers(10, 1000, len(idx))), index=idx)

def test_lab_matches_research_configuration_and_confirmation():
    d = frame()
    p = dict(sats_lab.DEFAULTS)
    r = sats._run(d, **p)
    expected = events(d, r, 2, 0)
    actual = sats_lab.markers(d)
    assert len(actual) > 0
    assert list(actual.time + pd.Timedelta(minutes=3)) == list(expected.time)
    np.testing.assert_array_equal(np.where(actual.side.eq("buy"), 1, -1), expected.side)
    lines = sats_lab.compute(d)
    np.testing.assert_allclose(lines.tested, r.st_line.where(r.warm), equal_nan=True)
    original = sats._run(d)
    np.testing.assert_allclose(lines.original, original.st_line.where(original.warm), equal_nan=True)

def test_lab_prefix_causality_and_incomplete_bars():
    d = frame()
    long = sats_lab.markers(d)
    prefix = sats_lab.markers(d.iloc[:900])
    assert long[long.time <= d.index[899]].reset_index(drop=True).equals(prefix.reset_index(drop=True))
    future = d.copy()
    future.index = future.index + pd.DateOffset(years=30)
    assert sats_lab.markers(future).empty
    assert sats_lab.signal(future).eq(0).all()
