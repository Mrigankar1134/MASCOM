# Red-team review: TA layer (`technical.py`, `ta_params.py`, both plans)

**No look-ahead found in `technical.py`, but three event rows are tested with the wrong sign and one feature is effectively dead.** The two plans also disagree on almost every pre-registered parameter.

The tree moved while I reviewed: `docs/TA_PREREG.md`, `quantmodel/ta_study.py` and `tests/test_ta.py` landed in 96c10d9. I skimmed those only where they affect a finding. Line numbers are for `technical.py` at HEAD 3089e2b (lines up to 1127 unchanged).

What I ran, in memory on synthetic OHLC with no files written:
- Truncation at 3 cuts (15 x 1800): all 30 features and every `all_events` row matched exactly.
- Scale invariance: passed.
- A 74 x 5000 stress run with late listings and repaired bars: no crash, no infinities.

Counts quoted below come from that synthetic run, so they indicate shape, not real NSE frequencies.

## 1. Look-ahead and survivorship

**Detectors (all causal):**
- **Zigzag (207-227):** confirmed on bar t from `close[t]`, `theta[t]` and `rmax_p < t`; the opposite extreme is reset from bars at or before t. Wart: in mode 0 the first data bar can become a pivot.
- **`pivot_state` (256-268):** writes at `confirm_pos`, then forward-fills.
- **`fib_retracement` (298-302):** the running high is `max(h[p:t+1])`, then incremental.
- **`sr_features` (360):** uses `cp <= t` and ATR and close at t.
- **`gaps` (468-471):** the fill search runs forward and stores `filled_on` on the gap-day row (476). No consumer uses it early:
  - `all_events` drops it (1119);
  - `islands` and `gap_signal` ignore it;
  - `gap_unfilled` zeroes from `idx >= filled_on` (1067), which is known at that close.
  - It is still a trap for any later filter or "hindsight label" study. Return fills as a separate table.
- **`rounded` (713-714):** the window ends at t. The 5-day grid is anchored to array row 0, so shifting the data start by 2 days left 0 of 72 events in common. Backtest and live `analyze` will disagree.
- **`elliott_proxies` (798-806, 810-812, 826-836):** every loop starts at `confirm_pos` and stamps the event at `u`.
- **`first_sharp_dip` (899-901):** uses `run.shift(5)` and a trailing 21-day max shifted by 1.

**Leaks outside `technical.py`:**
- `data.py:228-236`: bad-tick repair uses the next 1-3 closes, so the cleaned bar is hindsight. Mask it plus the next 3 bars.
- `data.py:242-247`: genuine one-day falls beyond 35% are back-adjusted away, which trims the left tail.
- `data.py:296`: opens are rewritten using the same day's close, which alters `overnight_21` and gap detection on real gap-and-fade days.

**Survivorship:**
- The universe is today's constituents (`universes.py:4-5`), and `data.py:94` drops short histories.
- TA_PREREG section 6 says this flatters only bullish reversals after weakness. It also flatters breakout and trend longs.
- The hold-out has the same bias, so it does not cure it.

## 2. Correctness bugs

1. **`gap_unfilled` is nearly dead (1065-1069).** The mask zeroes every nonzero value from the first fill date onward, including later, different gaps. Coverage was 0.3% of cells at 74 x 5000, and about half the correct value on a short sample.
2. **Wrong sign on three event kinds.** `ta_study` tests one-sided along `direction`, which is the opposite of the book for these:
   - `climax` (881) is signed by the day's move; the book says big volume kills moves (p163).
   - `gap_exhaustion` and `gap_common` (472) are signed by the gap; the book says they reverse or fill (p71-74).
3. **`islands` has no isolation check (489-497).** Any opposite gap within 10 bars qualifies; 4 of 19 were true islands.
4. **Candle trend context is off by one bar.**
   - Two-bar patterns (539-546) use `down`/`up`, which include the first pattern bar.
   - Haramis and stars (548-561) use `down2`/`up2` where the first bar is t-2.
   - `down3`/`up3` (520) are computed and never used.
