import numpy as np
import pandas as pd

from lab.indicators import noise_area as NA


def test_noise_area_no_lookahead_intraday():
    rng = np.random.default_rng(5)
    days = pd.bdate_range("2026-01-05", periods=25)
    idx = pd.DatetimeIndex([d + pd.Timedelta(hours=9, minutes=30) + pd.Timedelta(minutes=5 * k) for d in days for k in range(78)])
    p = 400 * np.exp(np.cumsum(rng.normal(0, 0.0015, len(idx))))
    o = np.r_[p[0], p[:-1]]
    df = pd.DataFrame({"open": o, "high": np.maximum(o, p) * 1.001, "low": np.minimum(o, p) * 0.999, "close": p,
                       "volume": rng.integers(1000, 5000, len(idx)).astype(float)}, index=idx)
    cut = idx[78 * 20 + 30]
    a = NA.compute_all(df)
    df2 = df.copy(); df2.loc[df2.index >= cut] *= 1.03
    b = NA.compute_all(df2)
    pd.testing.assert_frame_equal(a[a.index < cut], b[b.index < cut])
    assert (a["signal"] != 0).any()                       # it does trade
    assert (a.groupby(a.index.normalize())["signal"].last() == 0).all()   # flat at every close
