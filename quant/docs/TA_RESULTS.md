# Results: testing the NSE Technical Analysis Module

The protocol is in `TA_PREREG.md`, fixed before any return was computed. The
book-to-code map is in `TA_BOOK.md`. The raw tables are in `docs/ta_results/`.

## Manifest

| Item | Value |
|---|---|
| Universe | NSE, 74 large caps (today's constituents), benchmark NIFTYBEES |
| Data snapshot | `4b9ddf283c77396c` (prices to 2026-12-04, loaded from 2006-01-01) |
| TA parameters | `5528b0f1067c` (`quantmodel/ta_params.py`) |
| Pre-registration | `TA_PREREG.md` revision 2 (commit d98ebf5); run-time corrections at the end of §8 |
| DISCOVERY | Events to 2022-12-30; model months to 2022-11 |
| HOLD-OUT | 2023-01 onward, sealed until every DISCOVERY decision below was committed |

## 1. Census

| Class | Detectors |
|---|---|
| confirmatory (27) | `hammer`, `inverted_hammer`, `hanging_man`, `shooting_star`, `bullish_engulfing`, `bearish_engulfing`, `dark_cloud`, `bullish_harami`, `bearish_harami`, `doji_top`, `doji_bottom`, `breakout`, `head_shoulders`, `rounded_bottom`, `rounded_top`, `gap_common`, `rsi_recross`, `stoch_cross`, `macd_cross`, `div_rsi`, `div_macd`, `div_mfi`, `climax`, `first_dip`, `breakout_123`, `pullback_resume`, `wave5_exhaust` |
| underpowered (6) | `piercing`, `bullish_harami_cross`, `bearish_harami_cross`, `evening_star`, `inverse_hs`, `gap_breakaway` |
| untestable (6) | `morning_star`, `double_top`, `double_bottom`, `gap_runaway`, `gap_exhaustion`, `island` |

## 2. Event study, DISCOVERY

Abnormal return = next-open entry, excess over the leave-one-out universe,
minus matched stocks. p = the larger of the month-clustered and block-bootstrap
p-values. One Benjamini-Hochberg family (q = 0.10) covers the 27 confirmatory
detectors. 594 events on suspect bars (repairs, circuit locks, opens more than
20% from the prior close) were masked.

| Claim (book page) | h* | Events | Mean abnormal return | t | p | Factor-adjusted t | Verdict |
|---|---|---|---|---|---|---|---|
| Hammer (p21) | 5 | 269 | +0.60% | 2.26 | 0.029 | 2.67 | NOT SUPPORTED |
| Inverted hammer (p23) | 5 | 456 | -0.14% | -0.84 | 0.422 | -0.19 | NOT SUPPORTED (wrong sign) |
| Hanging man (p22) | 5 | 654 | -0.33% | -2.21 | 0.028 | -1.69 | NOT SUPPORTED (wrong sign) |
| Shooting star (p24-26) | 5 | 408 | +0.12% | 0.53 | 0.597 | -0.45 | NOT SUPPORTED |
| Bullish engulfing (p26-28) | 5 | 2254 | -0.20% | -2.23 | 0.027 | -1.61 | NOT SUPPORTED (wrong sign) |
| Bearish engulfing (p26-28) | 5 | 5182 | -0.00% | -0.08 | 0.937 | -0.64 | NOT SUPPORTED (wrong sign) |
| Piercing pattern (p29-30) | 5 | 129 | -0.78% | -1.73 | 0.092 | -2.08 | UNDERPOWERED (estimate only) |
| Dark cloud cover (p44, named only) | 5 | 262 | -0.15% | -0.49 | 0.622 | -0.20 | NOT SUPPORTED (wrong sign) |
| Bullish harami (p31-34) | 5 | 794 | +0.09% | 0.66 | 0.511 | 0.00 | NOT SUPPORTED |
| Bearish harami (p31-34) | 5 | 629 | -0.13% | -0.72 | 0.509 | -0.18 | NOT SUPPORTED (wrong sign) |
| Bullish harami cross (p34) | 5 | 147 | -0.32% | -1.02 | 0.310 | -0.67 | UNDERPOWERED (estimate only) |
| Bearish harami cross (p34) | 5 | 110 | +0.23% | 0.57 | 0.568 | 0.07 | UNDERPOWERED (estimate only) |
| Morning star (p38-39) | 5 | 66 |  |  |  |  | untestable |
| Evening star (p35-37) | 5 | 198 | -0.02% | -0.07 | 0.945 | -0.54 | UNDERPOWERED (estimate only) |
| Doji at a top (p40-42) | 5 | 685 | +0.00% | 0.02 | 0.983 | 0.30 | NOT SUPPORTED |
| Doji at a bottom (p40-42) | 5 | 434 | -0.38% | -1.66 | 0.099 | -1.62 | NOT SUPPORTED (wrong sign) |
| Valid 63-day breakout (p12, p66) | 21 | 3955 | -0.29% | -2.12 | 0.042 | -1.91 | NOT SUPPORTED (wrong sign) |
| Double top (p63-66) | 21 | 96 |  |  |  |  | untestable |
| Double bottom (p66-69) | 21 | 64 |  |  |  |  | untestable |
| Head and shoulders (p53-57) | 21 | 559 | -0.03% | -0.07 | 0.945 | 0.39 | NOT SUPPORTED (wrong sign) |
| Inverse head and shoulders (p57-62) | 21 | 198 | -0.71% | -1.06 | 0.290 | -0.69 | UNDERPOWERED (estimate only) |
| Rounded bottom (p69-70) | 63 | 345 | +0.24% | 0.27 | 0.810 | 1.40 | NOT SUPPORTED |
| Rounded top (p69-70) | 63 | 419 | -0.73% | -1.17 | 0.243 | -0.75 | NOT SUPPORTED (wrong sign) |
| Breakaway gap (p72) | 10 | 122 | +0.01% | 0.01 | 0.993 | -0.37 | UNDERPOWERED (estimate only) |
| Runaway gap (p73) | 10 | 48 |  |  |  |  | untestable |
| Exhaustion gap (p74) | 10 | 38 |  |  |  |  | untestable |
| Common gap fills (p71) | 5 | 538 | -0.18% | -0.70 | 0.488 | -1.08 | NOT SUPPORTED (wrong sign) |
| Island reversal (p74) | 10 | 11 |  |  |  |  | untestable |
| RSI re-cross of 30/70 (p90-91) | 10 | 5624 | +0.00% | 0.01 | 0.995 | -0.62 | NOT SUPPORTED |
| Stochastic cross in 20/80 zone (p94) | 10 | 20166 | +0.03% | 0.81 | 0.421 | -0.49 | NOT SUPPORTED |
| MACD signal-line cross (p104) | 21 | 13215 | -0.08% | -1.18 | 0.238 | -0.81 | NOT SUPPORTED (wrong sign) |
| RSI divergence (p91-93) | 21 | 2260 | +0.31% | 1.48 | 0.140 | 1.40 | NOT SUPPORTED |
| MACD divergence (p105-106) | 21 | 2046 | +0.25% | 1.18 | 0.238 | 0.79 | NOT SUPPORTED |
| Money Flow Index divergence (p108-109) | 21 | 2730 | +0.49% | 2.81 | 0.006 | 3.05 | SUPPORTED |
| Climax volume stops the move (p163) | 21 | 2874 | -0.52% | -2.95 | 0.004 | -1.77 | CONTRADICTED |
| First sharp dip finds buyers (p163) | 10 | 434 | -0.07% | -0.28 | 0.780 | -0.04 | NOT SUPPORTED (wrong sign) |
| Wave-3 proxy: breakout after a higher low (p154-156) | 21 | 1036 | -0.44% | -1.43 | 0.201 | -1.80 | NOT SUPPORTED (wrong sign) |
| Wave-4 proxy: pullback then resume in an uptrend (p150-151, p170) | 21 | 2349 | +0.09% | 0.51 | 0.614 | 0.77 | NOT SUPPORTED |
| Wave-5 proxy: new high on falling volume, then break (p136, p152) | 21 | 766 | +0.45% | 1.31 | 0.207 | 0.47 | NOT SUPPORTED |

Notes on the two significant rows:

- **Money Flow Index divergence (SUPPORTED).**
  - It beats all 200 random-date placebo sets (placebo p 0.000), and a 63-day lag removes it (lag t 0.54).
  - It survives the characteristic adjustment (t 3.05) and is positive in both halves (+0.19% and +0.75%).
  - It is economically thin: 53% of events win, and the return is +0.09% after 40 bps of round-trip costs.
- **Climax volume (CONTRADICTED).**
  - The book says a volume climax stops the move. Instead the move continued: −0.52% against the predicted reversal.
  - Random dates in the same stocks give a similar figure (placebo p 0.68), and the factor-adjusted t is −1.77.
  - The effect is more likely about *which* stocks have climaxes than *when*. Either way, the book's claim is not supported.

The hammer (+0.60%, t 2.26, factor-adjusted t 2.67, placebo p 0.02) is the
closest miss. It does not pass the false-discovery control.

## 3. Feature residual IC, DISCOVERY (month ends 2010-01 to 2022-11)

Residual IC is the rank IC of a feature after removing the 17 base features,
with a Newey-West t (lag 3). The gate needs BH at q = 0.10, the same sign in all
three sub-periods, and lag-63 retention of at least 0.7.

| Feature | In R2 block | Raw IC | Residual IC | Newey-West t | Lag-63 retention | Sub-periods (2010-14 / 2015-19 / 2020-22) |
|---|---|---|---|---|---|---|
| `breakout_state` | yes | +0.004 | +0.023 | +2.55 | 0.60 | +0.036 / +0.009 / +0.024 |
| `updown_vol_63` | yes | +0.014 | +0.018 | +2.39 | 0.85 | +0.030 / +0.017 / +0.001 |
| `vol_trend_21_126` |  | +0.012 | +0.017 | +1.85 | 1.09 | +0.026 / -0.001 / +0.034 |
| `div_score` | yes | -0.010 | +0.014 | +1.46 | 0.84 | +0.025 / +0.003 / +0.014 |
| `distrib_days_25` |  | +0.023 | +0.012 | +1.29 | 0.37 | +0.003 / -0.004 / +0.054 |
| `adx_14` |  | +0.024 | +0.012 | +1.26 | 1.25 | +0.014 / +0.003 / +0.022 |
| `dist_res_atr` |  | +0.020 | +0.009 | +1.04 | nan | +0.020 / -0.016 / +0.033 |
| `mfi_minus_rsi` |  | +0.004 | +0.009 | +0.95 | 0.20 | +0.029 / +0.016 / -0.038 |
| `sma200_slope_21` |  | +0.031 | +0.009 | +0.95 | 1.22 | -0.012 / +0.027 / +0.017 |
| `dist_sup_atr` |  | +0.020 | +0.008 | +0.84 | nan | +0.004 / +0.003 / +0.026 |
| `er_63` | yes | +0.033 | +0.007 | +0.81 | -0.15 | +0.007 / +0.011 / +0.002 |
| `ma_stack` |  | -0.007 | +0.005 | +0.51 | 1.42 | +0.000 / +0.019 / -0.008 |
| `reversal_pattern_score` | yes | -0.000 | +0.005 | +0.49 | 1.54 | +0.020 / -0.027 / +0.035 |
| `gap_unfilled` |  | -0.003 | +0.004 | +0.44 | 1.17 | +0.004 / +0.010 / -0.005 |
| `shadow_bal_21` |  | -0.012 | +0.003 | +0.28 | 1.78 | +0.010 / -0.010 / +0.014 |
| `overnight_21` |  | +0.007 | +0.003 | +0.27 | -0.31 | +0.025 / -0.013 / -0.007 |
| `retr_depth` | yes | +0.061 | -0.000 | -0.04 | 11.38 | +0.002 / -0.015 / +0.020 |
| `elliott_proxy_score` |  | -0.001 | -0.001 | -0.10 | 2.16 | -0.026 / +0.020 / +0.007 |
| `candle_net` | yes | +0.011 | -0.003 | -0.37 | 0.15 | -0.017 / -0.007 / +0.027 |
| `bb_width_pctile` | yes | -0.008 | -0.006 | -0.60 | 1.48 | -0.019 / -0.003 / +0.013 |
| `rsi_mid_126` |  | +0.011 | -0.005 | -0.61 | 1.02 | +0.005 / -0.022 / +0.005 |
| `elder_impulse_10` |  | -0.053 | -0.007 | -0.65 | 0.85 | -0.004 / -0.025 / +0.021 |
| `osc_event_score` |  | +0.016 | -0.007 | -0.77 | 0.19 | -0.004 / -0.011 / -0.005 |
| `clv_21` | yes | -0.046 | -0.010 | -1.03 | -0.10 | -0.009 / -0.016 / -0.003 |
| `climax_vol` |  | -0.013 | -0.011 | -1.10 | 1.25 | -0.015 / -0.014 / +0.001 |
| `gap_signal` | yes | +0.004 | -0.011 | -1.13 | 0.98 | -0.021 / -0.003 / -0.007 |
| `stoch_d` |  | -0.061 | -0.012 | -1.35 | 0.83 | -0.026 / -0.002 / -0.005 |
| `bb_pctb` |  | -0.066 | -0.015 | -1.47 | -0.72 | +0.003 / -0.026 / -0.029 |
| `dow_state` | yes | +0.005 | -0.014 | -1.75 | 0.91 | -0.015 / -0.019 / -0.006 |
| `macd_hist_pct` | yes | -0.063 | -0.024 | -2.13 | 0.59 | -0.018 / -0.029 / -0.024 |
| `mkt_state` |  | — | — | — | — | constant within a date |

No feature passes BH, so the gated set is empty and **run R3 is not run**
(`gated_india.json` = `[]`).

## 4. Model runs, DISCOVERY (paired monthly IC, 154 months, 2010-01 to 2022-11)

| Run | What | Mean IC | t | Gain over R1 | Paired t | Months R2 beats R1 | 2010-14 | 2015-19 | 2020-22 |
|---|---|---|---|---|---|---|---|---|---|
| R1 | Baseline: 17 price features | 0.042 | 3.33 | | | | | | |
| R2 | R1 plus the 12-feature TA block | 0.040 | 3.12 | −0.003 | −0.46 | 47% | −0.004 | −0.001 | −0.004 |
| R4 | R1 plus the block, permuted across stocks (placebo) | 0.043 | 3.44 | +0.001 | +0.17 | 50% | −0.003 | −0.002 | +0.012 |
| R2 vs R4 | | | | −0.003 | −0.55 | | | | |

Noise scale: the sd of the monthly R4 − R1 difference is 0.043, so the
smallest gain detectable at t = 2.24 is about 0.008 IC. The test was powered
to see a gain of the pre-registered size (0.005 needs t ≥ 2.24, which is
borderline). The point estimate is negative, so power is not why it failed.

| Criterion | Result |
|---|---|
| 1. Gain ≥ 0.005 with t ≥ 2.24 | **FAIL** (−0.003, t −0.46) |
| 2. R2 beats the placebo R4 at t ≥ 1.65 | **FAIL** (t −0.55) |
| 3. Gain positive in every sub-period | **FAIL** (all three negative) |

## 5. DISCOVERY decisions, committed before the hold-out was opened

1. **The TA feature block is REJECTED as a model input.** It fails criteria
   1-3, so no hold-out result can change this. The default features stay at
   the 17 price features, and `BOOK_WEIGHTS` is unchanged.
2. **R3 is not run** (empty gated set).
3. **Money Flow Index divergence** goes to the hold-out as the only SUPPORTED
   event claim. It is CONFIRMED only if the hold-out mean has the same sign.
   Whatever the hold-out shows, it stays **REPORT-ONLY**: it is shown in the
   `analyze` checklist and never weights the ranking.
4. **Climax volume** goes to the hold-out as CONTRADICTED, to see whether
   continuation persists.
5. The hold-out portfolio guard-rail (criterion 5) is reported for
   completeness. With criterion 1 failed, it cannot lead to adoption.

## 6. HOLD-OUT (opened once, 2026-12-08, after §5 was committed)

### Events, 2023-01 to 2026-11

The full table is in `docs/ta_results/events_holdout_india.csv`. The hold-out
has about 47 months, so most detectors have a quarter of their DISCOVERY count.

| Claim | DISCOVERY | HOLD-OUT | Pre-registered outcome |
|---|---|---|---|
| Money Flow Index divergence | +0.49% (t 2.81), SUPPORTED | +0.13% (t 0.48), n 692; −0.3% after 40 bps | **CONFIRMED** by the rule (same sign), but the effect shrank by three-quarters and does not pay for its costs |
| Climax volume stops the move | −0.52% (t −2.95), CONTRADICTED | −0.50% (t −2.05), factor-adjusted t −3.5 | Contradiction **persists**: after a volume climax, the move tends to continue |
| Hammer (closest miss) | +0.60% (t 2.26) | +0.08% (t 0.26) | Gone |
| Valid 63-day breakout | −0.29% (t −2.12), wrong sign | −0.28% (t −1.65) | Still the wrong sign: breakouts in this universe slightly *under*-perform matched stocks over the next month |

Across the 30 detectors that were testable in both samples, 16 have the same
sign in both, which is what chance alone would give. The book's claims as a
set do not replicate. One family is consistent: all three divergences (RSI,
MACD, MFI) are positive in both samples. Individually, none of them is
significant in the hold-out.

### Features

No hold-out decision depends on the feature IC; it is reported for
completeness (`docs/ta_results/feature_ic_holdout_india.csv`).
- `retr_depth` (how far price has retraced its last up-leg) has a hold-out
  residual IC of +0.045 (t 3.75). In DISCOVERY it was −0.000 (t −0.04), so it
  is not a stable signal, and one t of 3.75 among 30 features is not enough
  to act on.
- `breakout_state` and `updown_vol_63`, the two strongest DISCOVERY features,
  turned negative.

### Model runs (paired IC, 47 hold-out months, 2022-12 to 2026-10)

| Run | Mean IC | Gain over R1 | Paired t | 2020-26 gain (t) | 2010-26 gain (t) |
|---|---|---|---|---|---|
| R1 baseline | 0.020 | | | | |
| R2 + TA block | 0.041 | +0.021 | 1.90 | +0.010 (1.22) | +0.003 (0.60) |
| R4 placebo | 0.027 | +0.007 | 1.39 | +0.009 (2.07) | +0.002 (0.73) |
| R2 vs R4 | | +0.014 | 1.12 | | |

- Criterion 4 (hold-out gain ≥ 0, 2020-26 gain > 0) is met.
- The hold-out gain is not distinguishable from the permuted placebo (t 1.12).
- Over the full 2010-26 period the gain is +0.003 (t 0.60).
- The baseline itself has weakened: its IC is 0.020 in 2023-26, against 0.042 in 2010-22.

### Portfolio guard-rail (2010-26, 20 bps, from saved predictions)

| Run | Variant | CAGR | Volatility | Sharpe | Max drawdown | After-tax CAGR |
|---|---|---|---|---|---|---|
| R1 | risk overlay | 19.4% | 13.5% | 1.38 | −35.2% | 15.3% |
| R2 | risk overlay | 19.9% | 13.4% | 1.42 | −30.1% | 15.7% |
| R4 | risk overlay | 19.4% | 13.4% | 1.39 | −33.3% | 15.3% |
| R1 | fully invested | 27.1% | 16.4% | 1.54 | −36.7% | 21.3% |
| R2 | fully invested | 27.2% | 16.5% | 1.54 | −34.8% | 21.4% |
| R4 | fully invested | 26.5% | 16.5% | 1.51 | −36.7% | 20.9% |

The 90% interval of the Sharpe difference, R2 minus R1, is [−0.11, +0.17] with
the risk overlay and [−0.13, +0.13] fully invested. The guard-rail passes: the
TA block does no harm, and it shows no clear benefit either.

These CAGRs are flattered by survivorship (today's constituents only). Compare
the runs with each other, not with an index.

## 7. Verdict

| Item | Verdict | Effect on the code |
|---|---|---|
| TA feature block in the model | **REJECT** (DISCOVERY criteria 1-3 failed; decided before the hold-out) | Default features stay at the 17 price features; `BOOK_WEIGHTS` unchanged |
| Money Flow Index divergence | **CONFIRMED, REPORT-ONLY**: real in 2006-22, too small to trade since | Shown in `analyze` with that label |
| Climax volume | **CONTRADICTED** in both samples | `analyze` labels it as such |
| All other book claims | Not supported, or too rare to test | `analyze` labels each signal with its verdict |
| The `analyze` checklist | Kept as a **descriptive** tool | Trend, ranges, zones, Fibonacci levels, stop, target and size follow the book; none of them is claimed to predict |

What this means in practice:

- The workbook is a useful way to *describe* a chart and to *size a trade*.
  These are the stop, the 2% risk and the reward/risk rule, which are risk
  management and need no predictive edge.
- As a source of *predictions* on large Indian stocks over 1-63 days, its
  patterns add nothing measurable to a momentum and low-risk model.
- Where it says something specific and testable, it is more often wrong than
  right: breakouts, climaxes and the bullish engulfing.

## 8. Graveyard (tried and dropped, all reported above)

- Twenty-seven confirmatory event claims: 1 confirmed but too small to trade, 1 contradicted, 25 not supported.
- Six claims were too rare to test, and six more were underpowered.
- Thirty-one TA features: none passed the false-discovery control in DISCOVERY.
- The 12-feature TA block in the model.
- R3 (the gated block) was never run, because nothing passed the gate.

## 9. Limitations

- **Survivorship:** today's 74 constituents. This flatters long-side reversal
  and breakout patterns, so the true results for the book's claims are, if
  anything, worse than reported.
- **NSE closes** are a 30-minute volume-weighted average, not the last trade.
  This blurs candle bodies and shadows, so the candle tests are of the book's
  rules applied to the data that is available.
- **One market, large caps, daily data.** The book's intraday rules (p41, p102,
  p120-124) and futures rules were not testable.
- **Yahoo data:** prices are auto-adjusted, with no split/bonus calendar. Opens
  more than 20% from the prior close and repaired bars were masked instead.
- **The hold-out is short:** about 47 months. Its event estimates have wide
  intervals.
