# PRE-REGISTRATION — noise-area holdout test (written 2026-11-03 BEFORE running it)

Strategy: "Beat the Market" noise-area intraday momentum, exact rules as in research/noise_area.py
(authors' published code: 14-session sigma, gap-adjusted bands, VWAP condition, 30-minute checkpoints,
flat at close, 1x size, costs $0.0035 + $0.001 per share). NO parameter changes.

Why these symbols: positive in 5/5 DEV years (2019-2023) on SPY, QQQ, AMD; IWM, MU, META excluded
because they failed in DEV.

Holdout period: 2024-05-01 -> 2026-10-31 (starts AFTER the paper's sample, which ended April 2024).
Data exposure: this strategy has never been run on any 2024+ data. (2024+ SPY/QQQ/AMD bars were only
used for the Quant Velocity evaluation, a different strategy.)

PASS rule (each symbol judged separately, shares, after costs):
  1. Holdout Sharpe >= 0.5, AND
  2. positive return in at least 2 of the 3 calendar-year pieces (2024 May-Dec, 2025, 2026 Jan-Oct).
Also reported (not part of the pass rule): the option version (expected to fail on costs/theta).
The result will be reported as-is; no reruns with changed settings.
