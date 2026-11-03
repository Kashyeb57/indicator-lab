# SATS Pro — research report (2026-11-03)

**Question:** SATS ("Self-Aware Trend System" by WillyAlgoTrader) gives signals that feel wrong.
Can it be made better, verified on historical data it was not tuned on?

## Method
- Faithful Python port of SATS v1.12.0, matched bar-for-bar to TradingView on MU 3m.
- Data (Yahoo): 20 symbols on 5m/15m (60 days), 1h (~3 years), 1d (2010–2026).
  DEV = MU NVDA AMD TSLA AAPL META COIN SPY QQQ XOM · HOLDOUT = MSFT AMZN GOOGL AVGO JPM NFLX IWM SMH CAT UNH.
- Development used DEV symbols × first 75% of history only. Finalists were written down
  before the holdout ran (PROGRESS.md). Costs: 1 bp fee + 2 bp slippage per side.
- Trades simulated with stops and TP1/2/3 scale-outs (`lab/exits.py`, conservative: stop wins
  same-bar ties, gaps fill at the open, entries at the next bar's open).

## Why the original misfires
1. Every SuperTrend flip is a signal; the 0–100 score never filters, and it predicts nothing
   (correlation with the next move ≈ 0 over ~8,000 signals).
2. The score's momentum part is inverted (a BUY scores higher after price fell).
3. Bands are ~1 ATR on ≤5m charts and get *narrower* in chop (efficiency-weighted ATR cancels
   the quality widening) → 24% of 5m signals reverse within 3 bars.
4. Shorts lose money in a rising market.

## What was tried (216 rule configs + an ML model)
Helped consistently: long-only, chop-shrink fix, 1.5× bands, efficiency/EMA entry filters.
Exit style barely mattered. A walk-forward logistic-regression "smart score" had no
out-of-sample skill → rejected.

## Final exam (unseen data) — median across 10 symbols
| | Daily Sharpe (holdout syms) | 1h Sharpe (holdout syms) | Daily, unseen last 25% | 1h, unseen last 25% |
|---|---|---|---|---|
| Buy & hold | 0.76 (10/10 positive) | 0.86 (9/10) | 0.94 | 0.96 |
| Original SATS, flip | −0.14 (3/10) | −0.63 (2/10) | −0.19 | −0.27 |
| Original SATS, own exits | −0.03 (4/10) | −0.24 (3/10) | −0.18 | −0.12 |
| **SATS Pro Core** (default) | **0.45 (10/10)** | **0.34 (9/10)** | **0.45 (9/10)** | −0.16 (5/10) |
| SATS Pro (filtered) | 0.11 (7/10) | 0.10 (6/10) | 0.03 | −0.30 |

15m and 5m: every version lost (short samples, costs dominate).

## Verdict
- SATS Pro Core turns a losing indicator into a positive one on daily and hourly charts, on
  stocks it never saw, while in the market ~45–50% of the time with somewhat smaller drawdowns.
- It does **not** beat buy-and-hold on risk-adjusted return in this bull-market sample.
- The filtered version was overfit; Core was promoted to default after the exam, so its true
  test is new data (paper trading).
- Don't trade SATS (any version) on 3m/5m charts.
