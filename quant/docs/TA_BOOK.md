# NSE NCFM Technical Analysis Module: what was built, and what the data said

This document maps the NSE NCFM *Technical Analysis Module* workbook (172
pages) to the code. The page-by-page notes are in `docs/ta_notes/part1-4`. The
full triage of every concept is in `docs/ta_notes/plan_integration.md` §1. The
test protocol is fixed in advance in `docs/TA_PREREG.md`, and the numbers are in
`docs/TA_RESULTS.md`.

Each concept got one of these treatments:

- **Detector**: an event detector in `quantmodel/technical.py`, tested in the
  event study (`ta_study events`).
- **Feature**: a causal per-stock feature, tested by residual IC (`ta_study ic`)
  and, for the 12-feature block, inside the walk-forward model (`ta_study model`).
- **Checklist**: a line in `python -m quantmodel analyze TICKER`.
- **Not built**: the book gives no rule a machine can apply, the data is missing
  (intraday, open interest), or the concept would mean fitting one parameter per
  stock.

The event-study verdicts below come from the DISCOVERY sample: NSE, 74 stocks,
events from 2006 to 2022, and feature IC on month ends from 2010 to 2022.

"Wrong sign" means the average abnormal return went the opposite way to the
book's prediction.

## Chapter 1: Introduction (p9-15)

| Concept | Built as | Result |
|---|---|---|
| Trends persist | Already in the model (`mom_*`, `trend_200`, `sma_50_200`) | Momentum carries the base model's IC |
| A trading range breaks when demand or supply wins (p12) | Detector `breakout` (63-day range, 3%/3-day valid break, p66) and feature `breakout_state` | Event: wrong sign (−0.29% over 21 days). Feature: strongest residual IC (+0.023, t 2.55), but it does not pass the false-discovery control (BH) |
| Wait for a pullback; buy near support | Zones (`sr_zones`), feature `retr_depth`, detector `pullback_resume` | No effect |
| Relative strength against the index | Already in the model | — |
| Per-stock moving-average tuning (p14) | Not built | Overfitting |

## Chapter 2: Candles (p16-45)

| Concept | Built as | Result |
|---|---|---|
| Body and shadow anatomy | `candle_anatomy`, features `clv_21`, `shadow_bal_21`, `overnight_21` | No residual IC |
| Hammer (p21) | Detector, trend context from a ±0.5σ z-score | +0.60% over 5 days, t 2.26: **near miss**, fails the false-discovery control (BH) |
| Hanging man, inverted hammer, shooting star | Detectors | Hanging man has the wrong sign (t −2.21); the others show nothing |
| Bullish/bearish engulfing (p26-28) | Detectors | Bullish engulfing has the **wrong sign** (−0.20%, t −2.23); bearish shows nothing |
| Piercing, harami, harami cross, evening star | Detectors | Nothing, or too few events to test (underpowered) |
| Morning star, dark cloud | Detectors | Morning star: too few events. Dark cloud: nothing |
| Doji at tops and bottoms (p40-42) | Detectors (context-conditional) | Doji bottom has the wrong sign |
| Candles pooled | Feature `candle_net` | No residual IC |
| Kicking, intraday candles | Not built | Undefined or no data |

## Chapter 3: Patterns (p46-78)

| Concept | Built as | Result |
|---|---|---|
| Support/resistance zones, role reversal, one-year memory | `sr_zones` (pivot clusters, half-width = max(1%, ½ATR)), features `dist_sup_atr`, `dist_res_atr` | No residual IC. Used in the `analyze` stop and target lines |
| Head and shoulders, inverse (p53-62) | Detector (causal pivots, neckline, 42-day break window, volume required for bottoms) | Nothing; the inverse pattern is too rare |
| Double top and bottom (p63-69) | Detector (3% peaks, 10-20% trough, at least 4 weeks apart) | Too few events to test |
| Rounded top and bottom | Detector (quadratic fit plus a U-shaped volume check for bottoms) | Nothing |
| Gaps: common, breakaway, runaway, exhaustion, fill; islands (p70-74) | `gaps`, `islands`, feature `gap_signal` / `gap_unfilled` | Common gaps: wrong sign. Runaway, exhaustion and island: too few events |
| Distribution days (p75) | Feature `distrib_days_25` | No residual IC |
| Higher highs and higher lows | `dow_state` (major-scale pivots) | Residual IC −0.014 (t −1.75), the opposite of the book's reading |
| Trendlines, measured-move targets | Not built / checklist only | No construction rule given |

## Chapter 4: Indicators (p79-119)

