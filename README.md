# indicator-lab

**Question:** do the 3-minute chart signals I was watching survive honest testing once option costs are charged?

**Short answer:** no. Across 134,381 signals on SPY, QQQ, IWM, MU and AMD (2019 to 2026), no filter I tried
beat option costs on held-out data. Of 10 rules run once on 2024 to 2026, 2 passed on price (QQQ noise-area
momentum and the opening continuation); none paid for options.

**All 38 tests, the chart, and build-year vs test-year charts:** https://joyebkashyeb.com.np/indicator-lab

## Rules I held myself to
- Build and tune on **2019 to 2023** only. **2024 onward is the holdout.**
- Write the exact pass rule into [PROGRESS.md](PROGRESS.md) **before** running a holdout, and run it **once**.
- No look-ahead: a signal on bar *t* fills at the next 1-minute open (enforced by tests).
- Charge option spreads and commissions; later, check the losses against real option trade prints.

## What I tested
- A Python port of the free TradingView indicator **Self-Aware Trend System** by WillyAlgoTrader (v1.12.0),
  matched to TradingView's MU 3-minute signals bar for bar on two test days. Credit and license: [NOTICE.md](NOTICE.md).
- Filters on its signals: Ehlers SuperSmoother, Ultimate Smoother, Voss and Reflex; Adaptive MACD; volume;
  higher-timeframe trend; opening gaps; 5-minute bars; a walk-forward ML filter (38 features, trained on earlier years only).
- A replication of Zarattini, Aziz and Barbon (2024) noise-area intraday momentum.

## Results
A hit = 1.5 ATR in profit before a 1 ATR stop within 30 minutes. Options need about 40% hits to break even.

| Test | Result |
|---|---|
| Indicator signals, any filter (DEV) | 33 to 36% hits; random entries 34% |
| Walk-forward ML filter (DEV) | out-of-sample AUC 0.52; top decile still loses on options |
| SuperSmoother filter, 3m (holdout) | small price edge (+0.018 R), options -$11.33 per trade |
| Day-start rule (holdout) | price edge held (+0.110 R); shares and options lose: FAIL |
| Opening continuation, gap of 2% or more (holdout) | +0.292 R on price, 1%-in-the-money options -$45.31 per trade: FAIL |
| Same filter on 5-minute bars (holdout) | FAIL |
| Day-start rule, real option prints (2024+, descriptive) | -$3.62 per contract before spread, -$14.18 after (1,568 trades) |
| Noise-area momentum, shares (holdout) | QQQ PASS (Sharpe 1.26), SPY and AMD fail |

Every result, pre-registration and data-exposure note is in [PROGRESS.md](PROGRESS.md).
Year-by-year numbers: [research/yearly_summary.csv](research/yearly_summary.csv) (made by `research/yearly_summary.py`).

## Forward test
Three frozen rules (scalp, day start, opening continuation) were pre-registered on 2026-11-09 to be judged only on
sessions from 2026-11-10 on, priced with real option trades, and read once at the 60th session (about Feb 2027).
Rules and pass criteria: top of [PROGRESS.md](PROGRESS.md). Run `python research/forward_ledger.py` after the close;
it catches up missed days.

## Data
No market data is in this repository. Download 1-minute bars with `research/alpaca_download.py` (needs your own
Alpaca keys in `.env`, see `.env.example`) into `data/alpaca/`.

## Setup (Windows PowerShell)
```powershell
cd $HOME\Projects\indicator-lab
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m pytest -q
```

## Dashboard
```powershell
.venv\Scripts\streamlit run app.py
```
Opens in your browser at http://localhost:8501.

## Command line
```powershell
python run.py backtest    sma_cross SPY --plot
python run.py backtest    sma_cross BTC-USD --start 2018-01-01 --param fast=10 --param slow=100
python run.py optimize    sma_cross SPY        # in-sample grid search (optimistic)
python run.py walkforward sma_cross SPY --plot # out-of-sample — the number to trust
```
Options: `--interval 1d|1h|15m…`, `--fee-bps`, `--slippage-bps`, `--start`, `--end`.

## Live chart
```powershell
.venv\Scripts\python.exe -m uvicorn live.server:app --port 8600
```
Then open http://localhost:8600/?sym=MU&tf=3m&ind=sats_ehlers_b1

## Working with AI assistants
I used AI coding assistants on this project. [AGENTS.md](AGENTS.md) holds the rules they follow.

*Research and education only, not financial advice.*
