# PROGRESS — handoff log

Newest entry on top. Every assistant adds an entry before stopping.

---

## 2026-11-03 — Claude (setup)
**Done**
- Repo scaffold: data layer (yfinance + local cache), backtest engine (next-bar-open
  fills, fees + slippage, trade list), scorecard, grid search, walk-forward, CLI, tests.
- Template indicator `sma_cross` to prove the pipeline works end to end.
- Handoff docs: `AGENTS.md` (rules for all AIs), this file, Copilot instructions.

**Next**
1. Joyeb adds Pine sources to `pine/`: Quant Velocity Hybrid Pro, Adaptive MACD oscillator.
2. Port Adaptive MACD to `lab/indicators/adaptive_macd.py`; parity-check vs TradingView values.
3. Port Quant Velocity Hybrid Pro the same way.
4. Agree the trading rules for each (when to go long/flat/short) with Joyeb.
5. Backtest + walk-forward on the markets/timeframes Joyeb chooses (not decided yet).
6. Improvement ideas to test (out-of-sample only): volatility/regime filter, ATR stops,
   combining both indicators, position sizing by volatility.

**Open questions for Joyeb**
- Which markets and timeframe? Which signal rules?

## Parity status
| Indicator | Ported | Matches Pine | Notes |
|---|---|---|---|
| adaptive_macd | no | – | |
| quant_velocity_hybrid_pro | no | – | |
