"""Causal DSP filters for price series (John Ehlers' audio-style filters). No look-ahead: each output
uses only the current and past bars, so they are safe for backtests and live charts.

  super_smoother(x, P)   2-pole SuperSmoother (Ehlers): low-pass, less lag than an EMA of similar smoothness
  butter2(x, P)          2-pole Butterworth low-pass
  butter3(x, P)          3-pole Butterworth low-pass (steeper cut, a bit more lag)
  bandpass(x, P, delta)  Ehlers bandpass: keeps cycles near period P bars (delta = relative bandwidth)
  ema(x, P)              plain EMA, for comparison
  osc(x, kind, fast, slow)  MACD-style oscillator: filter(fast) - filter(slow)
"""
import math

import numpy as np
import pandas as pd


def _arr(x):
    return np.asarray(x, dtype=float)


def _wrap(x, y):
    return pd.Series(y, index=x.index) if isinstance(x, pd.Series) else y


def ema(x, P):
    v = _arr(x); y = np.empty_like(v); a = 2 / (P + 1)
    y[0] = v[0]
    for i in range(1, len(v)):
        y[i] = a * v[i] + (1 - a) * y[i - 1]
    return _wrap(x, y)


def super_smoother(x, P):
    v = _arr(x); y = v.copy()
    a1 = math.exp(-1.414 * math.pi / P); b1 = 2 * a1 * math.cos(1.414 * math.pi / P)
    c2, c3 = b1, -a1 * a1; c1 = 1 - c2 - c3
    for i in range(2, len(v)):
        y[i] = c1 * (v[i] + v[i - 1]) / 2 + c2 * y[i - 1] + c3 * y[i - 2]
    return _wrap(x, y)


def butter2(x, P):
    v = _arr(x); y = v.copy()
    a1 = math.exp(-1.414 * math.pi / P); b1 = 2 * a1 * math.cos(1.414 * math.pi / P)
    c2, c3 = b1, -a1 * a1; c1 = (1 - b1 + a1 * a1) / 4
    for i in range(2, len(v)):
        y[i] = c1 * (v[i] + 2 * v[i - 1] + v[i - 2]) + c2 * y[i - 1] + c3 * y[i - 2]
    return _wrap(x, y)


def butter3(x, P):
    v = _arr(x); y = v.copy()
    a1 = math.exp(-math.pi / P); b1 = 2 * a1 * math.cos(1.738 * math.pi / P); c1 = a1 * a1
    k2, k3, k4 = b1 + c1, -(c1 + b1 * c1), c1 * c1; k1 = (1 - b1 + c1) * (1 - c1) / 8
    for i in range(3, len(v)):
        y[i] = k1 * (v[i] + 3 * v[i - 1] + 3 * v[i - 2] + v[i - 3]) + k2 * y[i - 1] + k3 * y[i - 2] + k4 * y[i - 3]
    return _wrap(x, y)


def bandpass(x, P, delta=0.3):
    v = _arr(x); y = np.zeros_like(v)
    beta = math.cos(2 * math.pi / P); gamma = 1 / math.cos(4 * math.pi * delta / P)
    alpha = gamma - math.sqrt(gamma * gamma - 1)
    for i in range(2, len(v)):
        y[i] = 0.5 * (1 - alpha) * (v[i] - v[i - 2]) + beta * (1 + alpha) * y[i - 1] - alpha * y[i - 2]
    return _wrap(x, y)


LOWPASS = {"ema": ema, "ss": super_smoother, "bw2": butter2, "bw3": butter3}


def osc(x, kind="ss", fast=12, slow=26):
    f = LOWPASS[kind]
    return f(x, fast) - f(x, slow)


# ---- slope / pole based designs (audio "dB per octave": 1 pole = 6 dB/oct, 2 = 12, 3 = 18, 4 = 24) ----
def lowpass(x, P, poles=2):
    """Low-pass with a chosen slope: 1 pole = EMA (6 dB/oct), 2 = Butterworth-2 (12), 3 = Butterworth-3 (18),
    4 = two Butterworth-2 stacked (24 dB/oct, Linkwitz-Riley style)."""
    if poles == 1:
        return ema(x, P)
    if poles == 2:
        return butter2(x, P)
    if poles == 3:
        return butter3(x, P)
    if poles == 4:
        return butter2(butter2(x, P), P)
    raise ValueError("poles must be 1-4")


