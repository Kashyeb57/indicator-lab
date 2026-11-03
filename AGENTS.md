# AGENTS.md — read this first

This file is the shared brief for every AI assistant working on this repo
(Claude, ChatGPT/Codex, GitHub Copilot, Gemini…). Joyeb switches between them
when one hits its usage limit, so **always leave the repo in a state the next one
can pick up**.

## What this project is
A Python lab for testing and improving Joyeb's own trading indicators (originally
written in TradingView Pine Script) without needing TradingView. Goal: honest,
bias-free backtests and out-of-sample (walk-forward) results. Also a portfolio
piece for quant master's applications, so keep code clean and explained.

## Rules
1. **Read `PROGRESS.md` before doing anything.** It says what's done and what's next.
2. **Update `PROGRESS.md` before you stop** — what you did, what's half-finished, what's next.
3. No look-ahead: signals use data up to bar t's close; the engine fills at bar t+1's open.
   Never use `shift(-n)` or future data inside an indicator. `tests/test_no_lookahead` must pass.
4. Run `python -m pytest -q` before committing. Don't commit with failing tests.
5. Original Pine sources live in `pine/` and are never edited — they are the reference.
6. A Python port must match the Pine indicator's values (parity check) before its
   backtest results are trusted. Note parity status in `PROGRESS.md`.
7. Judge improvements on **walk-forward / out-of-sample** results, not in-sample optimisation.
8. Never commit `data/`, `reports/`, `.env` or API keys.
9. Small commits with clear messages. Push to `origin main` when a step is complete.
10. This is research, not financial advice; never place real trades from this repo.

## Layout
```
lab/data.py            download + cache OHLCV (yfinance), or load your own CSV
lab/backtest.py        engine: signal -> next-open fills, fees, slippage, trade list
lab/metrics.py         scorecard (Sharpe, Sortino, max DD, win rate, profit factor…)
lab/walkforward.py     grid search + walk-forward out-of-sample testing
lab/indicators/        one file per indicator (DEFAULTS, GRID, compute, signal)
pine/                  original Pine Script sources (read-only reference)
run.py                 CLI: backtest / optimize / walkforward
app.py                 Streamlit backtest dashboard (streamlit run app.py)
live/                  live chart app: feed.py (data), server.py (FastAPI), static/index.html
start_live.bat         double-click to start the live app at http://localhost:8600
tests/                 engine + no-look-ahead tests
```

## Feature source: day-trader-skill (keep the core solid)
`../day-trader-skill` (github.com/Jakeschincariol/day-trader-skill, MIT) is a parts bin
for new features: exit/stop planning, position sizing, risk checks, alerts, news,
earnings, scanner, Alpaca paper broker. Audited 2026-11-03: stdlib only, read-only
public data (Yahoo, SEC, House disclosures), 315 tests pass. Its skills are also
installed in `~/.claude/skills` and the my-skills library.

How to borrow from it without breaking what works:
- **The core is frozen unless a bug is proven**: `lab/backtest.py`, `lab/metrics.py`,
  `lab/walkforward.py`, `lab/data.py`, `live/feed.py`. Don't change their behaviour to fit a feature.
- New features go in **new modules** (e.g. `lab/risk.py`, `lab/sizing.py`, `live/alerts.py`)
  with their own tests. Port the logic and credit the source in the file header (MIT).
- Don't import from `../day-trader-skill` at runtime; copy and adapt, so this repo stands alone.
- Its `timemachine` is a Monte Carlo of the last 60 days — useful for one-trade odds, but
  strategy verdicts come only from this repo's walk-forward test.
- Anything that touches a broker: paper account only, explicit user confirmation per order,
  keys in `.env` (never committed). No live-money trading.
- Full test suite must pass before and after every feature.

## Adding an indicator
Copy `lab/indicators/sma_cross.py`, implement `compute()` (the lines) and `signal()`
(1 long / 0 flat / -1 short after each bar close), register it in
`lab/indicators/__init__.py`, then run the tests.

## Pine → pandas cheat sheet
| Pine | pandas |
|---|---|
| `ta.sma(x, n)` | `x.rolling(n).mean()` |
| `ta.ema(x, n)` | `x.ewm(span=n, adjust=False).mean()` |
| `ta.rma(x, n)` (RSI/ATR smoothing) | `x.ewm(alpha=1/n, adjust=False).mean()` |
| `ta.stdev(x, n)` | `x.rolling(n).std(ddof=0)` |
| `ta.highest(x, n)` / `ta.lowest` | `x.rolling(n).max()` / `.min()` |
| `x[1]` | `x.shift(1)` |
| `ta.crossover(a, b)` | `(a > b) & (a.shift(1) <= b.shift(1))` |
| `ta.change(x)` | `x.diff()` |
| `nz(x)` | `x.fillna(0)` |
Note: Pine's `ta.ema`/`ta.rma` seed with an SMA of the first n bars; tiny early
differences vanish after warm-up — compare parity after ~3×n bars.
