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


## Joyeb's standing rule (2026-11-03)
- NO TradingView / Pine Script deliverables. Every indicator or filter we build goes into the LOCAL live chart:
  add a module in lab/indicators/ (DEFAULTS, GRID, compute, signal, optional markers/COLORS/NOTE/DISPLAY_NAME),
  register it in lab/indicators/__init__.py so it appears in the Indicator dropdown at http://localhost:8600,
  run the tests, restart the server, and show it on the chart.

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
lab/data.py              Yahoo download + cache (daily/hourly research)
lab/backtest.py          position-based engine: signal -> next-open fills, fees, slippage
lab/metrics.py           scorecard (Sharpe, Sortino, max DD, win rate, profit factor...)
lab/walkforward.py       grid search + walk-forward
lab/exits.py             trade simulator: stop, TP1/2/3 thirds, breakeven, timeout, reversal
lab/options.py           Black-Scholes option model (0DTE + weekly), IV = 1.15x realized vol, spreads
lab/scalp.py             option scalp simulator on 1-min bars (calls/puts, ATR stop/target, time stop)
lab/odte.py              intraday signal generators (SATS, ORB, VWAP pullback, breakouts, random)
lab/indicators/          sats (faithful port, matches TradingView), sats_pro, adaptive_macd, sma_cross
live/                    live chart app: FastAPI server + TradingView lightweight-charts page
paperbot/                PAPER bot: the chart rule (lab/forward.py scalp) live, one cycle per minute on the Azure VM
start_live.bat           start live app -> http://localhost:8600/?sym=MU&tf=3m&ind=sats
app.py                   Streamlit backtest dashboard
research/                every study (scripts + results); see PROGRESS.md for what each found
research/alpaca_download.py   1-min bars from Alpaca into data/alpaca/<SYM>_1m.csv.gz (keys in .env)
pine/                    original Pine sources (read-only reference)
tests/                   pytest suite (26 tests) incl. no-look-ahead tests for every indicator
```
Data on this PC (gitignored): `data/alpaca/` = 1-min SPY QQQ IWM MU AMD META 2019-01 -> 2026-11
(Alpaca SIP). `data/research/` = Yahoo 20-symbol set. `.env` holds ALPACA_API_KEY / ALPACA_SECRET_KEY:
never print, log or commit them.

## Research protocol (keep using it)
- Read the DATA EXPOSURE LOG in PROGRESS.md before calling any period "unseen"; update it whenever you look at new data.
- Data is local only (gitignored). Work in the local folder; never upload data or .env anywhere.
- DEV = 2019-2023, HOLDOUT = 2024-01-01 onward. The holdout is still UNUSED for all intraday work.
  Write finalists + pass rule into PROGRESS.md BEFORE running a confirmation or holdout test.
- Always compare signals against `random_3m` (random entries) on the underlying, and report
  option P&L with lab/scalp.py (0DTE for SPY/QQQ/IWM, weekly + half_spread_pct for single stocks).
- Joyeb trades 0DTE SPY/QQQ/IWM and MU/AMD options, scalps < 30 min, on 3m charts.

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
  Exception (Joyeb, 2026-12-13): `paperbot/` places PAPER orders on its own, in the separate $100k paper
  account only, within its fixed limits, and only for the sleeves he switches on at joyebkashyeb.com.np/terminal.
  Development tests never call the real order endpoints (tests/test_paperbot.py uses fakes; use `--dry-run`).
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


## Current state (2026-11-05)
Main view: sats_ehlers_b1 (SATS + SuperSmoother, same bar or 1 before, plus the daily fresh-start signal). Full briefing: .agents/rules/indicator-lab.md. Pine: pine/sats_supersmoother.pine is kept in sync on request.