5. **`distribution_days` uses strict `<` (151).** The book (p75) and both plans say "no price appreciation", i.e. `<=`.
6. **Literals outside `TAParams`, so the hash does not cover them.** This makes `test_params_hash_changes_with_any_value` false assurance. They include:
   - breakout wait 10 (407); double window 42 and lookback 126 (617, 625); H&S window 30 (679);
   - rounded 126 / R² 0.6 / every 5 (697, 721); divergence 10-60 and 1% (741); island 10;
   - gap class 3 ATR / 2.5 ATR / 1.5 sigma (456-463); Elliott 63 (798, 830);
   - climax 63/40/2 sigma (876-877); dip 2 ATR/5/63/21 (899-901); warm-up 252 (1098); caps 3 and 5 (1038-1040).
7. **Repeat firing inflates decayed sums.**
   - `pullback_resume` (812) re-fires whenever the close-above-5-day-high condition flips: 44% of events fell within 10 calendar days of the previous one.
   - Breakouts: 48% within 21 days.
8. **Score composition is not what the names say.**
   - `osc_event_score` is 62% stochastic crosses.
   - `reversal_pattern_score` is about 75% `rounded` (737 events against 243 double and H&S).
   - `div_score` counts RSI, MACD and MFI on the same pivot pair.
   - `candle_net` includes doji and dark cloud, contrary to integration section 1.
9. **Gap classes.**
   - Breakaway needs a 20-day range of at most 2.5 ATR (460): 1 of 1,232 gaps qualified.
   - Exhaustion drops two registered conditions.
   - "Common" means "everything else".
10. **Volume is read on the wrong bar.**
    - Double bottoms and inverse H&S test bar `u`, which is the third close under the time filter (633-636, 686-689).
    - Candles always use bar t-1 (577), which is wrong for engulfing, piercing and stars.
11. **H&S (670):** tolerance is 10% of head height, far stricter than the validation plan's 10% of head price. There is no `L2 < H1` check and no invalidation.
12. **`rounded` (729, 735):**
    - tops require inverted-U volume, which the book does not say;
    - any window with one NaN volume is skipped, and repaired bars have NaN volume (`data.py:104`);
    - `vol_confirmed` is hard-coded True.
13. **Zones:** singleton zones are allowed (validation wants at least 2 pivots). An empty pivot table gives NaN (348-349) but no pivots in the window gives 10 (362).
14. **Two RSI definitions:** `technical.rsi` returns 100 when there are no down moves (51); `features._rsi` returns NaN.

**Pandas pitfalls.** Bool `.shift(k)` without `fill_value` (533-561) gives object dtype with NaN. It works on pandas 3.0.5 only through `fillna(False)` at 574. Use `fill_value=False` throughout.

**Dead code:** 208 (0.05 fallback), 520, 637 (`if False`), 891 and 906, 1059-1061, unused `sr_zones` fields, and `obv`/`cmf`/`williams_r` as features.

**Speed is not a blocker.** At 74 x 5000:
| Step | Time |
|---|---|
| Full block, month-end zones | 14 s |
| `sr_features` daily | 30 s |
| `all_events` | 10 s |
| Gap fill scan | 0.8 s |

**Stale plan facts.** `model.py:118` already takes `features`, and `output/backtest_india_predictions.csv` exists (integration line 9 says `output/` is empty).

## 3. Contradictions and one reconciled value each

