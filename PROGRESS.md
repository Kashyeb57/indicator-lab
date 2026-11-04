# PROGRESS — handoff log

Newest entry on top. Every assistant adds an entry before stopping.

---

## 2026-11-03 — Claude (literature search -> noise-area strategy; PRE-REGISTERED HOLDOUT RUN)
Searched papers/GitHub/Reddit. Best lead: Zarattini, Aziz & Barbon (2024) "Beat the Market" noise-area
intraday momentum. Also: Baltussen et al. (JFE 2021) gamma-hedging intraday momentum (needs paid GEX data);
Beckmeyer et al. (2023) retail 0DTE buyers lose; meta-labeling literature shows small gains.
Replicated the authors' exact rules (research/noise_area.py). DEV 2019-2023 shares: QQQ Sharpe 1.34, SPY 1.05,
AMD 1.03 (5/5 years each); IWM, MU negative. Options version loses. As a SATS filter: no improvement.
Holdout pre-registered (research/noise_area_PREREG.md, commit bc0a0d8), run once: QQQ PASS (Sharpe 1.26,
+9.1% in each of 2024/2025/2026), SPY fail (0.01), AMD fail (0.22). Details: research/noise_area_RESULT.md.
Next: forward paper-trade the QQQ noise-area strategy in SHARES (not options); add noise bands to live chart.
DATA EXPOSURE: the noise-area strategy has now SEEN 2024-05 -> 2026-10 for SPY, QQQ, AMD.


## 2026-11-03 — Claude ("stocks in play" RVOL test + RVOL badge on live chart)
`research/rvol_orb.py`, DEV 2019-2023 only, SPY QQQ IWM MU AMD META. Signal at 09:35 in the direction
of the first 5m candle, bucketed by opening RVOL (first 5m volume / 14-session average).
- Shares, paper-style (stop 10% daily ATR, hold to close, 6 bps): avg trade -6.2 bps (RVOL<1),
  -2.1 (1-1.5), -0.3 (>=1.5), +1.25 (>=2, 2/6 symbols, 2/5 years), -6.3 (>=3). Not an edge.
- Option scalp 30 min: all buckets negative (PF 0.79-0.99); random direction no worse.
- The paper's edge comes from ranking a broad universe daily (top ~20 of thousands) -> needs a broad
  universe (Codex is planning it). Not testable on 6 fixed symbols.
Live chart: RVOL badge next to the symbol ("RVOL 2.3x · open 3.1x", orange >=1.5, red >=3) and an RVOL
column in the watchlist (Yahoo 5m, last 20 sessions, cached 60s). Information only, not a signal.


## DATA EXPOSURE LOG (what has already been looked at — read before defining any "unseen" test)
| Data | Period | Symbols | Exposure |
|---|---|---|---|
| Yahoo 1d | 2010-01 -> 2026-11 | 20-symbol set (incl. MU, AMD as DEV) | SATS Pro: DEV 75% tuned; last 25% + holdout symbols tested ONCE. Fully seen. |
| Yahoo 1h | 2023-12 -> 2026-11 | same 20 | Fully seen (SATS diagnosis, SATS Pro dev + exam). |
| Yahoo 5m/15m | 2026-08-11 -> 2026-11-03 | same 20 + MU live | Fully seen (diagnosis, exam, live chart). |
| Alpaca 1m | 2019-01 -> 2023-12 | SPY QQQ IWM MU AMD | DEV for all intraday work (0DTE strategies, SATS filter ML, Adaptive MACD). |
| Alpaca 1m | 2024-01 -> 2026-11 | SPY QQQ IWM MU AMD | NOT used to choose/tune any intraday strategy. BUT seen: (a) Quant Velocity results 2024-2026 for META SPY QQQ AMD MU IWM (evaluation only); (b) aggregate SATS win rate printed by sats_filter_data.py over 2019-2026; (c) MU 3m Nov 2-3 2026 (parity check, screenshots, live chart). |
| Alpaca 1m | 2019-01 -> 2026-11 | META | Quant Velocity check only; Joyeb tuned QV on META ~Feb-May 2026. |
| Joyeb's own tuning | 2026 | META (QV), MU/IWM 3m (SATS, by eye on TradingView) | Treat 2026 on these as in-sample for his indicators. |

