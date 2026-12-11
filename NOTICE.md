# Attribution and license scope

The root [MIT license](LICENSE) covers Joyeb Kashyeb's original work in this repository. It does not
relicense third-party work, market data or the publications cited below.

## SATS: Self-Aware Trend System

- Author: Willy / WillyAlgoTrader. Version ported here: v1.12.0.
- Original publication: [Self-Aware Trend System](https://www.tradingview.com/script/sXFWVpmg-Self-Aware-Trend-System-WillyAlgoTrader/), published as open source on TradingView.
- [TradingView's publishing rules](https://www.tradingview.com/pine-script-docs/writing/publishing/#open) make MPL 2.0 the default license for open-source scripts unless the source says otherwise; the v1.12.0 source names its author and gives no other license.
- MPL-2.0 files in this repository ([license text](LICENSES/MPL-2.0.txt)):
  - `pine/sats_v1.12.0.pine` (the original source, unchanged)
  - `lab/indicators/sats.py` (Python port)
  - every other `pine/sats_*.pine` file (modified versions that add filters or companions)

These are adaptations, not an official WillyAlgoTrader release, and the author does not endorse them.
The current TradingView publication has moved past v1.12.0.

## John Ehlers' filters

`lab/filters.py` implements John Ehlers' SuperSmoother, Ultimate Smoother (Technical Analysis of
Stocks & Commodities, Apr 2024), Voss (Aug 2019) and Reflex (Feb 2020) methods from their published
formulas. The articles themselves are not reproduced here.

## Noise-area momentum

`lab/indicators/noise_area.py` and `research/noise_area.py` replicate the rules in Zarattini, Aziz and
Barbon (2024), "Beat the Market" (intraday noise-area momentum).

## Market data

No market data is included. `data/` (1-minute Alpaca bars) and per-trade logs are kept out of git;
anyone can rebuild the bars with `research/alpaca_download.py` and their own Alpaca account, under
Alpaca's terms. The CSV and TXT files in `research/` are aggregate results (counts, hit rates, averages).