| Item | Integration / code | Validation | Use | Why |
|---|---|---|---|---|
| Prereg file | TA_PREREGISTRATION.md (`ta_params.py:8`, `technical.py:956`) | TA_PREREG.md | TA_PREREG.md | It exists; fix the two references |
| Module, tests, cleaner | `technical.py`, `clean_ohlcv` | `ta_detectors.py`, `clean_ohlc`, `synthetic_ohlc` | The implemented names | Already in code |
| Zigzag k | 2 / 4 ATR | 3 / 6 ATR | 2 / 4 | Hashed; more pivots; 3 / 6 becomes a sensitivity |
| Divergence pivots | Zigzag | PF5 fractal | Zigzag | One pivot engine; PF5 is unbuilt |
| Candle context | Sign of the 10-day change | z beyond ±0.5 sigma | z ±0.5, added to `TAParams` | Sign-only calls half of all days a "downtrend" |
| Breakout | 63-day high channel, 3% or 3 days | 55-day close, RV ≥ 1.5 | 63-day | Hashed; volume stays a flag |
| Double top | Depth ≥ 10%, void above max(P1, P2) | Depth 10-20%, 21-126 days, void at 1.03·P1 | ≥ 10%, void above max(P1, P2) | p65 says "at least 10%"; 20% is a norm |
| Double-bottom volume | Hard filter | Not required | Flag only | The book requires it only for inverse H&S (p58) |
| H&S window / tolerance | 30 days / 10% of height | 42 days / 10% of head price | 42 days / 10% of head price | Matches the double window; height rule gives almost no events |
| Rounded window | 126 | 84 | 126 | Coded; the book gives none |
| First dip | 2 ATR[t], 21-day gap | 2.5 ATR[t-6], 63-day gap | 2.0 ATR[t-6], 63-day gap | Reader's value; lagged ATR avoids self-inflation |
| Climax | 3x (params) | RV ≥ 2 in section 0.2, 3x in F06 | 3x of the 50-day median | 2x belongs to the exhaustion gap |
| Decay | tau 5/10/21, age 21/42/63 | tau 10 (15), age 42 | 5/10/21 | Hashed |
| `retr_depth` | (Hrun − C)/(Hrun − low) | (C − L)/(H − L), opposite sign | Coded form | Defined on a running leg |
| `dow_state` scale | Major | Swing | Major | The book says to ignore minor trends |
| Primary block | Core 14 (then full 30) | 12, including `er_63` | TA_PREREG's 12 | Fewest columns; but `er_63` is not in `technical.py`; move it there |
| Runs | A, B, C, D | R1-R4 | R1, R2, R4 (R3 if gated) | D is adaptive |
| Paired-t bar | 2.24, Bonferroni | 2.0 / 2.5, "Holm" | 2.24 for both | Two looks; 2.0 with Holm is inconsistent |
| Portfolio criterion | Not a criterion | Δ Sharpe and Δ CAGR ≥ 0, both variants | Guard-rail: fail only if the 90% interval is wholly below 0 | Δ ≥ 0 is a coin flip |
| Event bar | \|t\| ≥ 3 and global BH; 100 events / 36 months | Per-family BH; 200 / 60 / 30 | 200 / 60 / 30; two-sided global BH at q = 0.10 | See section 4 |
| Entry / horizons | Close; includes h = 3 | Next open; {1, 5, 10, 21, 63} | Next open; no h = 3 | The NSE close is a 30-minute VWAP |
| Hold-out | 2023-26 and 2020-26 shown in every run | Sealed, one look | Sealed | The integration rule peeks |
| Sub-periods | Mixed | 2007-14 / 2015-22; 2010-15 / 2016-22; 2010-14 / 15-19 / 20-22 | Events: start-2014 / 2015-22. All IC tests: the three-way split | One convention |
| OHLC holiday fill | Filled and flagged | Never filled | Filled and flagged, treated as a bad bar | Keeps the 17 baseline features identical |
| `BOOK_WEIGHTS` | Three candidates gated | Unchanged | Unchanged | Avoids a second adoption path |

## 4. Statistical design

- **Multiplicity.** The validation plan has 132 tests plus 19 features. Per-family BH at q = 0.10 over 8 families gives no overall control. TA_PREREG then cuts this to 39 detectors in 5 families, but several one-sided directions are wrong (section 2, item 2). "CONTRADICTED" needs two-sided p-values, and mixing one- and two-sided p in one BH family is invalid. The 3,500-row all-tests file invites cherry-picking.
- **Dropped safeguards.** TA_PREREG drops the block bootstrap and placebos P1 and P3. A month-clustered t alone understates the standard error at h = 63, where windows span three clusters. It affects `rounded` (h* = 63).
- **Power, events.**
  - At h = 21 the abnormal SD is about 8%, so 200 events give a standard error near 0.57%. Only effects of about 1.4% per event are detectable.
  - Synthetic counts over the full span, before cooldown: H&S 80, inverse H&S 18, double bottom 33, true islands 4, breakaway 1, exhaustion 22. Expect these to be UNTESTABLE.
  - `reversal_pattern_score` nonetheless feeds R2.
  - Hold-out "same sign" with 50 events has about 50% power, so CONFIRMED is close to a coin flip for true effects.
