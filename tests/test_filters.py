import numpy as np
import pandas as pd

from lab import filters as F


def test_filters_are_causal():
    """Adding future bars must not change any past value (no look-ahead / repainting)."""
    x = pd.Series(100 + np.cumsum(np.random.default_rng(0).normal(size=600)))
    for fn in (lambda s: F.super_smoother(s, 10), lambda s: F.butter2(s, 10), lambda s: F.butter3(s, 10),
               lambda s: F.bandpass(s, 20, 0.3), lambda s: F.osc(s, "ss", 12, 26), lambda s: F.ema(s, 9)):
        full = np.asarray(fn(x)); part = np.asarray(fn(x.iloc[:400]))
        assert np.allclose(full[:400], part)


def test_lowpass_tracks_constant():
    x = pd.Series(np.full(300, 50.0))
    for k in ("ema", "ss", "bw2", "bw3"):
        assert abs(F.LOWPASS[k](x, 10).iloc[-1] - 50.0) < 1e-6
