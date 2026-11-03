# PROGRESS — handoff log

Newest entry on top. Every assistant adds an entry before stopping.

---

## 2026-11-03 — Claude (live chart app)
**Done**
- `app.py`: Streamlit backtest dashboard (backtest / optimize / walk-forward).
- `live/`: TradingView-style live chart app. FastAPI server (`live/server.py`) + TradingView
  lightweight-charts v4 frontend (`live/static/index.html`). Polls Yahoo every 5s, timeframes
  1m–1w (3m and 4h resampled from 1m/1h), indicator lines + BUY/SELL markers from any
  registered indicator, live signal badge, editable watchlist (saved in browser).
  Start with `start_live.bat` -> http://localhost:8600
- Indicators can define `PANE = "lower"` (oscillators drawn in a bottom pane) and an optional
  `markers(df, **params)` returning rows (time, side, text) for custom labels like "BUY 23".

**Next (live app)**
- Port Joyeb's indicators so they appear in the dropdown.
- Feature ideas: alerts (sound / Telegram) on new signals, paper-trading account,
  faster tick feed (Finnhub/Alpaca websocket), indicator settings panel, drawing tools.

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
