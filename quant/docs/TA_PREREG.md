# Pre-registration: testing the NSE Technical Analysis Module

This file fixes, **before any return was computed**, how the claims of the NSE
NCFM *Technical Analysis Module* are tested on Indian stocks and what it takes
for any of them to enter the model. It was committed before the event-study,
feature-IC and model stages were run. The git history shows the order.

The full design, written by a separate planning agent, is in
`docs/ta_notes/plan_validation.md`. The integration design is in
`docs/ta_notes/plan_integration.md`, and a red-team review of both is in
`docs/ta_notes/plan_review.md`. This file is the binding, implemented subset.
Where it differs from the design, the deviation is listed in section 7.

## 1. Frozen inputs

| Item | Value |
|---|---|
| Universe | `india`: 74 NSE names (today's constituents, so survivorship applies), benchmark NIFTYBEES.NS |
| Data | One Yahoo download of O, H, L, C and V (`auto_adjust=True`), cleaned with `clean_ohlcv` and `sanitize_ohlc`. The snapshot hash is printed by every stage. |
| Parameters | `quantmodel/ta_params.py`, hash printed by every stage. Every value is either from the book (page cited) or chosen before testing. |
| Code | `quantmodel/technical.py` (detectors and features) and `quantmodel/ta_study.py` (statistics) |
| Seed | 20261207 |

## 2. Samples

| Sample | Rule |
|---|---|
| Warm-up | An event needs 302 trading days of the stock's history |
| DISCOVERY, events | Signal date `s` with exit date `s + h*` on or before 2022-12-30 |
| HOLD-OUT, events | `s` on or after 2023-01-01 |
| DISCOVERY, model | Prediction month ends up to 2022-11 |
| HOLD-OUT, model | Prediction month ends from 2022-12 |

The hold-out is looked at once, by `ta_study unseal`, after every DISCOVERY
decision has been committed. It is fresh only for the TA tests: the baseline
model's 2020-26 IC was already published in `docs/RESULTS.md`.

## 3. Events

**Eligibility.** An event is dropped, and counted, if its signal bar or entry
bar is masked. A bar is masked if any of these hold:
- it was repaired, or is the day after a repair;
- its range is zero, or its volume is zero or missing;
- it opens more than 20% from the prior close;
- it is a circuit-limit lock: a close within 0.15 points of ±5, 10 or 20% that sits at the day's high (up days) or low (down days).

**Cooldown.** A repeat of the same detector in the same direction and stock
within `h*` days is ignored.

**Returns.**
- Entry is at the next open, `r_h = C[s+h] / O[s+1] − 1`.
- Excess return subtracts the leave-one-out mean of the universe on the same window.
- Matched abnormal return: `a = direction × (excess − mean excess of same-date controls)`.
  - Controls share the event stock's same-date `ret21` tercile and its trend sign (`C > SMA200`).
  - If fewer than 2 such controls exist, the `ret21` tercile alone is used.
  - The result is flagged "weak match" if more than 30% of a detector's events need that fallback.

**Primary horizon `h*` and family per detector (fixed):**

| Family | Detectors | h* |
|---|---|---|
| A, candles (Ch.2) | hammer, inverted hammer, hanging man, shooting star, bullish/bearish engulfing, piercing, dark cloud, bullish/bearish harami (and cross), morning/evening star, doji top/bottom | 5 |
| B, patterns and gaps (Ch.3) | 63-day valid breakout | 21 |
| | double top/bottom, head and shoulders (and inverse) | 21 |
| | rounded top/bottom | 63 |
| | breakaway, runaway and exhaustion gaps; island | 10 |
| | common gap | 5 |
| E, indicators (Ch.4) | RSI re-cross of 30/70, stochastic cross in 20/80 | 10 |
| | MACD signal cross; RSI, MACD and MFI divergences | 21 |
| F, trading rules (Ch.7) | climax volume | 21 |
| | first sharp dip | 10 |
| G, Dow/Elliott proxies (Ch.6) | breakout after a higher low (wave-3 proxy), pullback-resume in an uptrend (wave-4 proxy), wave-5 exhaustion | 21 |

Every horizon in {1, 5, 10, 21, 63} is reported. Only `h*` is inferential.

**Power classes** (from the census, before any return):

| Class | Requirement | Treatment |
|---|---|---|
| Confirmatory | At least 200 DISCOVERY events, 60 event-months and 30 stocks, with no year holding more than 25% of events | In the FDR family |
| Underpowered | 100-199 events | Estimate shown, never gates |
| Untestable | Fewer than 100 events | Count only |

**Statistics.**
- Event-weighted mean of `a`, with a month-clustered t (df = months − 1).
- p-value one-sided in the book's direction.
- Benjamini-Hochberg at q = 0.10 within each family, over confirmatory detectors.

**Verdict, applied in this order:**

| Verdict | Condition |
|---|---|
| NOT SUPPORTED | Fails BH |
| KNOWN-FACTOR | The characteristic-adjusted `a_resid` has t < 1.65. It is the residual of a same-date OLS of excess return on ranks of `ret_1m`, `mom_12_1`, `trend_200`, `rsi_14`, `dist_52w_high`, `vol_63` and `dollar_vol_63`, fitted on non-event stocks. |
| ENTRY-SENSITIVE | Close-entry `a` has the other sign |
| PLACEBO-EQUIVALENT | The real mean is not above the 90th percentile of 200 random-date placebo sets (same stock, same year, same direction), or the same events lagged 63 days have \|t\| ≥ 2 |
| UNSTABLE | Opposite signs in 2007-14 and 2015-22 |
| SUPPORTED | Otherwise; "NOT TRADEABLE" if `a` is below the 40 bps round trip |

CONFIRMED needs SUPPORTED in DISCOVERY and the same sign in the HOLD-OUT.

## 4. Features and the model

**TA block for run R2** (fixed; 12 features, no selection):
- `clv_21`, `candle_net`, `gap_signal`, `breakout_state`, `reversal_pattern_score`, `retr_depth`;
- `dow_state`, `er_63`, `macd_hist_pct`, `bb_width_pctile`, `div_score`, `updown_vol_63`.

Event-state features (`candle_net`, `gap_signal`, `breakout_state`,
`reversal_pattern_score`, `dow_state`, `div_score`) enter unranked. The rest
are ranked across stocks like the 17 existing features.

**Feature residual IC** (DISCOVERY month ends):
- Spearman IC of the residual after OLS on the 17 ranked base features, Newey-West(1) t, BH q = 0.10 over all 30 TA features.
- "Gated" means:
  - BH-significant;
  - the same sign in 2010-15 and 2016-22;
  - with the feature lagged one day, the residual IC keeps at least 70% of its value.

**Walk-forward runs.** These use an unchanged `Config`: an 8-year window, quarterly refit, 21-day purge plus 5-day embargo, seed 7 and the ML score.

| Run | Features |
|---|---|
| R1 | the 17 existing features (baseline) |
| R2 | 17 + TA block |
| R4 | 17 + TA block, each TA column permuted across stocks within each date (placebo) |
| R3 | 17 + gated features (at most 6). Run only if the gated set is non-empty and differs from the block; judged mainly on the hold-out. |

No other run is allowed.

**Acceptance (ADOPT) requires all of:**
1. DISCOVERY paired IC gain over R1: mean `d ≥ 0.005`, Newey-West t ≥ 2.0 (R3: t ≥ 2.5).
2. R2 beats R4 with paired t ≥ 1.65.
3. Mean `d > 0` in each of 2010-14, 2015-19 and 2020-22.
4. HOLD-OUT mean `d ≥ 0`, and 2020-26 mean `d > 0`.
5. Portfolio from saved predictions, 20 bps costs: Sharpe and after-tax CAGR not lower, in both the risk-overlay and the fully invested variants.

ADOPT adds the block to the default features. REPORT-ONLY (criteria 1-3 met,
4 or 5 failed, or an event claim is SUPPORTED) puts the signal in the `analyze`
checklist without model weight. Otherwise REJECT. The book's weights
(`BOOK_WEIGHTS`) are not changed by this study.

## 5. What is reported regardless

- Every detector's row, including the failures.
- The census.
- Every feature's IC.
- Every run.

## 6. Known biases stated in advance

- **Survivorship:** today's constituents only. This flatters bullish reversal patterns bought after weakness.
- **NSE closes:** these are a 30-minute volume-weighted average, not a last trade. That distorts candle bodies and shadows, and is why entry is at the next open.
- **Corporate actions:** the dividend back-adjustment changes historic price levels.
- **Index-level claims** (Dow confirmation, market breadth) have few independent episodes and are descriptive only.

## 7. Deviations from the full design (`plan_validation.md`), decided before testing

| Design | Implemented | Why |
|---|---|---|
| Four-level matching ladder including volatility and liquidity | Two levels (`ret21` tercile × trend, then `ret21`). The volatility and liquidity control moves to the characteristic-adjusted residual. | 74 stocks make the four-way cells mostly empty |
| p = max(cluster p, block-bootstrap p) | Month-clustered t only | Time; the clustered t is the more conservative of the two in the synthetic null run |
| 1,000 placebo sets; P1 reversed context and P3 placebo levels | 200 sets; P2 and P4 only | Run time. P3 Fibonacci placebos are reported as a descriptive study if time allows. |
| Split, bonus and ex-dividend masks from `yfinance.actions` | Not applied; opens more than 20% from the prior close are masked instead | One extra download per ticker, and the 20% mask catches the large ones |
| Detector-specific families (A01-G10, 118 hypotheses) | 39 detectors in 5 families | Same claims, grouped by detector instead of by sentence |
| Fibonacci retracement, S/R zones and Dow state as event claims | Tested as features (`retr_depth`, distances to zones, `dow_state`) through the residual IC | They are states, not dated events |
