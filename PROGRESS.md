# PROGRESS — handoff log

Newest entry on top. Every assistant adds an entry before stopping.

---

## PRE-REGISTRATION 2026-11-09 (evening CT, before any run) — Quant Velocity alone, 3m (Claude, at Joyeb's request)
Script: research/qv_standalone.py. Faithful port of pine/quant_velocity_quality.pine state machine (identical to the copy he sent) on 3m bars, SPY QQQ IWM MU AMD,
entries on bars 09:42-15:22, fill next 1-min open, flat 15:55, never overnight. Not checked bar-for-bar against TradingView.
Versions: `ticks` (as written: 18 / 2.5 ticks) and `atr X` (velocity in 3m ATRs: entry X, exit X*2.5/18), X in 0.1 0.2 0.3 0.4.
DEV 2019-2023 picks X once: highest mean stock bps after 2 bps round trip among versions with n >= 500. `ticks` is reported but cannot be picked.
HOLDOUT 2024-01-01 .. 2026-11-03, run ONCE for `atr X` (primary) and `ticks` (secondary) with real option prints (lab/optreal.py, data from Feb 2024).
PASS (primary) = ALL of: n >= 100; stock mean after 2 bps > 0; real-print option net USD/trade > 0; real-print option net > 0 in >= 3 of 5 symbols.
CAVEAT: Quant Velocity 2024-2026 was already seen once (5m, his own backtester, evaluation only), and it is only one more rule on a holdout used many times. A pass would only justify adding it to the forward ledger.
DEV RESULT (recorded before the holdout run; research/qv_standalone_dev_trades.csv.gz): stock bps after 2 bps, n: atr 0.1 -1.60 (22,932); atr 0.2 -1.75 (18,281); atr 0.3 -1.57 (11,581); atr 0.4 -0.65 (6,069); ticks -1.96 (3,258). Modelled options -3.86 to -6.41 USD/trade. **Picked by the rule: atr 0.4** (every version is negative after costs in DEV, so the holdout is expected to FAIL).
HOLDOUT RESULT (run once, research/qv_standalone_holdout_trades.csv, 7,722 of 7,910 trades priced with real prints): **FAIL.**
atr 0.4: n=3,341, stock -0.01 bps gross / -2.01 after cost, real option gross -4.96, net -15.28 USD/trade (model -13.71); net > 0 in 0/5 symbols.
ticks (secondary): n=4,569, stock +0.02 / -1.98 bps, real option gross -4.57, net -22.28 (model -23.76).
MU is the worst: atr 0.4 gross -20.26 / net -43.99; ticks gross -11.27 / net -54.33 (avg premium 1,394 USD). SPY/QQQ/IWM gross is about zero (+0.9 to -2.1).
Quant Velocity alone has no stock edge on 3m (0.0 bps) and loses on options. Holdout now USED for it. (The final 'stock by symbol' table crashed after everything was saved; fixed.)

## PRE-REGISTRATION 2026-11-09 14:56 CT — FORWARD LEDGER (Claude; written before the first forward session)
Joyeb wants stock + options + news automation for the SATS + SuperSmoother chart (pine/sats_supersmoother.pine
v1.12.0-ss4, identical to the copy he sent). Decision: measure first, on new days, with real option prices;
no orders. This is the "forward data from 2026-11-04 on = fully clean" test from the exposure log.

**What runs:** `python research/forward_ledger.py` after the close (catches up missed days). It appends every trade
of three frozen rules to `research/forward_ledger.csv` (append-only; stored rows are never rewritten).
Rules live in `lab/forward.py` (sha256 430fc89173289a4b3d422f7315f2d934f0dc410175370977def678b23739eb12) and are
copies of the research scripts; `research/forward_parity.py` shows they reproduce the saved 2024+ trades exactly
(scalp 17,687 / day_start 1,622 / open_cont 119 trades, every R and model option value identical, 5/5 symbols).
- `scalp`: SATS flip kept by SuperSmoother 12/26 (turn on the flip bar or 1 before), flip bars 09:42-15:22,
  exit C (1 ATR stop, 30 min, out by 15:55). = ss_window.py '1 bar before or same'.
- `day_start`: carried SATS trend + first of the first 2 candles whose body and SuperSmoother slope agree,
  exit on SATS flip else 15:55. = open_color.py 'up to 2 candles' + 'SS slope agrees' + exit SATS.
- `open_cont`: |gap| >= 2% + carried SATS trend + first 3m close beyond the 09:30 candle by 10:30,
  stop = that candle's other extreme, hold to 15:55. = opening_continuation.py 'CONT gap>=2%' exit TD.
Symbols SPY QQQ IWM MU AMD. Entry = next 1-min open. SATS state rebuilt each run from the fixed date 2026-08-03.
Forward period starts **2026-11-10** (first session after this entry; 11-04..11-09 were seen on the live chart).

**Options = real prints, not the model** (`lab/optreal.py`, sha256 0df62e424e4b64f29df464a971af2d4f4042161e036f3dcd8e91ff1422121da8):
ATM listed contract, 0DTE for SPY/QQQ/IWM, the week's last expiry for MU/AMD (same choice as the research), price =
Alpaca 1-min option trade bars at the entry minute (open) and exit minute (close / open / vwap by exit type),
a print up to 3 min away accepted, otherwise the trade is reported as unpriced. Alpaca has no historical bid/ask,
so the spread is still the lab's model: 'net' = real prints minus half_spread() per side; 'gross' = prints only.