**2026-11-03 parsing exposure:** the Codex volatility study loaded a chunk spanning early 2024 for SPY, QQQ, IWM, MU and AMD, then discarded all 2024+ rows before analysis; see study entry below. No post-2023 values or outcomes were reported.

**Cleanest remaining tests:** (1) Alpaca 2024-01 -> 2025-12 for SPY QQQ IWM AMD for any NEW intraday strategy
chosen on 2019-2023 (MU 2025-2026 is partly seen); (2) forward data from 2026-11-04 on (paper trading) = fully clean.

## 2026-11-03 — Codex (SATS paper review and same-clock filter)
- Read six studies; annotated mechanisms, caveats and candidate adaptations in
  research/SATS_PAPER_REVIEW.md. Main leads: same-clock intraday persistence;
  market/sector cross-sectional information; timestamped news and liquidity;
  and rare extreme-move reversals. Distinguish each paper's horizon, universe
  and data from a proven 3-minute SATS edge.
- Exploratory adaptation of Heston, Korajczyk and Sadka (2010): compare each
  SATS 3m flip with the sign of mean return during the same 30-minute clock
  interval on the prior 5 trading sessions. Group agree/disagree and unfiltered.
  Use 2019-2023 Alpaca 1m SPY QQQ IWM MU AMD only, no 2024+ OHLCV parsed;
  previous five intervals all precede today's decision. Simulate 1.5 ATR target,
  1 ATR stop, max 30 minutes, stock 6 bps round trip and existing modeled options.
  Three random seeds; random 3m entries occur at/after signal, on the same day
  in the same 30-minute interval and side. Independent overlap constraints may
  alter executed counts; no confidence intervals or independent holdout.
- Net mean stock bps per trade for agreeing SATS: SPY -6.34 (8,196 trades),
  QQQ -6.26 (8,205), IWM -6.31 (8,427), MU -5.67 (8,040), AMD -6.01
  (7,876). All five are negative in each dev year. Random seed means respectively
  -6.22..-6.04, -5.87..-5.69, -6.18..-6.04, -6.01..-5.65, -5.39..-5.28.
  Disagreeing signals also negative in every dev year for all five symbols.
  Agreement modeled option P&L per contract: SPY -$5.46, QQQ -$5.05,
  IWM -$5.60, MU -$5.79, AMD -$6.89. These are model estimates.
- No winner, new finalist or confirmation test. Study code
  research/stock_time_sats_dev.py and per-year stock_time_sats_dev_<SYM>.csv.
  Stock data reused the already exposed 2019-2023 dev periods; no change to
  2024+ exposure and no private data uploaded. Next pursue event/news timestamps
  and/or point-in-time cross-sectional breadth; the existing price-only tests
  do not establish that either will work.

## 2026-11-03 — Codex (stocks-in-play research plan; no holdout test)
Objective: determine whether a point-in-time universe selected for unusually high
activity adds stock-trading edge within a 30-minute holding period. A paper's
all-day exit and broad-universe performance do not establish this result.

### Universe and acquisition plan
- Obtain a point-in-time, delisting-inclusive US common-stock master with listing
  and delisting dates, identifiers, exchange, ticker changes, share class and
  corporate actions. Alpaca's current active/inactive asset endpoint can seed a
  feasibility list, but is not established to be a complete historical universe.
  If the historical security master is unavailable, mark the experiment
  survivor-biased and exploratory; do not call it a clean confirmation.
- Use Alpaca historical 1-minute SIP stock bars, with explicit end no later than
  2023-12-31 for development. Batch symbols and bounded date windows; follow
  next_page_token until exhausted, respecting rate-limit headers and recording
  failed/missing symbols. Existing research/alpaca_download.py defaults to now,
  so DO NOT run it for this study until it gains a tested hard end-date guard.
  First do a small dev-only feasibility and storage/rate-limit estimate; no bulk
  download or spending has been authorized by this plan.
