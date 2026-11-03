# indicator-lab

Test and improve trading indicators in Python — honest backtests, no TradingView needed.

- **No look-ahead:** signals on bar *t*'s close are filled at bar *t+1*'s open (enforced by tests).
- **Realistic costs:** fees and slippage on every position change.
- **Walk-forward testing:** parameters are tuned on past data and judged only on unseen data.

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

## Working with AI assistants
See [AGENTS.md](AGENTS.md) for the rules and [PROGRESS.md](PROGRESS.md) for where things stand.

*Research and education only — not financial advice.*
