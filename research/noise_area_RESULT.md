# RESULT — noise-area holdout (pre-registered in noise_area_PREREG.md, commit bc0a0d8), run once 2026-11-03

Holdout 2024-05-01 -> 2026-10-31, shares, 1x, after $0.0045/share costs:
| Symbol | Sharpe | Ann. return | Max DD | 2024 May-Dec | 2025 | 2026 Jan-Oct | B&H Sharpe | PASS |
|---|---|---|---|---|---|---|---|---|
| QQQ | 1.26 | 11.0% | -7.1% | +9.1% | +9.1% | +9.1% | 1.04 | YES |
| SPY | 0.01 | 0.1% | -10.0% | +2.1% | +1.3% | -3.2% | 1.15 | no |
| AMD | 0.22 | 4.5% | -29.9% | +5.1% | -4.1% | +10.2% | 1.13 | no |
Option version (buy ATM 0DTE/weekly for each trade): loses on all three (PF 0.62-0.94).

DEV 2019-2023 (same rules): QQQ Sharpe 1.34 (5/5 yrs), SPY 1.05 (5/5), AMD 1.03 (5/5), META 0.46,
IWM -0.85, MU -1.17. Noise area as a SATS 3m filter: no improvement (33.8% vs 34.1% win).

Reading: 1 of 3 pre-registered symbols passed. QQQ is positive in 5/5 dev years and all 3 holdout
pieces; SPY decayed to ~0 after the paper's sample (possible post-publication decay); AMD unstable.
With 3 tries one pass can happen by luck, so QQQ needs forward (paper) trading before real money.
The edge is in SHARES (or futures/leveraged ETF), not bought options.