| Concept | Built as | Result |
|---|---|---|
| SMA/EMA, moving-average stack and slope | `sma`, `ema`, features `ma_stack`, `sma200_slope_21` | No residual IC beyond the trend features already in the model |
| RSI 70/30 re-cross (p90-91) | Detector `rsi_recross` | Nothing (t 0.01, n 5,624) |
| RSI ranges: bull 40-70, bear 30-60 (p99-102) | Feature `rsi_mid_126` | Nothing |
| Stochastic 80/20 crossover (p93-96) | Detector `stoch_cross`, feature `stoch_d` | Nothing (n 20,166) |
| Williams %R (p97-98) | Primitive only | Equals stochastic %K minus 100, so it adds no information |
| MACD 12/26/9 signal cross (p103-105) | Detector `macd_cross`, feature `macd_hist_pct` | Event: nothing. Feature: residual IC **−0.024** (t −2.13), the **opposite** of the book's reading; fails BH |
| Divergences: RSI, MACD, MFI (p91-109) | Detectors `div_rsi`, `div_macd`, `div_mfi`; feature `div_score` | **Money Flow Index divergence is SUPPORTED** in 2006-22: +0.49% over 21 days, t 2.81, factor-adjusted t 3.05, beats 200 random-date placebos, positive in both halves. In the 2023-26 hold-out it is still positive (CONFIRMED by the rule) but only +0.13%, which is negative after costs. RSI and MACD divergences are positive in both samples but never significant |
| Money Flow Index (p107-109) | `mfi`, feature `mfi_minus_rsi` | No residual IC |
| Bollinger squeeze and %b (p109-110) | Features `bb_width_pctile`, `bb_pctb` | No residual IC |
| On-balance volume and up/down volume (p111-115) | `obv`, feature `updown_vol_63` | Residual IC +0.018 (t 2.39); fails BH |
| ADX (p102) | Feature `adx_14` | No residual IC |
| Bull, bear and range toolkits | Feature `mkt_state` | Constant within a date, so it has no cross-sectional IC |
| Point and figure, kagi, open interest, 60-minute charts | Not built | Named without rules, or no data |

## Chapter 5: Strategies (p120-126)

| Concept | Built as | Result |
|---|---|---|
| Elder impulse (p124) | Feature `elder_impulse_10` | No residual IC |
| Day trading, scalping, pivots, news | Not built | Intraday |

## Chapter 6: Dow, Elliott, Fibonacci (p127-158)

| Concept | Built as | Result |
|---|---|---|
| Dow primary trend (p128-132) | `dow_state` | See Chapter 3: slightly negative |
| Dow: volume confirms the trend | `updown_vol_63`, `vol_trend_21_126` | Small positive residual IC; fails BH |
| Elliott wave 3: breakout after a higher low (p154-156) | Detector `breakout_123` | Wrong sign |
| Elliott wave 4: pullback of at most 61.8%, then resumption (p150-151) | Detector `pullback_resume` | Nothing |
| Elliott wave 5: new high on falling volume, then a break (p136, 152) | Detector `wave5_exhaust` | Nothing |
| Fibonacci retracements (p146-147) | Feature `retr_depth`; levels printed by `analyze` | No residual IC |
| Elliott counting, alternation, wave-ratio targets | Not built | Subjective; the book itself says this (p150) |

## Chapter 7: Psychology and risk (p159-172)

| Concept | Built as | Result |
|---|---|---|
| Always use a stop; size from the stop; risk at most 2-5% per trade (p159-162) | `analyze` checklist: stop under support or at 2 ATR, position size at 2% risk | Checklist only |
| Reward/risk of at least 1.5 (p150, 153, 161) | `analyze` checklist PASS/FAIL, target = first resistance at least 1 ATR away | Checklist only |
| "Big volume kills moves" (p163) | Detector `climax` | **CONTRADICTED**: the move tends to continue (−0.52% against the predicted reversal, t −2.95). Caveat: random dates for the same stocks show a similar effect (placebo p 0.68), and the factor-adjusted t is −1.77. This is more likely a stock-composition effect than a timing signal, but it is still not what the book says. The 2023-26 hold-out repeats it (−0.50%, t −2.05) |
| "The first sharp dip always finds buyers" (p163) | Detector `first_dip` | Wrong sign, not significant |
| "Bulls live above the 200 day" | Already in the model and the regime dial | — |
| Six to eight stocks; sector at most 10% | Existing `--top-n`, `--sector-cap` options | — |
| Psychology, paper trading | Not built | Not signals |

## What the `analyze` command now shows

`python -m quantmodel analyze RELIANCE.NS --universe india` adds a
"Technical checklist (NSE NCFM Technical Analysis Module)" section with:

- the trend: price against the 50- and 200-day averages, the Dow state, and ADX;
- RSI, the RSI range, MACD, MFI, and the Bollinger squeeze;
- the nearest support and resistance zones (with pivot counts) and the Fibonacci levels;
- any candle, pattern, gap or divergence events in the last 10 days;
- a stop under support (or at 2 ATR), a target, reward/risk with a PASS/FAIL against 1.5, and position size at 2% risk.

The checklist describes the stock; it does **not** change the ranking unless
the TA features pass the pre-registered model test (see `TA_RESULTS.md`).
