# SATS research-paper review — 2026-11-03

Purpose: identify mechanisms that could condition 3-minute SATS flips for stock
trades of at most 30 minutes. Papers establish patterns in their own datasets,
not a demonstrated SATS edge. User studies need realistic costs, random controls,
2019-2023 development and preregistration before any confirmation.

## 1. Repeated time-of-day return patterns
Heston, Korajczyk and Sadka (2010), Journal of Finance,
https://www.bauer.uh.edu/departments/finance/documents/Heston_Korajczyk_Sadka_paper_UH.pdf.
NYSE stocks, 2001-2005, half-hour intervals: returns exhibited cross-sectional
continuation at the same interval on prior trading days; very short-horizon
reversal was connected to liquidity and bid-ask bounce. It does not establish
profitable trade-by-trade SATS filtering. Adaptation: for a 3m SATS signal,
calculate the mean return during the same 30-minute clock bucket over the
previous five sessions, and classify whether its sign agrees with SATS.
Historical same-clock intervals must all finish before today. Compare unfiltered,
agreement and disagreement with matched random entries, net of costs. This is a
different strategy, holding horizon, period, sample and market structure.

## 2. Market component cross-section
Huddleston, Liu and Stentoft, Intraday Market Predictability: A Machine Learning
Approach, Journal of Financial Econometrics,
https://academic.oup.com/jfec/article-abstract/21/2/485/6400345.
5-minute market forecasting from lagged returns across index constituents;
authors report predictability after modeled costs. This is a market-level
cross-sectional model, not evidence that a SPY alignment feature works for SATS.
Existing lab already tested SPY alignment, 15m/60m trends and 38-feature ML.
Potential new input: point-in-time breadth and sector-specific residual returns
from a substantial historical stock universe, with all input bars closed.
Requires point-in-time constituents and missing-data treatment; compare against
SATS-only and market-only baselines with strictly walk-forward fits.

## 3. Impactful news vs volume alone
Zhang and Rosenbaum, Towards systematic intraday news screening: a
liquidity-focused approach, https://arxiv.org/abs/2304.05115.
Five-minute states use realized volatility, turnover, bid-ask spread and book
size plus timestamped news; the paper reports improved news prediction.
Its historical/smoothed state estimation and news labels can use subsequent
information, so cannot be directly copied into live signals. Potential SATS
study: pre-specified news/earnings events actually released before the signal,
and causal trailing liquidity conditions; compare event days to non-event days.
Requires point-in-time news timestamps, historical quotes and possibly book
data; OHLCV relative volume is an imperfect proxy, not a news label.

## 4. Short-term extreme-move reversal
Rif and Utz (2021), Short-term stock price reversals after extreme downward price
movements, https://www.sciencedirect.com/science/article/pii/S1062976921000922.
Nasdaq 100, 2014-2019, nanosecond data: following unusually large negative
1-minute returns, a portion reversed during the next minute. Extreme down moves
are rare; a mean post-event price reversal is not a realizable next-open profit.
SATS hypothesis: flag an exceptionally large completed adverse minute before a
flip and compare subsequent continuation against matched random entries. It may
indicate avoiding a momentum signal rather than reversing it. Requires spread
and delay stresses; do not assume 31% reversal is a trading return.

## 5. Opening-to-closing intraday momentum
Gao, Han, Li and Zhou (2018), Market Intraday Momentum,
https://www.sciencedirect.com/science/article/pii/S0304405X18301351.
First half-hour movement predicts the final half-hour on the studied SPY data,
with different strengths across conditions. It is a late-session hypothesis,
not a general all-day 3-minute filter. This lab already tested the effect; modeled
option form lost in 2019-2023. A stock-only adaptation would need to demonstrate
incremental value beyond the already tested version and costs.

## 6. Stocks in play / relative opening volume
Zarattini, Barbon and Aziz, A Profitable Day Trading Strategy for the U.S. Equity
Market, https://www.alexandria.unisg.ch/server/api/core/bitstreams/3c2989c4-688d-4d78-8a71-f02690990d51/content.
Authors rank a broad stock universe by opening 5-minute volume relative to the
prior 14 sessions and study opening-range breakouts, often exiting at close.
Our prior RVOL >= 1.5 test on SATS and 5m breakouts in five names with 30-minute
max holding failed after assumed costs. It does not replicate cross-sectional
stock selection. Broad-universe feasibility and survivor-bias limits are in
PROGRESS.md. A claimed high Sharpe is not evidence for our horizon or fills.

## Research priority
1. Execute and report same-clock persistence adaptation on development data only.
2. Design causal event/news study once historical timestamps and quotes exist.
3. Investigate point-in-time constituent breadth when a broad universe exists.
4. Keep extreme-minute reversal as high-spread, delay-stressed exploration.
No automatic chart filter, indicator parity claim or live trading recommendation
follows from these papers.
