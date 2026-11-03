# Quant Velocity (MS444) — out-of-sample check (2026-11-03)

Source: `C:\Users\herei\OneDrive\Desktop\MS444\backtest_quant_velocity_rulebased.py` (Joyeb's code,
first copy of the file = the 3-mode version that produced `rulebased_diagnostics_*.csv`).
Harness: `run_qv.py` loads that code unchanged, feeds it Alpaca 5m regular-session bars
(resampled from 1-min) through its own `data_path` option, and adds 3 bps/side costs afterwards.

## Code review findings
- No trading costs in the original backtester; entries fill at the signal bar's own close.
- Multi-TF mode merges 1h bars by START time -> uses the 1h close up to 55 min early (look-ahead).
- Thresholds are in price ticks (e.g. slope_thresh = 10 ticks), so they depend on the stock's price level.
- The logistic "gating" model is fit on 58 trades, judged on in-sample accuracy, and only logged
  per trade (it never gates entries).
- The file contains two full copies of the code; running it executes both.
- Strong-regime filters were added after studying the losing trades of the same 60-day window.

## Results (`qv_by_year.csv`)
Reproduction on META Feb-May 2026: 53 trades (original 55), PF 1.49 gross (original 2.32).
META Strong Regime by year, net of costs: PF 0.72 (2019), 0.63, 0.75, 1.03, 0.78, 0.69, 0.78 (2025),
1.10 (2026 = the tuning year). Gross average trade ~0% in 2019-2025.
All 6 symbols 2019-2026: Strong Regime net PF 0.56-0.95, positive in 0-3 of 8 years.
**Conclusion: the MS444 results were in-sample; the strategy has no edge on unseen years.**
