# SATS v1.12.0 input map and bounded development search

The supplied attachment matches pine/sats_v1.12.0.pine. Original reference stays unchanged.
75 user inputs exist, including purely visual controls. An exhaustive search over all
numeric values, sources and toggles is not finite/practical; visually different settings
often generate exactly the same signals. Search effective behavior and document trial count.

## What generates a signal
Completed close crossing the previous opposing ratcheting band flips the trend.
Alternatively TQI collapse can cause a character flip after minimum trend age.
The indicator prints BUY/SELL after warmup on confirmed bars. A low score does not veto it.

- ATR measures recent price range. At 3m Auto selects Scalping: ATR 10, base
  multiplier 1.5, efficiency 14, RSI 9, stop buffer 1.0. Custom numeric inputs are
  overridden unless Custom is selected.
- Efficiency ratio is net movement / sum of absolute movement. Low values mean
  noisy back-and-forth movement.
- Efficiency-weighted ATR multiplies raw ATR by 0.5 + 0.5*ER. This narrows bands
  in chop, potentially offsetting the other engine's band widening.
- TQI combines ER, volume-z score (when volume exists), unsigned position near
  either extreme of a rolling range, and directional persistence of closes.
  It describes trend-like conditions; it is not a calibrated success probability.
- Legacy adaptation, TQI quality strength/curve, asymmetric sides and smoothing
  change the band distances. Ratchets prevent the active trend band loosening
  until their reset conditions are met.
- Character flip uses recent TQI high versus current TQI low plus price movement
  against the current trend. It is a separate pathway to a signal.

## What does not filter an original BUY/SELL
RSI, volume and pivot score switches change displayed scores. Thresholds A+/A/B
are display grades. Neither the score nor grade is in confirmedBuy/confirmedSell.
The momentum component rewards recent movement against the new signal in this
source. The break component uses the previous close on the opposite side of the
band. Therefore a high displayed score must be tested before interpreting it as
better quality.

Stop buffers/caps, fixed or Dynamic TP levels and timeout govern hypothetical
trade outcomes, not original signal generation (with experimental calibration off).
Auto-calibration defaults OFF. It is a bounded hill-climb in Quality Influence
using recent recorded hypothetical R, not a trained predictive model.
The Pine performance display clips recorded R and does not establish real fills
or net stock/option returns.

## Current 96-combination grid
Custom preset; 3-minute signals. ATR [10,21] x base multiplier [1.5,2.25,3.0] x
efficiency ATR [on,off] x character flip [on,off] = 24 engines.
Each engine tests confirmation [1,2] completed closes and score minimum [0,40].
Confirmation and minimum-score are experimental Python gates, not original Pine
signal inputs. Confirmation is dated at the confirming close and never backdated.

Other TQI/ER/RSI settings stay at original Scalping-equivalent defaults. Stop and
target trade scoring is fixed at 1 raw 3m ATR stop, 1.5 ATR target, max 30 minutes;
entry next available exact decision-minute open. Stop wins ambiguous one-minute
bars; gaps beyond stops use adverse open. Stock costs 6 bps round trip.
This does NOT test original pivot stop + thirds, Dynamic TP, source alternatives,
calibration or all TQI weight combinations. Those require separate controlled stages.

Data: local Alpaca dev 2019-2023 SPY QQQ IWM MU AMD. No holdout confirmation.
Select configurations using only previous dev years, evaluate next dev year,
and retain baseline, all trials and weak-outcome rates. Negative after-cost
trade is an outcome label, not information available when deciding to enter.
A new setting is only a candidate if it improves subsequent-year net results
against both original SATS and random entries under matching execution.
