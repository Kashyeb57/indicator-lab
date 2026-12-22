# PROGRESS — handoff log

Newest entry on top. Every assistant adds an entry before stopping.

---

## 2026-12-17 Paper bot entry on the 5m two-colour triangle (research/bot_5m_twin.py)
Joyeb: enter only on the 5m two-colour SATS-SS triangle (SuperSmoother + Ultimate Smoother both kept), options from
8:30 CT, everything else unchanged (3m exits, 30 min, cutoffs, take profit $150 SPY / $300 MU), 1 contract; split by
signal-candle volume vs its 20-candle mean. Real prints 2024-02 -> 2026-12-15, market fills: SPY today -$8,626 (3,554
trades, -$2 avg, PF 0.87) vs 5m two-colour -$4,648 (1,016, -$5, PF 0.78); above-avg vol -$5/trade, below -$4. MU today
-$75,204 (-$23 avg, PF 0.55) vs 5m two-colour -$30,080 (-$32, PF 0.50); above -$34, below -$30. Fewer trades, worse per
trade, worse even at mid (SPY +$3,102 -> -$1,295). No year positive. Volume split: no real difference. Not adopted.
2026-12-18 same entries with 5m exits (1 ATR of the 5m candle on 5m closes, 5m SATS against; 30 min, cutoffs, TP
unchanged): worse again. SPY -$6,877 (1,017 trades, -$7 avg, PF 0.73, mid -$3,521); MU -$32,988 (-$35, PF 0.51). Win rate
up to 34-35% but most trades now end at the 30-min cap; volume split still no difference. Stock 1 share also worse.

## 2026-12-15 afternoon CT - Claude Code (SATS-SS INDICATOR's own trades on options, not the bot's rule)
Joyeb: test SATS-SS itself, not the bot's buy/sell. `research/sats_ss_indicator.py` trades sats_ehlers_b1's own
signals (his TradingView SATS-SS was ported from it): BUY / BUY day -> 2 ATM calls, SELL / SELL day -> 2 ATM puts,
held until the opposite signal (reverse), FLAT (grey flip against) or 15:55 NY; no bot filter, stop, 30 min or window.
Self-check: every entry's side = the indicator's signal() position at that bar. Results research/sats_ss_indicator.txt.
- Feb 2024 -> Dec 15 2026 midday, market fills: MU 4,151 trades -$207,195 (-$29,872 at mid; 2024 -21.6k, 2025 -23.2k,
  2026 -162.3k as MU options got ~5x pricier); SPY 4,523 trades -$19,582 (+$10,270 at mid). Win rate 27-28%, median
  hold 18 min, ~6 trades a day per symbol. Exits: FLAT -$153k (MU), opposite -$89k, end of day +$35k.
- Stock move per trade slightly positive (MU +0.022 R, SPY +0.045 R): the options lose it to spread and decay.
- research/sats_options_page.py now charts these trades (last year: MU 1,560 trades -$164,918, SPY 1,605).

## 2026-12-15 afternoon CT - Claude Code (SATS-SS trades page: one options-only chart, last year)
Joyeb: drop the stock chart; one chart of only the option prices we held, calls and puts together, each marked CALL or
PUT, all expiries, last year. research/sats_options_page.py now writes one trades.json (each trade's contract 1m bars
from buy to exit); the page strings them trade after trade with BUY (green CALL / purple PUT, strike, expiry, paid) and
EXIT ($ after est. spread) marks, a day jump list with expiries, and hover details.
- 2025-12-15 -> 2026-12-15 midday, market fills (est. spread): MU 1,223 trades -$108,168 (-$4,678 at mid; calls
  -$53,786, puts -$54,382); SPY 1,285 trades -$9,979 (-$984 at mid).