def highpass2(x, P):
    """Ehlers 2-pole high-pass: removes cycles longer than P bars (the slow trend)."""
    v = _arr(x); y = np.zeros_like(v)
    w = 0.707 * 2 * math.pi / P
    a1 = (math.cos(w) + math.sin(w) - 1) / math.cos(w)
    k0, k1, k2 = (1 - a1 / 2) ** 2, 2 * (1 - a1), (1 - a1) ** 2
    for i in range(2, len(v)):
        y[i] = k0 * (v[i] - 2 * v[i - 1] + v[i - 2]) + k1 * y[i - 1] - k2 * y[i - 2]
    return _wrap(x, y)


def roofing(x, hp=48, lp=10):
    """Ehlers roofing filter: high-pass (drop trend > hp bars) then SuperSmoother (drop noise < lp bars)."""
    return super_smoother(highpass2(x, hp), lp)


def design(x, kind, **p):
    """One entry point for the chart / research. kind:
       'lp'   low-pass of price, cutoff p['period'], slope p['poles'] (1-4)
       'macd' lowpass(fast) - lowpass(slow) with p['poles']
       'roof' roofing filter (p['hp'], p['lp'])
       'bp'   bandpass (p['period'], p['delta'] = bandwidth; small delta = high Q / resonance)
       'ema','ss','bw2','bw3' MACD-style oscillators (fast/slow) as before"""
    if kind == "lp":
        return lowpass(x, p.get("period", 10), p.get("poles", 2))
    if kind == "macd":
        n = p.get("poles", 2)
        return lowpass(x, p.get("fast", 12), n) - lowpass(x, p.get("slow", 26), n)
    if kind == "roof":
        return roofing(x, p.get("hp", 48), p.get("lp", 10))
    if kind == "bp":
        return bandpass(x, p.get("period", 20), p.get("delta", 0.3))
    return osc(x, kind, p.get("fast", 12), p.get("slow", 26))


# ---- Ehlers lower-lag tools (added 2026-11-10) ----

def ultimate_smoother(x, P):
    """Ehlers Ultimate Smoother (TASC Apr 2024): input minus a 2-pole high-pass; ~zero lag in the passband."""
    v = _arr(x); y = v.copy()
    f = 1.414 * math.pi / P; a1 = math.exp(-f)
    c2 = 2 * a1 * math.cos(f); c3 = -a1 * a1; c1 = (1 + c2 - c3) / 4
    for i in range(3, len(v)):
        y[i] = ((1 - c1) * v[i] + (2 * c1 - c2) * v[i - 1] - (c1 + c3) * v[i - 2]
                + c2 * y[i - 1] + c3 * y[i - 2])
    return _wrap(x, y)


def voss(x, period=20, predict=3, bandwidth=0.25):
    """Ehlers Voss predictive filter (TASC Aug 2019). Returns (filt, voss); voss leads filt by ~predict bars."""
    v = _arr(x); n = len(v); order = 3 * predict
    f1 = math.cos(2 * math.pi / period); g1 = math.cos(bandwidth * 2 * math.pi / period)
    s1 = 1 / g1 - math.sqrt(1 / (g1 * g1) - 1)
    filt = np.zeros(n); vs = np.zeros(n)
    for i in range(5, n):
        filt[i] = 0.5 * (1 - s1) * (v[i] - v[i - 2]) + f1 * (1 + s1) * filt[i - 1] - s1 * filt[i - 2]
    for i in range(order + 5, n):
        sc = 0.0
        for c in range(order):
            sc += (c + 1) / order * vs[i - (order - c)]
        vs[i] = (3 + order) / 2 * filt[i] - sc
    return _wrap(x, filt), _wrap(x, vs)


def reflex(x, L=20):
    """Ehlers Reflex (TASC Feb 2020): cycle oscillator built on SuperSmoother(L/2), lower lag."""
    filt = _arr(super_smoother(x, L / 2)); n = len(filt); out = np.zeros(n); ms = 0.0
    for i in range(L, n):
        slope = (filt[i - L] - filt[i]) / L
        s = sum(filt[i] + c * slope - filt[i - c] for c in range(1, L + 1)) / L
        ms = 0.04 * s * s + 0.96 * ms
        out[i] = s / math.sqrt(ms) if ms > 0 else 0.0
    return _wrap(x, out)


LOWPASS["us"] = ultimate_smoother   # osc(x, 'us', 12, 26) = Ultimate Smoother MACD