**Checkpoint and pass rule (read ONCE, at the 60th forward session, about early Feb 2027):** per arm, 5 symbols pooled,
- STOCK PASS = n >= 30 AND mean stock result after 2 bps round trip > 0 AND that is > 0 in at least half of the
  symbols that have >= 5 trades.
- OPTION PASS = STOCK PASS AND real-print option net USD/trade > 0 on >= 30 priced trades.
The script prints running numbers before then; they are labelled 'not a verdict'. No rule, symbol, cost or
checkpoint change after today. Stock result is judged in **basis points of the entry price**, not R.
Why bps: on the already-reported 2024+ trades the 'price edge' is small in money terms. scalp +0.7 bps/trade,
day_start +1.0 bps/trade (MU -3.3), open_cont +14.3 bps/trade (AMD +18.9, MU +6.6; n=119). R is in 3m-ATR units
and weights quiet days more, so +0.11 R is about 1 bp. Expected: scalp and day_start FAIL the stock rule,
open_cont may pass it but will have only ~10 trades by the checkpoint (then n >= 30 fails and it keeps running).

**Also planned, DESCRIPTIVE only (holdout already used for these rules):** `python research/forward_ledger.py backfill`
prices the same 1,741 day_start + open_cont 2024+ trades with real option prints, to answer the open question
'is the option loss real or a model artefact' (model said -6.15 and -39.56 USD/trade). Result goes below.
New exposure: real option prices 2024-02 -> 2026-11-03 for those trades' contracts (first look at any real option data).