## 2026-12-15 midday CT - Claude Code (local chart of every SATS-SS option trade, with expiry)
Joyeb asked to see every trade of the main SATS-SS rule on charts, with each day's expiry. `python
research/sats_options_page.py [start]` writes data/sats_page/ (git-ignored) from research/sats_options_page.html:
MU and SPY, per trade day: 3m candles, SATS line, kept BUY/SELL and skipped flips, every option bought with strike,
EXPIRY and price, the sell with $, the contract's 1-minute chart, and a table. Rule = bot_filters "base" (paperbot).
Today's trades included (data refreshed to ~11:45 CT); open ones are priced at the last print.
- bot_filters.py: contract() split out of price() (same behaviour). lab/optreal.py _day_bars: today's request ends
  16 min ago (the free plan returns 403 for OPRA data newer than 15 min).
- Sep 14 - Dec 15 midday: MU 325 trades -$32,074 after est. spread (-$12,072 at mid); MU today 5 trades -$2,470.
Serve: python -m http.server 8611 --directory data/sats_page (site repo .claude/launch.json "sats-option-trades").

## 2026-12-15 CT - Claude Code (local chart of the MU option buys)
Joyeb asked to see the option buys on a localhost chart. `python research/psar_options_page.py` writes
data/psar_page/ (git-ignored, ~36 MB, 712 files) from research/psar_options_page.html: per trade day, MU candles
(5m or 3m) with EMA 7 / EMA 200 / SAR and the indicator's marks, every BUY CALL / BUY PUT and SELL with $ after the
spread model, and the bought contract's own 1-minute chart. Own-exits version, Feb 2024 on, Chicago time.
Serve: python -m http.server 8610 --directory data/psar_page (site repo .claude/launch.json "mu-option-buys").

## 2026-12-15 CT - Claude Code (PSAR+EMA+MACD Trend, Micron options only)
Joyeb: "test on micron not spy". `python research/psar_macd_trend.py mu` -> research/psar_macd_trend_mu.txt: MU
trades from the same rule, real prints 2024-02 -> 2026-12, P&L at half spreads of 0 / 0.5 / 1 / 1.5% of the option
price each side, and the break-even spread.
- 3m (A, B, C) lose even at the mid (A -$12,970): no spread level makes them work.
- 5m A own exits: +$8,090 at mid, -$921 at 0.5%, -$12,550 at the 1.5% model; breaks even at 0.45% (~$0.03 on the
  average $6.53 option). By year at mid: 2024 -2,494, 2025 +560, 2026 +10,024 (all from 2026). Max drawdown -$29,471.
- By days to expiry and calls/puts the sign flips between 3m and 5m: noise, not a rule to pick.
- Read: no MU options version works. The MU STOCK move was positive every year (3m A R .126/.106/.046), so the
  options (decay, IV, spread) eat it. Untested: MU shares in dollars; real MU bid/ask in market hours.

## 2026-12-15 CT - Claude Code (PSAR+EMA+MACD Trend scored on OPTION prices, Feb 2024 - Dec 2026)
Joyeb: score the long period on option prices, not the stock move (the option often loses when the stock is right).
`python research/psar_macd_trend.py long` -> research/psar_macd_trend_long.txt. Same rule and versions as the entry
below, real Alpaca prints from 2024-02-01 (their first month), 2 contracts, market = modelled half spread each side.
- 5m A own exits SPY: 607 trades, +$15,182 market (+$19,188 mid), PF 1.27, every year positive (+2,340 / +5,140 / +7,702).
- 3m A own exits SPY: +$7,156 (+1,199 / +7,513 / -1,556). B and C on SPY: about flat or losing.
- MU loses at market fills in every version and almost every year (3m A -$38,805; 5m A -$12,550 but +$8,090 at mid,
  so MU depends on the spread model, which is unchecked against real quotes).
- Stock moved the right way but the option still lost: 18-38% of trades (about 1 in 4), Joyeb's point measured.
- Caveats: 6 versions x 2 symbols, the best one picked; 3-5% of trades unpriced (no print within 3 min) and dropped;
  spread is a model (Alpaca has no historical bid/ask). Candidate for a forward paper test: SPY only, 5m, own exits.

## 2026-12-15 early CT - Claude Code (Joyeb's PSAR+EMA+MACD Trend indicator as an options rule)
Joyeb sent screenshots of his TradingView "PSAR+EMA+MACD Trend" settings and asked to test it.
`research/psar_macd_trend.py` uses the site port (tvStudies.mjs psarTrend + 1m strict exit filter, his settings);
parity check: Python and the JS port give the same 225 marks on MU 3m Sep-Dec 2026. Bot's options window and contract
rule, 2 contracts, real prints. Exits fixed before the run: A the indicator's own Exit mark | opposite entry | cutoff;
B A + bot 1 ATR close stop + 30 min; C any SAR flip. Results in research/psar_macd_trend.txt.
- Options Sep 14-Dec 14, market fills: 3m A -$6,247 (SPY +$2,807, MU -$9,054); 3m B -$7,165; 3m C +$474;
  5m A +$4,478 (SPY +$6,825, MU -$2,348); 5m B +$14,467 (MU +$11,982); 5m C +$6,688.
- Stock R 2024-2026 (move / ATR14 of that candle): 3m A SPY +0.193 (yrs +.277 +.270 +.020), MU +0.096
  (+.126 +.106 +.046); 5m A SPY +0.285 (+.264 +.093 +.512), MU +0.093 (-.086 +.177 +.216). B and C weak or negative
  (5m B MU -0.064, so its +$12k MU options result is the period, not the rule).
- Read: the indicator's own exits (A) are the first rule in these tests with positive 3-year R for both symbols;
  SPY options also made money on 3m and 5m; MU options lost on A again. Losses in A come from the opposite-entry
  exit (3m -$21,414) and A has no stop. A holds longer (median 66 / 120 min), so its R is not comparable in size to
  the SATS bot's. ~20 versions tested across sessions; 2024+ partly seen. Candidate only. No bot change.

## 2026-12-14 evening CT - Claude Code (paper bot options: three ideas tested separately)
Joyeb asked after the Dec 14 options day (13 trades, +$612; calls on a down day and the 11:00-12:30 CT chop lost).
`research/bot_filters.py` copies paperbot's options rule (signal, 09:35-15:20 NY window, one trade per symbol,
close-only 1 ATR stop / SATS-against / 30 min / cutoff) and checks itself: Dec 14 SPY replay = 7 of the bot's 8 trades
(the 8th differs because the bot reads IEX bars, this uses SIP). Options from real Alpaca prints, 2 contracts, bot's
contract choice. Results in research/bot_filters.txt. Ideas were fixed before the run.
- Base, 2026-09-14 -> 12-14: 661 trades, -$32,951 with the lab's spread model (-$11,154 print-to-print). MU -$29,603,
  SPY -$3,349. Every month negative for both. By exit: stop -$54k, flip -$18k, time +$39k.
- 1a VWAP trend: SPY to about $0, MU worse per trade. Mixed.
- 1b 15m SATS trend: -$5,163 (spread model) / +$3,636 (prints), 275 trades. Best of the three. BUT the 2024-2026
  stock-only check (R per trade, no option prices) shows no better edge (SPY +0.040 vs +0.036, MU +0.017 vs +0.041):
  most of the gain is from trading less.
- 2a 15-min cool-down after a loss: no change per trade. 2b skip after 2+ flips in 30 min: -$12,493 / +$3,950;
  the 2024-2026 R check shows no change (as research/chop_filter.py found on 2019-2023).
- 3 limit at mid: cannot be tested (no historical quotes). Dec 14's 13 real paper fills were within noise of the
  minute's print (SPY about $0, MU about -$22 a trade), so the spread model may overstate cost.
- 4 (Joyeb 2026-12-15) extra exit: a 3m CLOSE on the wrong side of the 7 EMA. Options Sep-Dec: -$30,829 (spread model)
  / -$9,030 (prints) vs base -$32,951 / -$11,154; SPY -$1,425 vs -$3,349, MU unchanged (-$29,404); win rate 29% -> 23%,
  worst day -$4,751 -> -$3,188. 2024-2026 stock R per trade falls: SPY +0.036 -> +0.026, MU +0.041 -> +0.023 (it cuts
  trades that would have become 30-minute winners: time exits 178 -> 88). With the 15m trend filter: options about the
  same as the filter alone (-$4,993), stock R about 0 (+0.008 / +0.001). Verdict: smaller daily swings, no better edge.
- 5 (Joyeb 2026-12-15) VWAP close exit (3m close on the wrong side of the session VWAP). Options Sep-Dec: -$33,588 vs
  base -$32,951 (SPY -$603 vs -$3,349, MU -$32,985 vs -$29,603). 2024-2026 stock R: SPY +0.034 (same), MU +0.007
  (from +0.041). With the VWAP entry filter: options -$18,036 (SPY +$64, MU -$18,101); stock R SPY +0.077
  (2024 +0.001 / 2025 +0.137 / 2026 +0.096), MU +0.037. Best SPY number so far, but 2024 flat and about 9 variants
  have now been tried, so it needs forward data before anyone trusts it. MU: every VWAP version is worse.
- 6 (Joyeb 2026-12-15) 5-minute candles instead of 3 (signal, ATR stop, exits all on 5m; research/bot_filters.py tf5 ->
  bot_filters_5m.txt). Options Sep-Dec: A same rules -$17,753 (SPY -$5,027, MU -$12,726); B hold 50 min -$15,287;
  C + VWAP entry/exit -$4,335 (+$3,848 at prints). BUT 2024-2026 stock R is NEGATIVE for every 5m version
  (A SPY -0.034 / MU -0.015; C -0.027 / -0.018; most years below 0) where 3m is +0.036 / +0.041. The 3-month option
  gain is fewer trades plus this period, not a better signal. Do not switch the bot to 5m on this evidence.
Verdict: none of the three is a proven fix; the stock signal is about +0.04 R before costs and options lose it.
DATA EXPOSURE: SPY/MU 1m 2024-01 -> 2026-12 seen for this rule (evaluation only); SPY/MU option prints Sep-Dec 2026.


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

## 2026-12-11 Main filter + SATS-US together (research/ss_us_combo.py)
PRE-REGISTRATION (before running either period): rules BOTH (SS b1 and US b1) and EITHER (SS b1 or US b1), 3m, same exit/options as ss_window.py.
A rule "helps" only if its avg R (exp R C) beats SS b1 on BOTH DEV and holdout. Holdout is run once, with no tuning.
RESULT (run once each):
- DEV avg R: SS b1 +0.035 (31,953) | US b1 +0.021 | BOTH +0.040 (14,899) | EITHER +0.024 | US-only extras +0.012.
- Holdout avg R: SS b1 +0.018 (17,687, opt -11.33) | US b1 -0.007 | BOTH +0.019 (8,381, opt -12.79) | EITHER -0.001 | US-only extras -0.021.
- EITHER: FAIL. The trades only US keeps lose on 2024+.
- BOTH: passes the letter of the rule (+0.040 vs +0.035; +0.019 vs +0.018), but the holdout gap is a tie (0.001R), it has half the trades, and options are worse (-12.79 vs -11.33). Not a real improvement; keep SS b1 as the main view.

## 2026-12-11 Replay: Joyeb's month if he had traded the chart (research/replay_month.py)
Data: data/alpaca/MU_1m_recent.csv.gz (new, from research/alpaca_recent.py, 2026-09-01..2026-12-11; the main MU file is untouched).
sats_ehlers_b1 signal() on MU 3m, Nov 12 - Dec 11. Entry on each position change, exit on the next change / FLAT / 15:55. 1 ATM option, BS model.
- 118 trades in 21 days, 26 winners. Same-day expiry: -6,756 (avg win +483, avg loss -210). This-Friday expiry: -7,839.
- A $250 stop didn't help (-6,241 / -8,122): the losses were already small; the problem is the number of small whipsaws.
- Price only (100 shares, before costs): +2,840. Big wins: Dec 9 call +4,039, Nov 19 put +1,440, Dec 1 call +1,275.
- His actual month (Robinhood, 152 MU trades): -193 (91 wins / 23 losses, avg win +122, avg loss -491).

## 2026-12-11 Main view vs REAL option prices, MU, Nov 12 - Dec 11 (research/options_chart_test.py)
Contract each day = call and put with the strike nearest MU's 09:30 open. Same-day expiry where listed (26 of 42 pairs); otherwise the nearest expiry.
Prices are real Alpaca 1-min trade prints; the spread is modelled (no historical quotes).
- A) sats_ehlers_b1 run on the OPTION's own 3m chart, long only: 78 trades, 23 wins, net +5,306 (gross +8,836).
  Calls +4,364, puts +942. One trade (Dec 9 call 21.35 -> 70.90, +4,815) is 91% of it. Without the top 3 trades: about -2,571.
- B) MU-chart signals, real prints: 97 trades, 18 wins, net -2,226 (gross +1,625); calls +702, puts -2,928.
  The BS model had said -6,756, so it was too pessimistic. Known quirks: 3 entries after 15:54 (about -472) should be dropped,
  and contracts are fixed at the open strike, so later trades can use far out-of-the-money contracts.
- His real month: -193. One month is far too small to judge; A deserves a pre-registered test on 2024+ option data (Alpaca has data from Feb 2024).

## 2026-12-11 Quant Velocity (Joyeb's Pine, defaults) on the option charts, Test A style (research/qv_options_A.py)
Same 42 contracts and real prints. Long only: buy on QV BUY, sell on QV EXIT or 15:55. 9 contracts skipped (fewer than 220 3m bars for the 200 EMA).
- 31 trades, 8 wins, net -4,940 (gross -2,615). Calls 13 trades -2,413; puts 18 trades -2,527. Avg win +591, avg loss -420. Without the best 3: -8,185.
- It missed Dec 9 (the +4,815 SATS-A trade). The 200 EMA on an option chart reaches back ~1.5 days into a different price level (decay/moneyness), so the trend filter fits option charts poorly.
- Compare SATS main view on option charts (A): 78 trades, net +5,306. Verdict: QV on option charts is much worse.

## 2026-12-11 SS + US where the US turn comes on the same candle as the SS turn or 1 before it (research/ss_us_lead.py)
PRE-REGISTRATION (before running): rule = SS b1 keeps the flip AND the US turned the same way on the SS-turn candle or 1 candle before it.
It "helps" only if avg R beats SS b1 on BOTH DEV and holdout. Holdout run once, no tuning.
RESULT: FAIL. DEV +0.040 (18,011) vs SS b1 +0.035; holdout +0.016 (10,066, opt -13.28) vs SS b1 +0.018 (opt -11.33).
The trades it removes (SS kept, US not leading) did better on the holdout (+0.020, opt -8.75). Keep SS b1.

## 2026-12-12 Skip signals whose own candle is already big (research/ss_bigbar.py)
Idea from MU Dec 11 SELL 23: the 3m signal candle had already fallen $11, so the signal came after the move.
PRE-REGISTRATION (before running): rule = SS b1, but skip the signal when its candle range (high-low) > 1.5 x ATR.
It "helps" only if avg R beats SS b1 on BOTH DEV and holdout. 1.0 and 2.0 ATR are shown for information only, not chosen from these results.
RESULT: FAIL, and the opposite of the idea. Rule (skip > 1.5 ATR): DEV +0.035 (26,131) = SS b1 +0.035; holdout +0.010 (opt -12.70) vs +0.018 (opt -11.33).
The SKIPPED big-candle signals were the better ones: DEV 35.4% hit, +0.035R, opt -4.69; holdout 36.4% hit, +0.056R, opt -4.65 (SS b1 average -11.33).
Big signal candles tend to continue (momentum), not reverse. MU Dec 11 was the exception, not the rule.
POST-HOC (seen on the holdout, so NOT confirmed): "only big-candle signals" looks better. It can only be checked on new data from 2026-12-14 onward.
Info-only 1.0 ATR cut: DEV +0.053 / holdout +0.042 avg R, options no better. Also post-hoc, not a result.

## 2026-12-12 MU gamma exposure at the Dec 11 09:57 drop (research/gex_dec11.py)
Alpaca OI dated 2026-12-10 (= positioning at Dec 11 open). IV per expiry from ATM call prints at ~09:55. Naive dealer convention (long calls, short puts).
- GEX at 732.6: +$205M per 1% move (0DTE alone +$183M). Positive from 700 to 763, with no gamma flip.
- Positive gamma means dealer hedging dampens moves and favours snap-backs, which fits the fast reversal.
- Strike levels: 720 had 12,875 OI (0DTE 3,204 calls / 1,503 puts), the biggest 0DTE OI below price; the low was 719.56.
  730 (0DTE 4,285 calls) was where price returned within minutes. 750 was the biggest 0DTE call strike (6,284); MU reached the 750s later that morning.
- Caveats: dealer side is assumed; OI is from the prior close (intraday 0DTE flow unknown); this explains the backdrop, not the trigger.
Idea: each day's 0DTE contracts keep their pre-expiry OI, so a daily MU GEX history (2024+) can be built and SATS signals split by GEX regime.

## 2026-12-12 SATS signals by MU gamma regime (research/gex_regime.py)
Data: MU contracts expiring on each day (0DTE; mostly Fridays before late 2026) with Alpaca pre-expiry open interest, Feb 2024 - Dec 11 2026.
Gamma at the 09:30 open: Black-Scholes, IV = lab realized_iv model, naive dealer sign (calls +, puts -).
ratio = (call gamma $ - put gamma $) / (call + put).
PRE-REGISTRATION (before running): signals = sats_ehlers_b1 kept flips on MU 3m on expiry days; outcome = exp R C (1 ATR stop / 30 min) + options model, as ss_window.py.
DEV = 2024-02-01..2025-12-31, HOLDOUT = 2026-01-01..2026-12-11 (run once).
Hypothesis: LOW-gamma days (ratio below the DEV median) beat HIGH-gamma days.
Pass = on both DEV and holdout, LOW avg R > HIGH avg R and LOW avg R > all expiry-day signals. Sign of net GEX is reported for information.
RESULT: FAIL. 192 expiry days (DEV 100, HOLDOUT 92); DEV median ratio +0.233; 29% of days had negative net GEX.
- DEV: LOW -0.038R (245) vs HIGH -0.013R (245); options LOW -7.21 vs HIGH -11.21.
- HOLDOUT: LOW +0.024R (266) vs HIGH +0.045R (166); options LOW -44.59 vs HIGH -63.56.
- Info, net GEX sign: DEV negative -0.287R vs positive +0.076R; HOLDOUT negative +0.046R vs positive +0.026R. The direction flipped, so no stable effect.
- LOW gamma lost less on options in both periods, but that was not the pre-registered measure. It's an idea to check on new data only.
- Limits: 0DTE-only OI (weekly expiries), naive dealer sign, IV from the realized-vol model, small samples.

## 2026-12-12 Skip signals stretched far from VWAP (research/ss_vwap.py)
Idea from Dec 11: the put was bought about 3 VWAP bands below the day's fair price, right before a snap back.
PRE-REGISTRATION (before running): rule = SS b1, but skip a SELL when the signal-bar close is below VWAP - 2 sd, and skip a BUY above VWAP + 2 sd
(session VWAP and volume-weighted sd on 3m bars). It "helps" only if avg R beats SS b1 on BOTH DEV and holdout. The 1-band versions are information only.
RESULT: FAIL. Rule: DEV +0.036 (30,537) vs SS b1 +0.035; holdout +0.016 (16,978, opt -11.58) vs +0.018 (opt -11.33).
Stretched signals are rare (about 4%) and were NOT bad: DEV +0.001R / opt -4.81; holdout 36.7% hit, +0.066R, opt -5.21 (MU +0.254R).
Same lesson as the big-candle test: extreme moves continue more often than they snap back. Dec 11 was the exception.
Chart: sats_ehlers_b1 now shows session VWAP + 1/2 sd bands (purple; DEFAULTS vwap=1; base default 0; &p=vwap:0 hides them). Tests: 61 passed.

## 2026-12-12 SSRN research programme (14 papers found; 7 testable with our data). Test 1: market intraday momentum (research/intraday_momentum.py)
Papers: Baltussen, Da, Lammers, Martens (JFE 2021); Gao, Han, Li, Zhou (JFE 2018).
PRE-REGISTRATION (before running): SPY, QQQ, IWM 1-min. ROD = previous close -> 15:30 close. Trade 15:30 close -> 15:59 close in the sign of ROD.
Primary measure = avg return per trade in bps; shares cost 1 cent/share each side.
Pass = net-of-cost average > 0 on BOTH DEV (2019-2023) and HOLDOUT (2024+, run once), pooled over the 3 ETFs.
Gao's first-half-hour version (prev close -> 10:00 predicts the last 30 min) is reported for information.
RESULT Test 1: FAIL. ROD momentum DEV +1.30 bps net (t=+1.94, hit 51.4%) but HOLDOUT -3.09 bps (t=-5.82, hit 46.6%): it REVERSED in 2024+.
This fits Adams et al. / Dim-Eraker-Vilkov (0DTE dealer long gamma -> less momentum, more reversal). "Fade the day into the close" is post-hoc and needs new data.

## 2026-12-12 Test 2: opening-range reversal (Ladia 2026) (research/opening_reversal.py)
PRE-REGISTRATION (before running): SPY, QQQ, IWM. OR return = 09:30 open -> 09:59 close. Trade 09:59 close -> 10:59 close AGAINST the sign of the OR return.
Shares, 1 cent/share each side. DEV = 2022-05-16..2023-12-29 (0DTE era), HOLDOUT = 2024+ (run once). Pass = net avg > 0 in both.
2019-2021 (before 0DTE) is shown as a placebo, and 10:00 -> close as information.
RESULT Test 2: FAIL. Fading the first 30 min lost money in every period (placebo -3.00, DEV -2.00, holdout -0.89 bps net, hold 1h).
The opening move tends to CONTINUE on ETFs. Ladia's Dow-futures reversal does not replicate here.
Pattern so far (info): early-session moves continue, but the late session (15:30-16:00) reverses since 2023/24.

## 2026-12-12 Test 3: gamma walls / expiry pinning on MU (Cenobar & Fazeli; Chopra) (research/pin_walls.py)
PRE-REGISTRATION (before running): MU expiry days with cached pre-expiry OI (data/options/oi).
Wall = the strike with the largest total OI (calls+puts) within +/-5% of the 13:00 price.
Placebo = the mirror strike at the same distance on the other side of the 13:00 price (nearest listed strike).
Pin score = |close - placebo| - |close - wall|. Pass = mean pin score > 0 AND share of days closer to the wall > 50%, on BOTH DEV (2024-2025) and HOLDOUT (2026).
RESULT Test 3: FAIL. DEV: 91 days, pin score +$0.30 (t=+1.22), closer to wall 56.0%. HOLDOUT: 90 days, -$1.61 (t=-0.80), 44.4%.
No reliable pinning to the biggest OI strike on MU expiry days. This matches Cenobar & Fazeli and Ahmed ("walls" are not a directional edge).
Dec 11's 720 bounce was one day, not a pattern.
Remaining testable papers: #2/#3 SPY 0DTE gamma regime (needs SPY OI history fetched), #8 gamma -> next-30-min volatility (SPY).

## 2026-12-12 Tests 4-5: SPY 0DTE gamma (Dim-Eraker-Vilkov; Adams et al.; Ardia & Vaudescal) (research/spy_gamma.py)
Data: SPY contracts expiring each day (0DTE), Alpaca pre-expiry OI, strikes within +/-5% of the open, Feb 2024 - Dec 11 2026.
Net GEX at each half-hour mark t (10:00..15:30): Black-Scholes gamma with S_t, minutes to 16:00, IV = lab realized_iv model; calls +, puts - (naive dealer sign).
DEV = 2024-02-01..2025-12-31, HOLDOUT = 2026 (run once).
PRE-REGISTRATION Test 4 (direction): r_prev = return over the 30 min before t, r_next = the 30 min after t. Shares cost 1 cent/share each side.
  Pass = in NEGATIVE-GEX observations "follow r_prev" nets > 0 AND in POSITIVE-GEX observations "fade r_prev" nets > 0, on BOTH periods.
PRE-REGISTRATION Test 5 (volatility): within each half-hour slot, Spearman correlation between net GEX at t and realized variance of the next 30 min (sum of squared 1-min returns).
  Pass = the slot-average correlation < 0 on BOTH periods.
RESULTS Tests 4-5 (713 SPY days, 7,843 half-hour observations; 40% with negative net GEX):
- Test 4 (direction): FAIL. DEV: neg-GEX follow -0.60 bps, pos-GEX fade -0.45 bps. HOLDOUT: -0.71 / -0.43 bps. Gamma does not tell direction.
- Test 5 (volatility): PASS. Slot-average Spearman(GEX, next-30-min RV) DEV -0.413, HOLDOUT -0.442; all 11 slots negative in both.
  Top-GEX-tercile RV is only 25-31% of the bottom tercile.
  Robustness (after the fact): with day-clustered rank regression controlling for previous-30-min RV and IV, and with fixed-IV (15%) gamma,
  the GEX coefficient stays -0.095..-0.152 (t about -10) in both periods.
  So high positive dealer gamma means a much calmer next 30 minutes. This replicates Ardia & Vaudescal and matches Ahmed (vol yes, direction no).
NEXT (pre-register first): SATS b1 option trades on SPY split by GEX at signal time. Idea: buy options only when gamma is low or negative (moves big enough to beat costs).

## 2026-12-13 Test 6: SATS b1 SPY signals split by dealer gamma at signal time (research/sats_by_gamma.py)
Signals: sats_ehlers_b1 kept flips on SPY 3m (09:42-15:22), Feb 2024 - Dec 11 2026. Exit: 1 ATR stop or 30 min. Options: ATM 0DTE, BS model (IV 1.15x realized) + costs, as ss_window.py.
GEX at the decision minute (signal-bar close): 0DTE OI (data/options/oi/SPY_*.json), S = that close, minutes to 16:00, same method as spy_gamma.py.
Gamma percentile = its rank among the DEV-period half-hour observations of the same time slot (research/spy_gamma_obs.csv).
LOW = percentile <= 1/3, HIGH = > 2/3.
PRE-REGISTRATION (before running): DEV = 2024-02..2025-12, HOLDOUT = 2026 (run once).
Pass = option $/trade of LOW > ALL signals AND LOW > HIGH, in BOTH periods. Avg R and "net GEX < 0" are reported for information.
RESULT Test 6: PASSES THE LETTER of the rule, but weak in the holdout.
- DEV (2,352 signals): ALL -2.81 $/trade; LOW +1.65; MID -3.92; HIGH -6.58. Day-block bootstrap LOW-HIGH +8.23 (90% CI 1.12..17.1).
- HOLDOUT (1,240): ALL -7.27; LOW -6.01; MID -8.83; HIGH -7.90. LOW-HIGH +1.88 (90% CI -3.8..7.7, not significant); LOW itself -6.01 (CI -10.4..-1.4, still losing).
- Avg R was not better in LOW (DEV +0.040 vs ALL +0.049; HOLDOUT +0.037 vs +0.043). The gain is only on the option side (bigger moves pay for decay).
Verdict: low gamma helps option buyers in the right direction, but in 2026 it does not turn SATS option trades profitable. Not a stand-alone edge; a useful "when not to buy options" input.

## 2026-12-13 Step 1: Test 6 re-priced with REAL SPY 0DTE option prints (research/real_prints_gamma.py)
Same 3,592 trades (research/sats_by_gamma.csv now has entry/exit minute, strike, exit kind). Contract = SPY 0DTE at the model's ATM strike.
Entry = print at the entry minute (open, or the nearest print within 3 min); exit = close print for time exits, VWAP print for stop exits (lab.optreal.price_at).
Cost = lab.forward.half_spread each side (no historical quotes exist).
PRE-REGISTRATION (before running): same rule as Test 6 on real-print net $/trade: LOW > ALL and LOW > HIGH in BOTH periods (DEV 2024-25, HOLDOUT 2026).
Also reported: LOW mean with a day-block bootstrap 90% CI, and model vs real on the same trades.
RESULT Step 1 (real prints, 3,579 of 3,592 trades priced): FAIL in the holdout.
- DEV: ALL +0.31 $/trade; LOW +3.13; MID +0.15; HIGH -2.67 (LOW-HIGH CI -0.5..12.9).
- HOLDOUT 2026: ALL -1.87; LOW -2.38; MID -2.09; HIGH -0.97. LOW is worse than ALL and HIGH, so the gamma split does not hold.
- Big finding: the BS model was too pessimistic by about $3-7/trade. On REAL prints, SATS b1 SPY 0DTE options are near break-even (+0.31 DEV, -1.87 2026) after the modelled spread.
Step 2 DONE: live SPY gamma badge on the localhost chart (live/gamma.py + /api/bars for SPY + index.html badge next to RVOL).
Reference = 2024-25 half-hour observations per slot (10:00..15:00). It's information only, not a signal.

## 2026-12-13 Step 3: FORWARD TEST (new data only, from 2026-12-14). research/forward_ideas.py -> research/forward_ideas.csv
Pre-registered now, before the data exists. Each idea is judged only on days from 2026-12-14 on. Review after 60 trading days (about mid-March 2027).
Pass = net mean > 0 with t > 1.5.
  F1 "fade the close": SPY/QQQ/IWM, ROD = prev close -> 15:29 close; trade 15:29 -> 15:59 AGAINST the ROD sign; shares, 1 cent/side.
  F2 "follow the morning": SPY/QQQ/IWM, OR = 09:30 open -> 09:59 close; trade 09:59 -> 10:59 WITH the OR sign; shares, 1 cent/side.
  F3 "big-candle signals": sats_ehlers_b1 kept signals on SPY QQQ IWM MU AMD whose signal candle range > 1.5 x ATR; exit 1 ATR stop / 30 min; avg R.

## 2026-12-13 MU focus (Joyeb: "do MU not SPY"). Step 1-MU: MU main-view signals with REAL option prints (research/mu_real_prints.py)
Signals: sats_ehlers_b1 kept flips on MU 3m, 09:42-15:22, Feb 2024 - Dec 11 2026. Exit: 1 ATR stop or 30 min.
Contract: lab.optreal.choose = ATM strike, the week's last expiry (same-day on expiry days). Prints via price_at; half_spread each side. The BS weekly model is shown for comparison.
PRE-REGISTRATION (before running): "tradable on real prices" = net $/trade > 0 in BOTH DEV 2024-25 and HOLDOUT 2026.
Information only: expiry-day (0DTE) vs other days; bootstrap 90% CI.
RESULT Step 1-MU (3,236 of 3,567 signals priced): FAIL.
DEV 2024-25: -$6.32/trade (90% CI -7.56 to -4.99), model -9.21, n=2078, win 27.7%.
HOLDOUT 2026: -$42.61/trade (CI -56.08 to -29.57), model -67.02, n=1158 (bigger $ because MU price and premiums are much higher in 2026).
Info only: 2026 expiry-day (0DTE) +13.88 on n=226, but DEV 0DTE was -5.24. That is not a pass, and should not be traded without a new pre-registered test.
Underlying avg R is ~0 in both periods, so the signal itself has no edge; real prints only lose less than the BS model.

## 2026-12-13 Step 2-MU: does MU's own options gamma predict MU's next-30-min volatility? (research/mu_gamma.py)
Data: MU 1m bars; MU days with a SAME-DAY expiry and >=10 contracts with OI (cache data/options/oi/MU_*.json): DEV 2024-25 = 100 days, HOLDOUT 2026 = 92 days.
Other days are excluded: the OI stored for a later expiry is its pre-expiry OI = future information.
Measure (same as SPY Test 5): naive dealer GEX = sum(+calls/-puts) gamma*OI*100*S^2*0.01, BS gamma with realized IV, at 10:00..15:30 every 30 min. Target = realized variance of the next 30 one-minute returns.
PRE-REGISTRATION (before running). PASS only if ALL hold in BOTH DEV and HOLDOUT:
 (a) the slot-average Spearman(GEX, next-30-min RV) <= -0.10;
 (b) >= 9 of 12 slots are negative;
 (c) within-slot ranks, rank(RV_next) ~ rank(GEX) + rank(RV_prev) + rank(IV), SE clustered by day: GEX coef < 0 with t <= -2. (This is pre-registered here; for SPY it was only a robustness check.)
Info only: the fixed-15%-IV GEX version; the tercile RV ratio.
RESULT Step 2-MU: PASS (all three parts, both periods). 189 expiry days, 2,079 observations. The 15:30 slot has no full next 30 min, so it is 11 slots, not 12; all 11 negative in both periods.
DEV: Spearman -0.248; GEX coef -0.082 (t=-3.17) after RV_prev and IV. HOLDOUT 2026: Spearman -0.296; GEX coef -0.115 (t=-4.44).
High-gamma expiry days: the next 30 min moves about half as much (top/bottom tercile RV ratio 0.49 / 0.52).
Caveats: expiry days only (mostly Fridays); this predicts the SIZE of moves, not their direction. Past volatility (t~15) is still the main predictor; gamma adds a smaller, real piece.

## 2026-12-13 Step 3-MU: MU main-view signals split by gamma at entry, REAL option prints (research/mu_gamma_split.py)
Days: MU same-day-expiry days in the OI cache (as Step 2-MU). Signals, contract, exit and costs: as Step 1-MU (b1 kept flips 09:42-15:22, exit C, lab.optreal.choose = the same-day expiry ATM contract, half_spread each side).
Gamma at entry: naive dealer GEX from that day's expiring contracts at the entry minute (realized IV). LOW = GEX < 0, HIGH = GEX >= 0 (sign, because the $ size scales with MU's price, which rose ~10x).
PRE-REGISTRATION (before running). PASS only if in BOTH DEV 2024-25 and HOLDOUT 2026:
 (a) LOW-gamma net real $/trade > 0, AND
 (b) LOW-gamma $/trade > HIGH-gamma $/trade.
Info: underlying avg R and win rate per group; bootstrap 90% CI by day.
RESULT Step 3-MU: FAIL. (b) holds (LOW loses less than HIGH in both periods), but (a) fails (LOW is still negative in both).
DEV: LOW -$3.17 (n=151, CI -8.32 to +1.98) vs HIGH -$6.27 (n=307). HOLDOUT 2026: LOW -$13.60 (n=164, CI -65 to +40) vs HIGH -$35.63 (n=253).
The stock move is not better on low-gamma days (avg R -0.16 DEV, -0.06 2026). Low gamma makes moves bigger in BOTH directions, not more in the signal's direction.
Note: this run covers all 92 expiry days in 2026 (417 trades, net negative). It does not confirm Step 1-MU's info-only "+13.88 expiry-day" subset (226 trades, flagged by the contract's expiry date).

## 2026-12-13 Live chart: MU gamma badge (information only)
live/gamma.py now has gamma(sym, df1m) for SPY and MU (spy_gamma kept as a wrapper; old file saved as live/gamma_spy_only_backup.py). MU percentile vs 2026 same-slot observations (research/mu_gamma_obs.csv), because $ gamma scales with price. On days with no MU same-day expiry it shows "No MU expiry today: no gamma reading".
live/server.py adds gamma for SPY and MU; index.html badge shows symbol, level, percentile, sign and $M, with a tooltip saying it predicts move SIZE, not direction. 61 tests pass. Server restarted; checked in the browser: MU Gamma HIGH � 85th pct (Fri 12-11 close).

## 2026-12-13 Step 4: does gamma's move-SIZE forecast beat REAL option prices? ATM straddles by gamma (research/gamma_straddle.py)
Question: Test 5 / Step 2-MU showed high dealer gamma -> smaller next-30-min moves. Options already charge for expected moves
(implied vol). This asks whether gamma knows MORE than the option price: is a 30-min ATM straddle cheaper/dearer than it should be by gamma level?
Observations: the existing half-hour observations (research/spy_gamma_obs.csv, research/mu_gamma_obs.csv), slots 10:00..15:00
(15:30 has no full next 30 min). SPY = every day with 0DTE OI; MU = same-day-expiry days only (as Step 2-MU).
Straddle: same-day-expiry ATM call + put at ONE strike = the listed strike nearest the minute-t close (contracts from data/options/oi/{SYM}_{day}.json).
Entry = print at minute t+1 open (lab.optreal.price_at 'o'), exit = print at minute t+30 close ('c'), both legs; a leg with no print within 3 min -> observation dropped and counted.
Cost = lab.forward.half_spread per leg per side (4 half-spreads per straddle). Money = $ per straddle (x100).
LONG net = (out - in) - costs; SHORT net = (in - out) - costs.
Gamma buckets: SPY = within-slot GEX percentile vs the DEV (2024-25) observations of the same slot, LOW <= 1/3, HIGH > 2/3 (as Test 6).
MU = sign (LOW = GEX < 0, HIGH = GEX >= 0), because MU's $ gamma scales with its ~10x price rise (as Step 3-MU).
DEV = 2024-02..2025-12, HOLDOUT = 2026 (run once). Exposure note: 2026 gamma-vs-move-size was already seen (Test 5, Step 2-MU);
2026 straddle prices by gamma have NOT been looked at.
PRE-REGISTRATION (written 2026-12-13 10:34 CT, before any straddle price was loaded). Per symbol, PASS only if in BOTH DEV and HOLDOUT:
 (1) SHORT-straddle net $ in HIGH gamma > SHORT-straddle net $ in LOW gamma, with the day-block bootstrap 90% CI of (HIGH - LOW) entirely above 0
     (gamma sorts option P&L, not just stock moves); AND
 (2) at least one side is tradable after costs: HIGH-gamma SHORT net > 0, OR LOW-gamma LONG net > 0.
Info only: ALL-observations short/long net (the general option premium), net as % of entry premium, priced share, worst and 5th-percentile
short-straddle result per bucket (short straddles can lose far more than they make).
RESULT Step 4: FAIL for SPY and MU (run once, 2026-12-13; full table in research/gamma_straddle.txt).
SPY DEV (5199 priced of 5225): ALL long -8.75, short -4.45 $/straddle. HIGH short -3.34, LOW long -8.32. HIGH-LOW short +1.54 (CI -0.62..+3.63) -> (1) no, (2) no.
SPY HOLDOUT (2612 of 2618): ALL long -7.75, short -5.45. HIGH short -6.11, LOW long -8.62. HIGH-LOW -1.53 (CI -4.63..+1.60) -> (1) no, (2) no.
MU DEV (941 of 1067; early-2024 MU options thin): ALL long -11.91, short -10.23. HIGH short -9.19, LOW long -10.32. HIGH-LOW +3.04 (CI -1.47..+8.38) -> (1) no, (2) no.
MU HOLDOUT (1004 of 1012): ALL long -52.50, short -22.34. HIGH short -7.65 (-0.7% of premium), LOW long -36.53. HIGH-LOW +37.82 (CI +11.60..+64.74) -> (1) yes, (2) no.
Worst single short straddle: SPY -1564.60 (DEV), MU -1814.23 (2026).
Reading: option prices already contain what dealer gamma knows. After costs neither buying nor selling 30-min ATM straddles makes money in any gamma bucket.
Gamma stays a move-SIZE forecast (shown on the site's main chart as information), not a trade.

## 2026-12-13 Paper bot (paperbot/): the chart rule trading live in a PAPER account
Joyeb asked for automated paper trading of SPY and MU (stock first, then $10k SPY options and $10k MU options), visible on the site.
He chose: the separate untouched $100k Alpaca paper account (this repo's .env keys), and the chart signals.
- Rule = lab/forward.py scalp arm, unchanged. Refactor: _Ctx.scalp_signals() returns the signal bars; scalp() and the bot both use it
  (forward_parity: ALL MATCH; tests/test_forward.py pass).
- Live data: Alpaca IEX 1-min bars, last 10 days. Check: a 10-day window gives the same signals as long history
  (SIP, Oct 1 - Nov 3 2026: SPY 118/118, MU 128/128). IEX vs SIP differ: Dec 7-11 2026 SPY 14 of 20 signals the same, MU 20 of 27.
  The free plan has no live SIP, so the bot trades what the site chart (also IEX) shows.
- Sleeves (each OFF until Joyeb switches it on at /terminal): stock SPY+MU $10k a trade long/short, plain market
  order (no broker stop); spy_opt / mu_opt: 2 ATM contracts a trade, call (long) or put (short), SPY same-day, MU nearest
  expiry, no loss limits.
- Exits (all sleeves): a 3m candle CLOSES past the 1 ATR stop (the underlying's; a wick through it does not count, Joyeb
  2026-12-13, so the bot checks closes itself and keeps no stop order at Alpaca), SATS trend flips against the trade (chart: grey FLAT circle or opposite triangle),
  30 min, or the sleeve's cutoff. Hours by signal bar close: stock 8:30-2:55 CT, options 8:35-2:20 CT; the window end
  is the cutoff. (Joyeb, 2026-12-13, to match the chart and his style. The research rule was 8:42-2:25 CT signal bars,
  1 ATR / 30 min only, stop on the 1-min path: the new hours, the SATS-flip exit and the close-only stop are NOT
  backtested. With no broker stop, a VM outage leaves a stock trade without its stop until the bot runs again.)
- One open trade per sleeve and symbol (research counts overlapping signals; the bot skips a signal while in a trade).
- Runs on the Azure VM (cron, every minute in market hours). Reports to joyebkashyeb.com.np/_m/bot; the Terminal "Paper bot" tile
  shows account, sleeves, open and closed trades, gamma at entry, and the activity log.
- Exception to the per-order confirmation rule recorded in AGENTS.md (Joyeb's yes, 2026-12-13). Tests use fakes; no real orders in dev.

## 2026-12-21 Shi: a second paper bot, built and dropped the next day
MU calls only, when the 5m BUY triangle had MU ahead of SPY since the open and the next 1-minute candle green. Backtest +$2,731
on 119 trades, Feb 2024 to Dec 18 2026 (2024 -$417, 2025 -$804, 2026 +$3,952, t 0.6), picked after seeing several variants.
Never traded. Joyeb, 2026-12-22: "one bot is good", so there is one paper bot (paperbot/). Don't rebuild it.

## 2026-12-22 Paper bot: half days
Both cutoffs now move earlier with the day's close, read from Alpaca's clock: a 12:00 CT close (next one Dec 24 2026) means
stock out by 11:55 and options out by 11:20 CT, and no entry after that. Normal days are unchanged (2:55 and 2:20 CT).
Before this a trade still open at an early close would have been held until the next session.
