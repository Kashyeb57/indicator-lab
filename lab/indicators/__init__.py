"""Indicator registry.

Every indicator module exposes:
    DEFAULTS: dict                       default parameters
    GRID: dict[str, list]                parameter values to try when optimising
    compute(df, **params) -> DataFrame   the indicator lines (for plotting / Pine parity checks)
    signal(df, **params)  -> Series      target position after each bar close (1, 0, -1)

To add one: create lab/indicators/<name>.py with those four things and add it to REGISTRY.
"""
from . import adaptive_macd, noise_area, psar_ema200, sats, sats_ehlers, sats_ehlers_b1, sats_ehlers_us, sats_filtered, sats_ss_macd, sats_ss_vwmacd, sats_ss_vv, sats_macd, sats_lab, sats_pro, sma_cross

REGISTRY = {
    "noise_area": noise_area,  # Zarattini et al. noise-area momentum (QQQ passed holdout in shares)
    "sats_pro": sats_pro,     # improved SATS (long-only, wider bands, filters) â€” see PROGRESS.md
    "sats": sats,
    "sats_ehlers": sats_ehlers,  # SATS kept only on same-bar SuperSmoother/Butterworth/bandpass oscillator turns
    "sats_ehlers_b1": sats_ehlers_b1,  # SATS + SuperSmoother turn on the SATS bar or 1 bar before
    "sats_ehlers_us": sats_ehlers_us,  # same rules with the Ehlers Ultimate Smoother (2024)
    "sats_ss_vwmacd": sats_ss_vwmacd,  # SATS + SuperSmoother + volume-weighted MACD turn (same bar or 1 before)
    "sats_ss_macd": sats_ss_macd,  # SATS + SuperSmoother + Adaptive MACD, all turn on the same bar
    "sats_ss_vv": sats_ss_vv,  # SATS + SuperSmoother same bar + volume > 20-bar avg (grey = skipped)
    "sats_macd": sats_macd,  # SATS + Adaptive MACD lower pane (slope-turn dots) for Joyeb's pattern check
    "sats_filtered": sats_filtered,  # SATS confirmed by EMA-9 velocity > 0.3 ATR + volume (fewer, better; still not profitable on options)
    "sats_lab": sats_lab,
    "adaptive_macd": adaptive_macd,  # Joyeb's Adaptive MACD Final (Inflection-Filtered)
    "psar_ema200": psar_ema200,  # 200 EMA Filtered Parabolic SAR (rebuilt from description; ADX > 20)
    "sma_cross": sma_cross,   # example/template
}


def get(name: str):
    try:
        return REGISTRY[name]
    except KeyError:
        raise KeyError(f"Unknown indicator '{name}'. Available: {list(REGISTRY)}") from None