Not done / next: news context per trade (Alpaca news API has timestamps); a real-time paper runner with broker-side
bracket orders (needs Joyeb's decision: his PC must be on in market hours, and the AGENTS rule 'explicit user
confirmation per order' would have to become 'owner enable switch'); showing the ledger on the website.
Tests: tests/test_forward.py (6 new: arm rules, no look-ahead, option print selection, contract choice, fake client).

**BACKFILL RESULT 2026-11-09 (descriptive, research/forward_backfill_trades.csv; real option prints, 1,683 of 1,741 trades priced):**
USD per contract per trade. 'gross' = prints only, zero spread; 'net' = prints minus the lab's modelled half-spread per side.
day_start: gross -3.62, net -14.18 (model said -6.20; n=1568). open_cont: gross -21.35, net -47.96 (model -53.78; n=115).
MU is the worst symbol: day_start gross -31.15, open_cont gross -109.15 (n=51). Positive gross: QQQ day_start +8.83, AMD day_start +3.08,
AMD open_cont +36.98 (n=52), QQQ/SPY open_cont (n=5, n=3, too few). The option loss is real, not a model artefact: it is there before any spread cost.
Caveat: net probably overstates MU/AMD spread cost (one live MU ATM weekly quote 2026-11-09 close: 0.27% of premium per side vs 1.5% assumed), so the truth lies between gross and net.


## 2026-11-03 — Codex (SATS Lab chart comparison)
- Added sats_lab as a separate selectable experimental chart indicator. Purple
  is the best pooled-dev input setting (ATR21, band2.25, effATR on, charFlip on,
  2-close confirmation, no score gate); gray is original SATS. Markers are dated
  at confirmation, restricted to completed same-session candles. No claim of
  profitability or new Pine parity; original SATS remains selectable.
- Added readable dropdown label and on-chart settings/results note. Reused the
  existing SATS module; preserved pre-existing noise-area/RVOL changes. No trade
  execution, new backtest or local holdout inspection in this chart step.
- Baseline 28 tests; final 31 tests passed, including research-setting marker
  equivalence, source line equivalence, prefix causality and future/open-bar
  suppression. Current additional tests/work from the other assistant preserved.
- User explicitly declined restarting the current port8600 server. It remains
  running unchanged. The updated app is visible in the built-in browser at
  http://localhost:8603/?sym=MU&tf=3m&ind=sats_lab (separate preview, PID46120).
  Browser verified both lines, LAB BUY/SELL markers and experimental label.
  Temporary startup attempts for ports8601/8602 did not produce listeners;
  their process cleanup is pending permission. Do not stop the user's 8600 app.
- Data exposure: rendered the existing Yahoo MU 3m live-chart window and RVOL;
  already exposed recent period, no 2024+ local Alpaca files inspected.
- Commit/push of this chart work and prior input study remains pending explicit
  approval. The port8600 server will need an approved restart to load sats_lab.



## 2026-11-03 — Codex (pasted SATS input audit + 96-setting dev search)
- Attachment SHA256 matches original pine/sats_v1.12.0.pine exactly. Read its
  signal, scoring, band, risk and calibration logic. research/SATS_INPUT_MAP.md
  explains 75 inputs and which affect actual signals versus display/outcomes.
  Source unchanged. Auto 3m overrides Custom values with Scalping; score does
  not gate original confirmedBuy/Sell. Original score's momentum direction is
  counter to the new signal; experimental minimum score must be evaluated.
- Bounded factorial, NOT all possible inputs: Custom ATR {10,21}, base band
  {1.5,2.25,3}, efficiency ATR {on,off}, character flip {on,off}: 24 engines,
  crossed with confirmation {1,2} and score minimum {0,40}: 96 combinations.
  Extra confirmation and minimum score are experimental gates. Source close,
  TQI weights/curve and other engine defaults stay fixed; original pivot SL,
  TP thirds, Dynamic TP and auto-calibration were not swept. Trade scoring:
  fixed raw 3m ATR stop 1x, target 1.5x, max 30m; stocks 6 bps round trip.
- Local 2019-2023 SPY QQQ IWM MU AMD only. All 96 pooled development means
  negative; even best hindsight c16_confirm2_score0: -5.658 bps over 49,619
  trades. That means ATR21/base2.25/effATR on/charFlip on/2-close confirmation/
  no score threshold, not a recommended profitable setting. Best per-symbol
  configuration also negative on each of the five symbols.
- Expanding prior-years-only selection, equal ticker weight with >=50 training
  trades/ticker. Selected keys: 2020 c21_confirm1_score40;
  2021 c13_confirm1_score40; 2022 c23_confirm2_score40;
  2023 c16_confirm2_score0. Exact-time stock grid scorer: selected -5.991 bps,
  original -5.983. Revalidated selected/original/random with lab/scalp.py
  (allows next available same-day minute if exact bar missing):
  selected 12,923 trades, -6.064 stock bps, 61.263% nonpositive trades,
  modeled option -$5.216/contract; original 57,693, -6.005 bps,
  61.531% nonpositive, modeled option -$5.796. Three random_3m seeds:
  -6.228/-5.712/-6.016 stock bps, options -$5.769/-$5.714/-$5.821.
  Random frequency is fixed 4/day, not exactly matched to selected activity.
  Differences between grid and final scorer reflect missing-minute fill policy;
  neither supports profitability. Options remain model estimates (weekly +
  1.5% half-spread for MU/AMD, 0DTE for ETFs). No candidate or holdout selected.
- Artifacts: research/sats_input_grid.py, sats_input_evaluate.py,
  sats_input_grid.json, per-symbol sats_input_grid/comparison CSVs,
  sats_input_walkforward.csv and selection JSON. No raw data uploaded.
  Exposure: already-seen 2019-2023 reused; reader stops at 2024 timestamp before
  parsing future OHLCV. No new 2024+ outcome inspection. Current exposure rules
  must also account for Claude's separate noise-area holdout above.
- Validation: baseline/final 28 tests passed. Synthetic three-trade path agrees
  with existing simulator; prefix causality checked at grid corners for signal,
  score and both confirmation delays. Pine parity claim unchanged (no new port).
  Existing uncommitted noise-area/live-chart work was preserved.
- Next: explain the input roles and failed search to Joyeb. Further exit or TQI
  studies need separately bounded tests; do not ship these as an improved chart
  signal. Commit/push awaits explicit user approval under toolbox posting rule.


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

## 2026-11-03 - Joyeb's pattern: SATS signals land on Adaptive MACD slope turns (research/macd_slope_sats.py)
Data: 3m, SPY/QQQ/IWM/MU/AMD, DEV 2019-2023 only (no holdout touched). MACD settings from his TV screenshot (inflection 0.065).
- Pattern is REAL: 47% of SATS flips are on the same bar as a same-direction MACD slope zero cross (random bars: 10%); 70% within 1 bar (random 29%).
- The slope cross comes on the same bar or 1 bar BEFORE SATS (median lead 0 bars) -> both measure the same price turn, no useful lead.
- No edge: hit rate (1.5 ATR before 1 ATR, 30 min): SATS with slope cross in last bar 34.5%, without 33.1%, slope-cross entries alone 34.6%, random 34.2%. Break-even ~40%.
- Chart: new indicator 'sats_macd' (SATS + Adaptive MACD lower pane, yellow slope-turn dots). Server/front-end now support LINE_PANES, LINE_TYPES (histogram) and osc_markers().
- 2026-11-03 later: 'sats_macd' now DROPS SATS signals without a same-direction MACD slope zero cross on that bar or the 2 before (keeps ~74%; MU 2023: 3144 of 4232). DEV test of this exact rule (k=2): kept 34.4% hit vs dropped 32.8%, random 34.2% -> no real edge. Slope cross drawn as thin yellow line (new 'vline' line type).
- 2026-11-04: Joyeb chose SAME-BAR only (SLOPE_LOOKBACK=0) for 'sats_macd'. DEV 2019-2023 (research/macd_slope_samebar.py): keeps 47% of SATS signals, kept hit 34.5% vs dropped 33.5%, random 34.2%, break-even ~40% -> cleaner chart, still no edge.
- 2026-11-04: 'bad vs weak slope' test (research/macd_slope_strength.py, DEV only, 40,734 same-bar-kept SATS signals): split by turn sharpness (curve), depth below/above zero, prior slope speed, MACD-signal gap, RSI-divergence flag. Every group 33.7-35.6% hit (avg 34.5%, random 34.2%, break-even ~40%). Best combo 34.9%. No slope-strength filter gets close to break-even.
- 2026-11-04: Ehlers/audio-style filters as the SATS same-bar filter (research/ehlers_filters.py, DEV): EMA MACD kept 34.5% hit, SuperSmoother 12/26 35.0% (best, keeps 26%), Butterworth-2 34.8%, Butterworth-3 33.4%, SS 6/13 34.0%, bandpass 20 34.6%, bandpass 10 34.3%, SS(10) price 34.2%. Turns alone 33.9-34.6%. Lower-lag filters do not lead SATS usefully (median lead 0 to -1 bar). New indicator 'sats_ehlers' (default SuperSmoother 12/26), sats_macd unchanged.
- 2026-11-04: same filters with lookback 0/1/2 bars (research/ehlers_filters_lookback.py, DEV): every filter x lookback 33.2-35.0% hit (all SATS 34.0%, random 34.2%, break-even ~40%). Best remains SuperSmoother 12/26 same bar 35.0%. Longer lookback keeps more signals and never raises hit.
- 2026-11-04: do slope filters drop BIG trades? (research/filter_big_trades.py, DEV; BIG = 3 ATR before 1 ATR stop in 30 min, 9.6% of SATS signals). Every rule keeps big trades at ~the same rate as all signals and losers (e.g. SuperSmoother same bar keeps 25.7% of signals, 26.8% of big trades, 25.3% of losers; EMA MACD slope-agrees 86.2% / 87.3% / 86.1%). Filters are not selective -> they cut winners and losers alike.
- 2026-11-04: WIN SIZE test (research/exit_styles.py, DEV, 1-min execution): 4 filters x 7 exits (tgt1.5/30m, tgt3/60m, hold30/60m, trail 1 ATR, BE+trail1.5, opposite SATS flip). Underlying expectancy is ~0 in every cell (-0.003 to +0.044 R/trade; best SuperSmoother same bar + hold 30m). Letting winners run raises avg win (to +2.5R) but cuts win% so exp R stays ~0. Options lose in every cell (-5.2 to -6.6 USD/contract/trade, PF 0.42-0.59): spread + theta + IV premium. Avg best move within 30 min after a SATS flip = 1.51 ATR.
- 2026-11-04: audio filter-slope grid (research/slope_designs.py, DEV): low-pass 6/12/18/24 dB/oct x cutoff 6/10/20, MACD at 1-4 poles, roofing, high/low-Q bandpass as SATS same-bar filter. exp R (hold 30m) -0.046..+0.036 (all SATS +0.010); options -5.4..-7.5 USD/trade in every design. Steeper slopes keep fewer signals and do slightly WORSE. sats_ehlers now takes URL settings (&p=kind:lp,poles:4,period:20).
- 2026-11-04: SuperSmoother same bar + volume/velocity (research/ss_volume.py, DEV): SS alone 22,252 trades hit 35.0% opt -5.18; +volume 8,894 hit 35.3% opt -5.44; +velocity 84 trades hit 46.4% opt -1.04; +volume+velocity 78 trades hit 47.4% opt +0.25 (2/5 years, 1/5 symbols positive) -> too few trades (~3/symbol/year) to trust; noise-level. sats_ehlers gained optional &p=use_volume:1 / use_velocity:1 (default off).

## PRE-REGISTRATION 2026-11-04 09:10 CT - SATS + SuperSmoother same bar + volume + eased velocity (before ANY 2024+ look)
Script: research/ss_vv.py holdout (run ONCE). Holdout = 2024-01-01 .. end of local Alpaca data. Symbols SPY QQQ IWM MU AMD, 3m SATS flips, decision 09:45-15:25, entry next 1-min open.
PRIMARY rule (Joyeb's choice): keep SATS flip only if SuperSmoother 12/26 slope turns same way on that bar AND 3m volume > 20-bar avg AND EMA-9 velocity > 0.15 ATR in signal direction.
SECONDARY (descriptive only): same with velocity > 0.30 ATR.
Exit: 1 ATR stop, hold 30 min, hard exit 15:55. Options: SPY/QQQ/IWM 0DTE ATM, MU/AMD weekly ATM, lab cost model.
PASS (primary) = ALL of: n >= 100; option USD/trade > 0; exp R (hold 30m) > 0; option USD/trade > 0 in >= 3 of 5 symbols.
DEV result already known (2019-2023): primary n=1257, hit 36.6%, exp R +0.065, option -3.79 USD/trade, 0/5 years positive -> expected to FAIL.
RESULT (holdout 2024-01..2026-10, run once, research/ss_vv_holdout.csv): PRIMARY velocity>0.15 FAILS - n=595, hit 36.8%, exp R +0.036, option -8.17 USD/trade, 1/5 symbols positive.
Secondary velocity>0.30 (descriptive): n=46, hit 47.8%, exp R +0.098, option +11.47 USD/trade, 3/5 symbols (DEV was n=78, +0.25). Too few trades (124 total over 7.8 years x 5 symbols) - NOT a pass; watch only. Holdout for this rule family is now USED.
New indicator 'sats_ss_vv' (DISPLAY 'SATS + SuperSmoother + volume + velocity', vel 0.15 default, grey dots = skipped).
- 2026-11-04: Joyeb asked to drop velocity: 'sats_ss_vv' is now SATS + SuperSmoother same bar + volume > 20-bar avg (DISPLAY 'SATS + SuperSmoother + volume'). Known numbers (ss_vv.py, 'SS + volume'): DEV n=8894 hit 35.3% opt -5.44; holdout n=4956 hit 35.2% opt -10.89.
- 2026-11-04: SuperSmoother turn window around SATS flip (research/ss_window.py, DEV; turns after the flip = delayed entry): same bar 35.0% hit / +0.044R / -5.18 USD; 1 before 34.8%/-5.38; 1 after 34.8%/-5.37 (45% late); 1 either side 34.7%/-5.46; 2 before 34.6%; 2 after 34.7%; 2 either side 34.5%/-5.57. By offset: -2 33.4%, -1 34.3%, 0 35.0%, +1 34.6%, +2 33.2%. Same bar stays best; widening adds weaker trades.
- 2026-11-04: SATS + SuperSmoother + Adaptive MACD all same bar (research/ss_macd_combo.py, DEV): BOTH n=12138 (14%) hit 35.2% expR(hold30) +0.045 opt -5.08; SS only 35.0%/-5.18; MACD only 34.6%/-5.47; either 34.6%/-5.43; all SATS 34.0%/-5.80. No year or symbol positive on options. New indicator 'sats_ss_macd'.

## PRE-REGISTRATION 2026-11-04 12:05 CT - SuperSmoother 'same bar OR 1 bar before' (indicator sats_ehlers_b1)
Script: research/ss_window.py holdout (run ONCE). Holdout 2024-01-01 .. end of local Alpaca data, SPY QQQ IWM MU AMD, 3m SATS flips 09:45-15:25.
Rule tested: '1 bar before or same' (SuperSmoother 12/26 same-direction slope turn on the SATS bar or the bar before), entry next 1-min open.
Compared against 'same bar (current)' in the same run. Exit C = 1 ATR stop, hold 30 min; options = lab cost model.
Question 1 (is it profitable?): PASS only if option USD/trade > 0 AND exp R (hold 30m) > 0. DEV: -5.38 USD, +0.035 R -> expected FAIL.
Question 2 (does adding 1 bar before cost us?): 'costs almost nothing' holds if holdout hit and exp R of '1 bar before or same' are within 1.0 pt / 0.02 R of 'same bar'. DEV: 34.8% vs 35.0%, +0.035 vs +0.044 R.
RESULT (holdout, run once, research/ss_window_holdout.csv): Q1 FAIL - '1 bar before or same' n=17687 hit 33.7% exp R +0.018, option -11.33 USD/trade (not profitable). Q2 CONFIRMED - same bar n=12315 hit 33.7% exp R +0.019 opt -11.13; adding 1 bar before keeps 44% more signals at the same hit rate (0.0 pt) and exp R (-0.001). Turns AFTER the flip are worse in holdout (offset +1: 33.1%, -0.012 R). New indicator 'sats_ehlers_b1' (DISPLAY 'SATS + SuperSmoother (same bar or 1 before)'); sats_ehlers default unchanged (before=0).
- 2026-11-04: volume-flow confirmation (research/volume_flow.py, DEV, 10 rules): best = SATS + SS b1 + VW-MACD turn (same bar or 1 before): n=9321 (10.8%), hit 35.9%, exp R hold30 +0.057, option -4.80 USD/trade, better than all-SATS in 5/5 symbols. OBV/A-D/CMF/Force add ~nothing (34.9-35.2%). Best-of-10 -> expect some luck. New indicator 'sats_ss_vwmacd'.

## PRE-REGISTRATION 2026-11-04 12:30 CT - SATS + SuperSmoother + volume-weighted MACD (indicator sats_ss_vwmacd)
Script: research/volume_flow.py holdout (run ONCE). Holdout 2024-01-01 .. end of local Alpaca data, SPY QQQ IWM MU AMD, 3m SATS flips 09:45-15:25.
Rule: keep SATS flip only if SuperSmoother 12/26 turns same way on the SATS bar or 1 before AND VW-MACD (VWMA12-VWMA26) turns same way on the SATS bar or 1 before.
Exit C = 1 ATR stop, hold 30 min; entry next 1-min open; options = lab cost model.
Q1 (profitable?): PASS only if option USD/trade > 0 AND exp R (hold 30m) > 0. DEV: -4.80 USD, +0.057 R -> expected FAIL.
Q2 (does volume add something real?): CONFIRMED if, vs 'SATS + SS (same or 1 before)' in the same holdout run, hit is >= 0.5 pt higher AND exp R (hold 30m) is higher AND option USD/trade is better in >= 4 of 5 symbols vs all SATS. DEV: +1.1 pt, +0.022 R, 5/5.
Note: picked as best of 10 rules on DEV -> some luck expected.
RESULT (holdout, run once, research/volume_flow_holdout.csv): Q1 FAIL - SATS+SS b1+VW-MACD n=5128 hit 34.4% exp R +0.014 option -12.86 USD/trade. Q2 NOT CONFIRMED - vs SS b1 (33.7%, +0.018 R, -11.33): hit +0.7 pt (ok) but exp R lower and option worse; better than all-SATS in only 3/5 symbols. Volume-flow lines (OBV, A/D, CMF, Force) add nothing out of sample either. DEV edge was mostly best-of-10 luck.
- 2026-11-04: higher-timeframe volume flow as filter for 3m SATS+SS b1 (research/volume_htf.py, DEV; last COMPLETED 15m/30m/1h/4h/1d bar): 15 rules (VW-MACD rising, CMF>0, OBV>EMA20) all 34.0-35.2% hit, exp R +0.017..+0.046, options -5.18..-6.01 (SS b1 alone 34.8%, +0.035, -5.38). Best 15m VW-MACD rising 35.2% / -5.21 -> noise-level. Holdout NOT used (nothing worth confirming).
- 2026-11-04: pine/sats_supersmoother.pine (SATS v1.12.0 + SuperSmoother b1 filter + scalp exit + oscillator pane, one script, force_overlay) VERIFIED vs local sats_ehlers_b1 (research/verify_pine_parity.py, bar-by-bar Pine re-implementation): SuperSmoother values identical (max diff 0), turn bars identical, kept SATS signals identical on MU 2023 / SPY 2021 / QQQ 2024 / AMD 2019 (window OFF = default). Pine scalp engine DEV: 31,994 trades, win 36.6%, avg +0.028 R (research +0.035 R with 1-min entry). Not compiled in TradingView by Claude.
- 2026-11-04: trade only WITH the bigger trend (research/trend_align.py, DEV; completed 15m/30m/1h SATS trend, 15m+1h, VWAP side): no help. All SATS 34.0% / -5.80; with-15m 34.1% / -5.77; with-1h 33.7% / -6.04; 15m AND 1h 33.6% / -6.23 (WORSE); VWAP side 34.4% / -5.53. On top of SS b1: 33.5-34.8% vs SS b1 alone 34.8%. Counter-trend signals do as well as with-trend ones. Holdout NOT used.
- 2026-11-04: 200 EMA Filtered Parabolic SAR (protected TV script, rebuilt from description: SAR flip + EMA200 side + ADX>20; lab/indicators/psar_ema200.py; research/psar_research.py DEV): standalone 17,094 trades, own exit (SAR flip back) win 40.0% exp R -0.008 opt -6.83; with our exit C exp R +0.031 opt -5.32; ADX>25 +0.046 / -4.95. As SATS filter (EMA200+ADX) +0.015 / -5.63; SS b1 + EMA200+ADX +0.036 / -5.37 (= SS b1 alone). No symbol positive on options. Holdout NOT used. Added 'dots' line type for SAR on the live chart.
- 2026-11-05 FIX (sats_ehlers / sats_ehlers_b1): a SATS flip dropped by the SuperSmoother filter used to vanish, leaving the chart on a stale LONG/SHORT (MU 2026-11-05: chart said LONG from 11-04 15:48 BUY through a -13% gap-down crash; SATS had flipped SELL 15:54, dropped). Now: dropped flip = grey dot, and if it is against the current kept position the signal goes FLAT. Kept-signal logic unchanged (Pine parity unaffected). Test added; 45 pass.

## PRE-REGISTRATION 2026-11-05 11:15 CT - Opening continuation (gap + carried SATS trend + first-candle break)
Script: research/opening_continuation.py holdout (run ONCE). Holdout 2024-01-01 .. end of local data, SPY QQQ IWM MU AMD, one trade/symbol/day.
PRIMARY: 'CONT gap>=2%' + exit TD: |gap| >= 2%, gap direction == SATS trend on the last bar before the open == direction of the first 3m close beyond the 09:30 candle (09:33-10:30); entry next 1-min open; stop = first candle's other extreme; hold to 15:55.
PASS (primary) = ALL of: n >= 30; exp R > +0.10; exp R > 0 in >= 2 of 3 holdout years (2024, 2025, 2026).
Options are SECONDARY (reported, not required): DEV option +3.09 USD/trade but only because of 3 trades (-5.37 without them).
SECONDARY (descriptive): 'CONT gap>=2%' exit C; 'CONT gap>=1%' exit C; ORB control.
DEV (2019-2023): primary n=113, win 41.6%, exp R +0.501 (4/5 years > 0), option +3.09.
RESULT (holdout, run once, research/opening_continuation_holdout.csv): PRIMARY PASSES ON THE UNDERLYING - n=119, win 40.3%, exp R +0.282 (2024 +0.299, 2025 +0.391, 2026 +0.165: 3/3 years > 0). Options as modeled FAIL: -39.56 USD/trade (MU weekly -146; AMD +31.9), and positive only via 3 trades. Exit C version fails (-0.165 R) -> the edge needs the trend-day hold, not a 30-min scalp. gap>=1% TD +0.347 R (secondary). First result in this project that holds out of sample on price; option structure still unsolved.
- 2026-11-05: start BUY/SELL at the open? (research/open_line.py; entry 09:33, one per day). (1) FRESH line = first-candle direction vs (2) CONT = carried SATS direction. DEV exp R: FRESH TD +0.147 / SATS-exit +0.118; CONT TD +0.197 / +0.116. Holdout (descriptive): FRESH +0.095 / +0.023; CONT +0.050 / +0.068; CONT+gap agrees +0.106 / +0.104. Roughly equal, all small, options lose everywhere (-1 to -29 USD). Waiting for the first-candle break with gap >= 2% (opening_continuation.py) is clearly better (+0.28..+0.50 R).
- 2026-11-05: opening continuation layer added to sats_ehlers (param open_cont, open_gap=0.02), ON in sats_ehlers_b1: 09:30 label (carried SATS trend + gap), first-candle high/low dashed lines, OPEN signal/stop/15:55 exit, active OPEN trade overrides the position banner. Live check MU: 11-05 09:30 'carried SHORT gap -5.4%', OPEN SELL 09:36 (first candle 760.72/746.45); 11-03 OPEN BUY 09:33 -> OPEN STOP 11:21. 47 tests pass.

## PRE-REGISTRATION 2026-11-05 - First-candle body + carried SATS + SuperSmoother slope (Joyeb's opening rule)
Script: research/open_color.py holdout (run ONCE). Holdout 2024-01-01 .. end of local data, SPY QQQ IWM MU AMD, one trade/symbol/day.
PRIMARY: wait '1st candle only' + 'SS slope agrees' + exit SATS: SATS trend carried from the last bar before 09:30 (s); first 3m candle body in direction s (red for SHORT, green for LONG) AND SuperSmoother 12/26 slope sign == s on that candle; entry next 1-min open after 09:33; exit when the 3m SATS trend flips against the trade, else 15:55.
PASS = ALL of: exp R > +0.10; option USD/trade > 0; exp R > 0 in >= 2 of 3 holdout years.
CAVEAT: holdout already seen descriptively for related opening rules (opening_continuation primary, open_line 'CONT' = carried direction at 09:33 without body/SS condition: +0.068 R SATS exit). This exact rule not evaluated on 2024+.
DEV: n=2049, win 41.6%, exp R +0.213, option +0.21 USD/trade, 5/5 years, 5/5 symbols. No-SS version: +0.183 R, -0.47 USD.
RESULT (holdout, run once): PRIMARY FAILS on options - n=1160, win 40.9%, exp R +0.137 (> +0.10 ok), 2/3 years R>0 (ok), option -4.62 USD/trade (FAIL). Price edge holds and SuperSmoother slope helps in both periods (no-SS +0.081 R holdout, +0.183 DEV). Waiting longer than the 1st candle dilutes it. SS turn version: fewer trades, mixed.
- 2026-11-05: 'fresh start each day' added to sats_ehlers (day_start, day_start_max=2, day_start_ss=1), ON in sats_ehlers_b1 (opening-break layer OFF): SATS trend carried from yesterday + first of the first 2 candles whose body agrees + SuperSmoother slope agrees -> 'SELL day'/'BUY day' label, sets the position until SATS flips. Research = open_color.py 'up to 2 candles + SS slope' (DEV +0.161 R, holdout +0.110 R; options -0.79 / -6.15). MU live: 11-05 SELL day 09:33, 11-03 BUY day 09:30. 49 tests pass.
- 2026-11-05: Quant Velocity (pine/quant_velocity_quality.pine, saved) as 3rd filter on SATS+SS b1 (research/qv_combo.py, DEV): only 25 trades in 5y, exp R -0.25 (C) / -1.03 (QV exit); variants -0.23..-0.30. Fails - SATS flips at the turn, QV needs momentum already explosive. Chop filters on SATS+SS b1 (research/chop_filter.py, DEV, exit C): baseline +0.035 R; skip if >=1 flip in 30m +0.026, >=2 flips +0.026, CHOP>61.8 +0.031, ER<0.3 +0.023, combo +0.021. Signals IN chop did +0.052 (better). No chop filter helps.
- 2026-11-05: pine/sats_supersmoother.pine -> v1.12.0-ss4: fresh start each day (BUY day / SELL day, first 2 candles + SS slope, regular-hours chart), FLAT + close SATS trade on a filtered opposite flip, triangle labels with text, grey arrows for skipped. Verified: kept signals identical to local (verify_pine_parity), day-start signals identical (research/verify_day_start.py: MU 2023 115/115, SPY 2021 117/117, AMD 2025 115/115). Not compiled in TradingView by Claude.

## 2026-11-10 SS slope acceleration / late entry (DEV 2019-2023, no holdout used)
Trigger: MU 11-10 09:39 SATS BUY at the low became a grey dot; the SS turn came 1 bar later (09:42), and price ran 706 -> 742.
- research/ss_accel.py: "slowing" (SS slope's acceleration pointing the flip's way) is true for 93% of SATS flips, so it filters nothing (34.0% hit, -0.004R). b1 OR slowing = same. b1 alone 34.8%, +0.016R.
- Flips dropped by b1 whose turn came the NEXT bar showed 39.8% / +0.145R, but that peeks 1 bar ahead.
- research/ss_late.py (fair version: wait for the turn, enter 1 bar late): 34.3% hit, +0.003R (no edge; 2021 negative). Waiting 2 bars: 32.9%, -0.036R.
  Flips with no turn by t+2: 27.8% hit, -0.166R. That group is where the b1 filter earns its value.
- Verdict: keep b1 unchanged. The MU 11-10 miss is the cost of the filter, not a fixable pattern.
- Also fixed: live/feed.py now calls Yahoo's chart API directly (yfinance 1.7/1.8 returned empty data after ~25 s).

## 2026-11-10 Ehlers lower-lag filters as the SATS slope filter (DEV 2019-2023, no holdout)
Added lab/filters.py: ultimate_smoother (TASC 2024-04), voss (2019-08), reflex (2020-02). research/ehlers_lowlag.py.
Hit / avgR (1.5 ATR target, 1 ATR stop, 10 bars) for the b1 window (turn on t or t-1):
- SuperSmoother 12/26 (current) 34.8% +0.016 | US 12/26 34.2% +0.001 | US 20/40 34.6% +0.008 | US(20) price 34.2% +0.003
- Voss 20/3 cross 34.8% +0.005 | Voss slope 34.2% -0.004 | Voss 10/2 34.3% -0.001 | Reflex 20 34.4% +0.002 | Reflex 10 33.8% -0.009
- The flips each one keeps that the SS drops are all negative (-0.008 to -0.024R).
Verdict: the SuperSmoother stays. Faster filters turn earlier, but they add false turns that cost more than the rescued trades.

## 2026-11-10 Options structure test, main view b1 trades (DEV 2019-2023; holdout not run because every structure lost on DEV)
research/options_structure.py. Same 31,953 trades, exit 1 ATR stop or 30 min (price avgR +0.035). $/trade per contract or per 100 shares:
ATM same-day -5.39 | ITM 1 strike -5.22 | ITM 1% same-day -4.87 | ATM weekly -4.90 | ITM 1% weekly -5.21 | ATM next week -5.48 | ITM 1% next week -6.42 | 100 shares -1.59 (SPY -0.17, MU -3.54).
Verdict: no instrument fixes it. The edge is about 0.035 x a 3m ATR (a few cents/share), smaller than spread + decay.
The only ideas left are ones with bigger moves per trade (day-start held to the SATS flip, opening continuation held to 15:55).

## 2026-11-10 Bigger-move signals by instrument (research/bigmove_structure.py), DEV 2019-2023
Day start (exit at SATS flip / 15:55; median hold 12 min): 2814 trades, +0.161R. ATM same-day -0.70, ITM1% same-day -0.72, ITM1% weekly -1.33, 100 shares +0.99 (SPY +3.39, QQQ +5.50, MU -4.34).
Open continuation (gap>=2%, stop at the first candle's other side, hold to 15:55; median 340 min): 145 trades, +0.555R.
  ATM same-day +10.67, ITM1% same-day +14.27, ATM weekly +7.78, ITM1% weekly +9.87, ITM1% next week +7.08, 100 shares +21.89. MU negative in every structure.

### PRE-REGISTRATION (written before running the holdout, 2026-11-10 ~10:55 CT)
Run once: python research/bigmove_structure.py holdout (2024-01-01 onward, SPY QQQ IWM MU AMD, unchanged code).
Pass for open continuation = ITM 1% same-day $/trade > 0 AND 100 shares $/trade > 0.
Pass for day start = 100 shares $/trade > 0.
Note: this signal's holdout was already used once (price passed +0.28R; ATM 0DTE lost -$39 with older code). A pass here is weaker evidence than a first look.
### HOLDOUT RESULT (run once, 2024-01-01 onward): FAIL for both
Day start: 1622 trades, +0.110R. 100 shares -4.76 (SPY +6.22, QQQ +15.15, MU -42.39); options -6 to -17. FAIL.
Open continuation: 144 trades, +0.292R. ITM1% same-day -45.31, 100 shares -33.58 (SPY +190, QQQ +155, AMD +87, IWM -28, MU -187). FAIL.
SPY/QQQ were positive in both, but picking them now is hindsight. They could only be confirmed on NEW data (paper trading from 2026-11-11 on), never on this holdout.

## 2026-11-11 sats_ehlers_b1 on 5-minute candles (research/ss_window_5m.py = ss_window.py with 5m bars; exits unchanged: 1 ATR(5m) stop, 30 min, options as before)
PRE-REGISTRATION (before running either period): b1 rule = SS 12/26 turn on the SATS bar or 1 bar before, 5m bars, signals 09:45-15:20.
The 5m holdout (2024+) is run once together with DEV, with no tuning. A "pass" means b1 exp R C > all-SATS control on BOTH periods. The options $/trade is reported as is.
RESULT (both periods, run once): FAIL on 5m.
- DEV: b1 18,404 trades, hit 25.0% (1.5x a 5m ATR within 30 min is harder, so not comparable to 3m's 34%), exp R C +0.017 vs all-SATS +0.004; options -5.86.
- Holdout: b1 10,015 trades, exp R C -0.009 vs all-SATS -0.007 (the filter adds nothing); options -15.01.
- On 3m the same rule gave DEV +0.035 / holdout +0.018 (options -5.38 / -11.33). Verdict: stay on 3m; 5m is weaker on every measure.