- Keep raw data and security-master snapshots in gitignored data/, locally only;
  store manifest with source/feed, request dates, adjustment, as-of mapping,
  symbols, listing interval, retrieval timestamp, hashes, coverage and failures.
  Keep credentials private. SIP and IEX volume differ; do not silently substitute
  IEX. Use a consistent split/volume adjustment policy and audit split dates.
- Source links:
  https://docs.alpaca.markets/us/reference/stockbars
  https://docs.alpaca.markets/us/v1.4.2/reference/get-v2-assets-1
  https://docs.alpaca.markets/us/docs/market-data-faq

### Development design (not yet a selected finalist)
- Day-by-day, using only information available at the time: eligible historical
  common stocks with a trailing price/liquidity screen; compare the first 5-minute
  volume with the same 5-minute period of prior sessions. Rank eligible stocks,
  examine the top names, and test explicitly defined opening-range breakouts and
  SATS signals separately. 1-minute path, decision after completed bar, next
  feasible open, no overnight positions, max 30-minute hold; realistic stop
  gaps, adverse stop/target ordering, position limits and multiple cost levels.
- Compare each signal with repeat-seeded random entries from the same eligible
  universe, same day/time bucket, side and comparable activity/liquidity regime;
  both arms use identical entry/exit and cost rules. Report coverage, exclusions,
  trade counts, matched baselines, expected return per trade, net P&L, drawdown
  and per-year/ticker breakdowns. Include lab/scalp.py modeled option P&L as a
  secondary diagnostic only, clearly labeled model and assumptions.
- Develop on 2019-2023 with expanding chronological folds and freeze the exact
  signal, data universe, rules, baseline, costs and one candidate before any
  holdout; no selection from 2024+ performance. Guard boundary as-of dates,
  indicator warmup and stop labels against leakage. Study shares and option costs
  independently; model returns cannot validate actual option execution.

### Proposed confirmation pass rule (recorded before any holdout)
Fix candidate and exact eligible universe in a dated finalist entry BEFORE
confirmation. Primary outcome is mean stock bps per trade after 6 bps round trip,
with daily-clustered bootstrap over complete trading days. The candidate passes
only if ALL hold: at least 200 completed trades across at least 50 distinct stocks;
positive mean net bps; positive mean net bps in each calendar year evaluated;
95% lower bootstrap bound > 0 for net bps AND for its difference from the
matched-random mean; mean net bps remains positive under 12 bps round-trip cost.
Freeze random seeds, resampling count and simulation/coverage details in the
finalist entry. Report all results including failures and no-trade days. If the
historical universe, data quality or minimum sample cannot be established, report
inconclusive rather than pass. This is a proposed screen, not a profitable-trading
claim; any later change requires a new, unexamined test period.

The exposure log controls interpretation: 2024-2025 for existing tickers has
partial prior exposure (including Quant Velocity and aggregate SATS), and MU
2025-2026 partly seen. A broader universe during those dates is NOT automatically
a wholly unseen market period. Identify per-symbol and cross-study overlap in the
finalist entry; reserve truly forward data as the cleanest independent check.
No data was downloaded, no credentials read, no 2024+ bars examined, and no
finalist or holdout selected in this planning step.