- **Power, model.** The monthly IC SD is about 0.145. If R1 and R2 ICs correlate 0.8, SD(d) is about 0.09 and the standard error over 154 months is about 0.007. Then t = 2.24 needs d of about 0.016, roughly 40% of the baseline IC. The plan's 0.06 is a guess; measure SD(d) from R1 against R4 first.
- **Conjunction of sub-period signs.** Three sub-period signs plus the hold-out sign pass only about 45% of the time at a true d of 0.01. The hold-out alone (47 months, standard error about 0.013) barely discriminates.
- **Placebo.** R4 is a single permutation draw, so criterion 2 is noisy. `mkt_state` is constant within a date, so it is unaffected by the permutation.
- **Peeking.**
  - The seal is a CLI stage name, not a hard cutoff.
  - `load()` reads the full snapshot, and `cli backtest` prints 2020-26 IC for any run.
  - `unseal` can be rerun.
  - The baseline's 2020-26 result is already known, and the hold-out is burnt after Stage 4.
  - The integration decision rule uses 2023-26 directly.

## 5. Book mis-citations

- **RSI ranges.** "Bull 40-80, bear 20-60" (`technical.py:172`, validation E17, integration section 5.6) is not the book. p99-101 give 70/40 and 60/30.
- **"Absolutely required".** This is p58, not p59 (`technical.py:650`).
- **"Volume more important" for double bottoms.** This is p67, not p68 (`technical.py:596`). The book says "ideally" (p66) and does not make it mandatory.
- **3% / 3-day filter.** p66 says "might require", for a double-top support break only. Applying it to channels and necklines is the reader's generalisation (`technical.py:390`).
- **2x volume.** p74's "almost doubling" is one exhaustion-gap anecdote. Validation section 0.2 cites it as a climax threshold.
- **Six to eight stocks.** p167 says "to follow", i.e. a watch-list. Both plans test it as holdings (`top_n`).
- **Indispensable rules.** Integration section 1 says the three rules (p142-143) filter the proxies. Only `L2 > L0` is implemented.
- **Wave-2 range.** 0.786 is not in the book; p148 gives 50% or 61.8%.
- **Holy grail.** p170 defines it, but p163 says "Don't seek the Holy Grail". Quote both.
- **Rounded tops.** p70 describes U-shaped volume for bottoms only.
- **Islands.** The book's island is an exhaustion gap followed by an opposite breakaway gap (p74); the code uses any two gaps.
- **Not from the book but cited as such:** the 25-day distribution count (the book gives only the definition, p75), `overnight_21` ("p70"), and the 21 v 126 volume trend ("p136").
- **2-5% loss.** p162 is ambiguous between loss per trade and loss of equity. Both plans assume equity.

## 6. Prioritised fixes

**Blockers (before any real-data return)**
1. Flip `direction` to the book's prediction for `climax`, `gap_exhaustion` and `gap_common`, or test them two-sided.
2. Rebuild `gap_unfilled` per gap: active from the gap date to min(fill − 1, gap + 42).
3. Add the isolation test to `islands`: `min L[a..b-1] > max(H[a-1], H[b])`, and its mirror.
4. Fix the candle context: use `down2` for two-bar patterns, `down3` for haramis and stars, and the z ±0.5 rule.
5. Move every literal in section 2 item 6 into `TAParams`, then re-hash and commit before the census.
6. Make the seal physical: truncate data at 2022-12-30 for stages 1-3, and make a second `unseal` raise.
7. Reconcile the table in section 3 into TA_PREREG.md, and fix the two stale filename references.

**Important**
8. Add a cooldown inside the feature scores for `pullback_resume` and `breakout`.
9. Take `rounded` out of `reversal_pattern_score`, or rename it; drop doji and dark cloud from `candle_net`; use one divergence per pivot pair.
10. Redefine breakaway with a trailing own-percentile range; make double-bottom volume a flag; read volume on the correct bar.
11. Anchor the `rounded` grid to calendar weeks, or evaluate daily.
12. Use two-sided p-values with one global BH; restore the block bootstrap for h ≥ 21.
13. Estimate SD(d) from R1 against R4 before R2, and state the detectable d; run 3 permutation seeds if budget allows.
14. Mask the 3 bars after a repaired tick; log crashes beyond 35% as exclusions, not adjustments.
15. Change `distribution_days` to `<=`; unify RSI; use `fill_value=False` on all bool shifts.

**Nice-to-have**
16. Delete the dead code (208, 520, 637, 891/906, 1059-1061).
17. Drop the first-bar pivot; require at least 2 pivots per zone; make the no-zone value consistent.
18. Correct the citations in section 5.
19. Give synthetic volume a correlation with |return| so gap and climax paths get exercised.
20. Vectorise the gap fill scan.