## 2026-11-03 — Codex (external filter research + same-clock volume exploration)
- Reviewed Zarattini, Barbon and Aziz's 5-minute opening-range breakout / stocks-in-play
  paper (https://www.alexandria.unisg.ch/server/api/core/bitstreams/3c2989c4-688d-4d78-8a71-f02690990d51/content),
  an independent GitHub implementation (https://github.com/hsaeed22058/strategy-backtest),
  and execution concerns from https://www.reddit.com/r/Daytrading/comments/1x0gv3m/.
  Paper ranks a broad stock universe by opening 5-minute volume relative to prior
  openings and frequently exits at session close. Its results are not a 30-minute
  scalp result. The GitHub implementation discloses universe survivor bias,
  optimistic stop fills, and does not check the entry bar for a stop.
- New development-only adaptation: at each signal close compare latest completed
  5-minute bar volume to the mean of the same clock slot in the previous 20
  sessions (minimum 15); filter RVOL >=1.5. 2019-2023 Alpaca 1m SPY QQQ IWM MU
  AMD only, reader stops at first 2024 timestamp before parsing its OHLCV.
  Test SATS 3m flips and existing 5m volume-z>2 breakout with existing 1.5 ATR
  target / 1 ATR stop / 30-minute max, 6 bps assumed stock round trip; 3m random
  same-side, same-day and same half-hour, at or after signal, one seed. Random
  entries are not matched by RVOL; this and independently imposed position
  overlap limit comparison. Outputs research/stock_rvol_dev_<SYM>.csv;
  code research/stock_rvol_dev.py.
- None of these filtered stock strategies was positive over 2019-2023. AMD breakout
  filtered: 593 trades, -3.31 bps after costs, 2/5 positive years; matched random
  568 trades, -4.38 bps; modeled weekly-option P&L -$4.30/contract. Unfiltered
  AMD breakout: 1,014 trades, -3.00 bps, modeled options -$4.46/contract.
  SPY breakout filtered: 559 trades, -7.02 bps vs random -6.63; SATS filtered
  negative on every ticker. These are development explorations, not independent
  confirmation, and not a replication of the paper's universe, entries or exits.
- Exposure: 2019-2023 stock data on five symbols used again; previous documented
  boundary chunk exposure remains. No new 2024+ OHLCV analysis or holdout test.
  No finalist selected. Next investigate event-specific stock selection and
  cleaner matched random controls; do not claim an edge from these results.

## 2026-11-03 — Codex (stock volatility regime exploratory study)
- Development only: Alpaca 1m SPY QQQ IWM MU AMD, 2019-2023. SATS 3m flips and
  5m volume-z>2 breakout; 1.5 ATR target, 1 ATR stop, maximum 30 minutes,
  one position per symbol, assumed stock cost 3 bps per side. Compared all,
  high and low trailing 3m realized-volatility regimes to seeded same-day,
  same-side random 3m entries after the signal in the same half-hour window.
- Across all symbols and regimes, mean stock P&L after six bps round trip was
  negative. Closest was AMD breakout in low volatility: -2.21 bps/trade,
  87 trades over 5 years, 3/5 positive years; matched random -5.73 bps,
  76 trades, 1/5 positive years. AMD all-regime breakout -3.00 bps over
  1,014 trades, 2/5 years positive; random -4.65 bps. Results are exploratory,
  not walk-forward-selected or a preregistered independent confirmation.
- Modeled option P&L for AMD low-vol breakout -$4.83/contract, all-regime
  -$4.46/contract, using existing weekly model and 1.5% half-spread; these are
  modeled rather than actual option fills. Remaining annual stock and option
  summaries: research/stock_vol_dev_<SYM>.csv; study: research/stock_vol_dev.py.
- Random arms preserve signal side and time window but do not exactly match
  volatility regime or individual fills; one random seed, independent position
  constraints, overlapping events and small low-vol counts limit interpretation.
  Costs are assumptions. No finalist was selected and no holdout test was run.
- DATA EXPOSURE: reader used for these runs parsed the first 200,000-row chunk
  crossing 2024 for each symbol before discarding post-2023 rows; no post-2023
  OHLCV was displayed, scored, or used in indicators. This is parsing exposure
  and is not a claim the rows were never loaded. Reader was then changed to stop
  at the first 2024 timestamp before parsing OHLCV; SPY dev-only load verified.
- Baseline and post-study pytest: 26 passed. Next: improve random matching and
  test new hypotheses on dev; only preregister a confirmation if one earns it.

## 2026-11-03 — Claude (MS444 folder review: Quant Velocity)
Details: `research/quant_velocity/README.md`. Joyeb's own backtester run unchanged on Alpaca 5m
data 2019-2026 for META SPY QQQ AMD MU IWM. Strong Regime on META: net PF < 1 in every year except
2022 (1.03) and 2026 (1.10, the year it was tuned on). Gross edge ~0 out of sample. Code issues:
no costs, same-bar-close fills, multi-TF look-ahead, price-level thresholds, logistic gate on 58 trades
(in-sample only, not used to gate), duplicated code. Term project (NVDA ~ SPY + META same-day returns)
is explanatory, not predictive -> not a trading signal.

## 2026-11-03 — Claude (Adaptive MACD: port + filter test, dev 2019-2023)
- Ported Joyeb's "Adaptive MACD Final (Inflection-Filtered)" -> `lab/indicators/adaptive_macd.py`
  (Pine in `pine/adaptive_macd_final.pine`), registered for the live chart (lower pane).
- **Logic bug in the Pine:** buy_confirm = strong_rise (curve > +0.2 ATR, slope accelerating) AND
  approaching_zero_up (slope shrinking 3 bars -> curve < 0). Contradictory -> "BUY (→0)" / "SELL (→0)"
  can never fire. strong_rise/fall themselves fire ~0.2x/day on 3m (slope > 0.5 ATR is very large).
- `research/macd_filter.py` (SATS 3m signals, 5 symbols, 86,568 dev signals):
  rules: best = MACD hist agrees + slope agrees + RSI not diverging -> 35.1% win vs 34.1%, +0.021 ATR,
  keeps 25% of signals (tiny). RSI-diverging marks slightly worse signals (33.5%).
  ML walk-forward AUC: base 0.523, base+MACD 0.521, MACD-only 0.507 -> MACD adds no information.
  MACD crosses as own signal: 34.5% win vs random 34.3% -> no edge.
**Conclusion:** Adaptive MACD does not filter out bad SATS signals. Holdout 2024+ untouched.

## 2026-11-03 — Claude (SATS 3m "bad signal" filter, dev 2019-2023)
Dataset `research/sats_filter_data.py`: every SATS 3m signal on SPY QQQ IWM MU AMD 2019-2026
(134,381 signals), 38 features known at the signal (SATS internals, whipsaw density, bar shape,
VWAP, day context, gap, time of day, volume, 15m/60m/daily trend alignment, SPY alignment).
Label: 1.5 ATR target before 1 ATR stop within 30 min (1-min path). Base win rate 33-34% (= random).
Model `research/sats_filter_ml.py`: gradient boosting + logistic regression, walk-forward by year
(train < Y, test Y, Y = 2020..2023), pooled across symbols.
- OOS AUC 0.523 (HGB) / 0.522 (LR) — real but weak, stable by year (0.52-0.53) and symbol.
- Top decile wins 37.6% vs 34.3%; 30-min outcome +0.021 ATR vs -0.005 ATR.
- Main driver: time of day (later signals better); then gap, volume trend, day range, VWAP side.
- Option P&L (OOS dev): top 10% = -$5.21/contract/trade vs all = -$5.53 (median of 5 symbols);
  trades/day 11 -> ~2. Every symbol still negative. **Filter does NOT make SATS profitable.**
- Holdout 2024+ still untouched. Conclusion: good vs bad SATS signals are mostly only knowable in
  hindsight with price/volume information.

## 2026-11-03 — Claude (MU + AMD weekly-option scalps, dev 2019-2023)
Option model extended: weekly (Friday) expiry, half-spread 1.5% of premium, auto strike spacing;
random-entry benchmark added (`random_3m`). Data: Alpaca SIP 1-min MU/AMD 2019-01 -> 2026-11.
- MU and AMD: every strategy x exit loses in modeled option P&L (outputs: research/odte_dev_*_weekly.txt).
- SATS original 3m == random on the underlying (MU +0.005R vs random, AMD +0.000R); ~-$8.5 to -$10/contract/trade.
- Only volume momentum breakouts show directional skill (AMD +0.11R vs random; also positive on SPY/QQQ;
  not on MU) — ~4 bps gross, below even SHARE costs (6 bps round trip). Not tradeable as a <30-min scalp.
- Holdout 2024+ still untouched.
**Implication:** at a <30-min horizon there's no price-pattern edge here big enough to pay for options.
Where edges did show up: SATS Pro Core on 1h/daily (holdout-verified on stocks, earlier entry) -> next test:
SATS Pro 1h/daily signals traded with longer-dated MU/AMD options (2-6 weeks), and real option prices from Alpaca.

## 2026-11-03 — Claude (0DTE research) — DECISION LOG
Data: Alpaca SIP 1-min, SPY/QQQ/IWM 2019-01 -> 2026-11. DEV = 2019-2023, HOLDOUT = 2024+.
Option P&L: lab/options.py model (BS, IV = 1.15x 5-day realized vol, half-spread $0.01 SPY/QQQ, $0.015 IWM, $0.65/contract).
- SPY dev, 12 strategies x 8 exits: ALL lose. SATS orig 3m: -$5.2/contract/trade, 11 trades/day.
- SATS signals are indistinguishable from RANDOM entries on the underlying (avg R -0.016 vs -0.018,
  same target/stop hit rates). The -7%/trade is the cost of buying 0DTE (spread + theta + vol premium).
- Gao et al. (2018) intraday momentum: loses in 2019-2023 option form.
- Momentum breakout with volume z>2 (5m) and 15m breakout: positive on SPY dev.
  ~20 variants were tried on SPY -> multiple-testing risk.
**Pre-registered confirmation (before running): exactly these two, unchanged, on QQQ + IWM dev years:**
  A = momo_breakout_5m_z2 + exit hold_to_1555_ITM2 (2 strikes ITM, 30-min time exit)
  B = momo_breakout_15m + exit tgt1.5_stop1.0_30min (ATM)
  Pass = positive avg $/contract on BOTH QQQ and IWM. Then one holdout run on 2024+ for all 3 tickers.
**CONFIRMATION RESULT (`research/odte_confirm.py`): FAIL.**
  A: QQQ +$3.08 (PF 1.09, 3/5 yrs) but IWM -$0.70 (PF 0.97). B: QQQ -$1.13, IWM -$2.36.
  SATS original 3m: QQQ -$4.88, IWM -$5.33 per contract per trade (~12 trades/day, 0/5 years positive).
  -> Holdout (2024+) left UNTOUCHED for future hypotheses. Nothing shipped to the live chart.
**Conclusion:** no price-only signal tested beats the cost of BUYING 0DTE (spread + theta + vol premium,
  ~7%/trade for random entries). ITM strikes consistently lost less than ATM.
**Next idea (needs real option prices):** Alpaca historical option bars (from 2024-02) to (1) check
  this model against real 0DTE prices and (2) test defined-risk premium SELLING (credit spreads),
  the other side of the cost buyers pay. Caveat: in this model the seller edge partly comes from the
  IV = 1.15x realized assumption, so only real prices can answer it.

## 2026-11-03 — Claude (SATS Pro research) — DECISION LOG (written BEFORE the holdout test)
Dataset (`research/build_dataset.py`): DEV = MU NVDA AMD TSLA AAPL META COIN SPY QQQ XOM;
HOLDOUT = MSFT AMZN GOOGL AVGO JPM NFLX IWM SMH CAT UNH. Development used DEV symbols x first 75%
of each history only. Exits simulated with `lab/exits.py` (stop, TP1/2/3 thirds, breakeven, timeout).
- Stage 1 (`research/sats_pro_research.py`, 216 configs): consistent helpers across configs =
  long-only (largest), chop-shrink fix, 1.5x bands, ER filter, EMA trend filter. Exit style ~irrelevant.
  Original SATS: weighted Sharpe -1.3 (flip) / -1.9 (own exits). Best: +0.44 (B&H 1.22 in this bull run).
- Stage 2 (`research/sats_pro_ml.py`): logistic-regression meta-label, walk-forward by time.
  No out-of-sample skill (corr(p,R) -0.08..+0.12, unstable weights). **ML rejected.**
- All variants fail on 5m (costs > edge). Not recommended below 15m.
**Finalists, fixed before holdout:**
  PRIMARY  "SATS Pro"      = long-only, band 1.5x, chop fix, EMA100 trend filter, ER>=0.2, TP 1/2/3R thirds + breakeven, timeout 100
  SECONDARY "SATS Pro Core" = same without the EMA100/ER entry filters
The holdout result is reported for both whatever it shows; no further tuning after it.
**HOLDOUT RESULT** (`research/sats_pro_holdout.py`, full write-up `research/SATS_PRO_REPORT.md`):
Core: daily Sharpe 0.45 (10/10 holdout symbols positive), 1h 0.34 (9/10); unseen last-25%: daily 0.45, 1h -0.16.
Primary (filtered): 0.11 / 0.10 / 0.03 / -0.30 -> filters were overfit. Original: negative everywhere.
B&H still higher Sharpe (0.76-0.96). 15m/5m: all versions lose.
**Post-exam decision:** `sats_pro` default mode = "core" (made after seeing the holdout -> validate on paper trading).
Next: SL/TP lines on the live chart; paper-trade SATS Pro Core on 1h; port Joyeb's own indicators.

## 2026-11-03 — Claude (SATS port + diagnosis)
**Done**
- `lab/indicators/sats.py`: faithful port of "Self-Aware Trend System [WillyAlgoTrader]" v1.12.0
  (Pine source in `pine/sats_v1.12.0.pine`). **Parity: matches Joyeb's TradingView MU 3m labels
  bar-for-bar on 2026-11-02/03** (same bars; scores within a few points — Yahoo vs TV volume).
- Shown on the live chart with "BUY 23"-style labels (`/?sym=MU&tf=3m&ind=sats`).
- `research/sats_diagnose.py`: signal-quality study, 10 symbols, 5m/15m (Yahoo, ~6–12 weeks)
  and 1h (2023-12 -> 2026-11). Costs 3 bps/side.

**Findings (why signals "feel wrong")**
1. Every SuperTrend flip prints a signal. The score is display-only (never filters).
2. The score doesn't predict anything: correlation with the next-10-bar move ~0.00 (5m/15m),
   +0.02 (1h) over ~8,000 signals. On 5m, 40+ scores whipsaw MORE (36% vs 19%).
3. Score bug: momentum part rewards price moving AGAINST the signal (close[3]-close for a BUY);
   "break" part measures distance on the wrong side of the band. Fixing it (fix_score_direction)
   still doesn't make the score predictive.
4. Bands are tight (~1x ATR on <=5m because Auto picks the Scalping preset) and do NOT widen in
   chop (5m: 0.94 ATR in chop vs 1.10 in trend) — efficiency-weighted ATR shrinks ATR in chop,
   cancelling the TQI widening. 24% of 5m signals are reversed within 3 bars.
5. Char-flip signals (no price break) are rare (~1%): -59 bps avg on 5m/15m, +23 bps on 1h — mixed.
6. As stop-and-reverse it lost after costs everywhere tested (median: 5m -25%, 15m -9%,
   1h -36% vs buy&hold +86%). Quick fixes that helped on 15m did NOT hold on 2y of 1h data.

**Next**
- Test it the way it's meant to trade: its own SL + TP1/2/3 scale-out + timeout (needs exit
  simulator — roadmap item 1), long-only, and with a higher-timeframe trend filter.
- Port Joyeb's own indicators (Quant Velocity Hybrid Pro, Adaptive MACD).

## 2026-11-03 — Claude (day-trader-skill as feature source)
**Done**
- Cloned github.com/Jakeschincariol/day-trader-skill to `Projects/day-trader-skill`, audited
  (read-only public data, one `pdftotext` call, no secrets out), its 315 tests pass.
- Installed its 11 `trader-*` skills into `~/.claude/skills` and the my-skills library.
- Added borrowing rules to AGENTS.md (core frozen, new features in new modules + tests).

**Feature roadmap borrowed from it (in suggested order)**
| Feature | Borrow from | Goes into |
|---|---|---|
| Stop / target levels on each signal | trader-exit/exit.py | lab/exits.py + live chart lines |
| Position size from max $ loss | trader-budget/size.py | lab/sizing.py |
| Risk gate (daily loss cap, max trades) | trader-risk/check.py | lab/risk.py |
| Alerts on new signals | trader-alerts/alerts.py | live/alerts.py (sound/Telegram) |
| Paper trading via Alpaca | trader-broker/ticket.py | live/broker.py (paper only, confirm each order) |
| News + earnings panel | trader-news, trader-analyst | live app side panel |
| Scanner using OUR indicators | trader-scanner/scan.py | lab/scanner.py |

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
| sats | yes | yes (MU 3m, bar-for-bar) | scores ±few pts (volume source) |
| adaptive_macd | no | – | |
| quant_velocity_hybrid_pro | no | – | |
