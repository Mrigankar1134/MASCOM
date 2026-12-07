# Pre-registered validation protocol: NSE NCFM Technical Analysis claims inside `quantmodel` (India)

Status: design only; no files were edited and nothing was run. All four reader notes and the listed code and docs were read in full. Every parameter below is fixed now. "Book" means a value printed in the workbook; "PR" means a pre-registered default chosen here because the book gives none.

Code facts the protocol relies on (verified by reading):
- `PriceData` holds only `close` and `volume`; `clean_prices` repairs closes only; `synthetic_prices` has no OHLC.
- `build_panel` ranks every feature cross-sectionally and requires `raw_mom_12_1`.
- `walk_forward_predict` and `fit_latest` use the module-level `FEATURES`, so they need a `features: list[str]` argument.
- `run_backtest(predictions=...)` reuses saved forecasts, so portfolio variants cost no model run.
- IC is Spearman of `ml_score` against `panel["fwd_ret"]` per month end.
- `/home/user/MASCOM/quant/output/backtest_india_predictions.csv` exists.

---

## 0. Frozen global definitions

### 0.1 Sample, sealing, stages

| Item | Value |
|---|---|
| Universe | `india` (74 names), benchmark `NIFTYBEES.NS`; index pair for Dow confirmation: NIFTY 50 vs NIFTY Midcap 50 (already loaded for the regime report) |
| Data snapshot | One `yf.download(auto_adjust=True)` call returning O, H, L, C, V; saved once with its SHA-256 in the results manifest. All stages use this snapshot. |
| Warm-up | First eligible signal date is the 303rd trading day (252 + 50 + 1) |
| DISCOVERY (events) | Signal date `s` with `s+63` trading days ≤ 2022-12-30 |
| EMBARGO | Signals whose 63-day window straddles 2022-12-30 are dropped from both sets and counted |
| HOLD-OUT (events) | `s` ≥ 2023-01-02, window complete |
| DISCOVERY (model) | Prediction month ends 2010-02 to 2022-11 (about 154 months) |
| HOLD-OUT (model) | Prediction month ends 2022-12 to the last with a complete 21-day label (about 47 months) |
| Seal | `HOLDOUT_START = 2023-01-01` is a constant. Every evaluation function raises if any exit date is on or after it, unless `unseal=True`. `unseal` is used exactly once, in Stage 4. |
| Bootstrap seed | 20261207 |

The hold-out is untouched for TA only: the baseline's 2020-26 IC has already been published in RESULTS.md. State this in the results.

Stages (each is committed before the next starts):
- **Stage 0:** commit this protocol as `docs/TA_PREREG.md`; record the commit hash in the results.
- **Stage 1:** build detectors and the pytest suite (section 5); produce the detector census. Counts only, no returns.
- **Stage 2:** event studies and feature ICs on DISCOVERY; placebos; FDR.
- **Stage 3:** model runs R1-R4 (section 4), evaluated on DISCOVERY.
- **Stage 4:** unseal the hold-out once; evaluate everything; write `docs/TA_RESULTS.md`.

Anything added after Stage 0 is labelled POST-HOC, excluded from FDR families and can never gate a feature.

### 0.2 Primitives (one definition project-wide)

- Bars: `B=|C−O|`, `R=H−L`, `US=H−max(O,C)`, `LS=min(O,C)−L`, `mid=(O+C)/2`; white `C>O`, black `C<O`.
- `ATR` = Wilder ATR(14). This replaces the readers' mix of ATR14 and ATR20.
- `σ20` = standard deviation of daily log returns over 20 days.
- `RV = V_t / median(V_{t−50..t−1})`. High volume: `RV ≥ 1.5` (PR). Climax: `RV ≥ 2.0` (book p74, "almost doubling").
- Short context `ctx10` (PR): `z = (C[t−1]/C[t−11]−1)/(σ20[t−1]·√10)`. Down if `z ≤ −0.5`, up if `z ≥ +0.5`, otherwise none.
- Long trend sign: `C > SMA200` (min 180 observations).
- Efficiency ratio: `ER63 = |C_t−C_{t−63}| / Σ|ΔC|` over 63 days.
- Index regime (causal, from NIFTYBEES): bull = `C>SMA200` and `SMA200_t > SMA200_{t−21}`; bear = both reversed; otherwise range.
- Candle shape thresholds (all PR, from reader 1):
  - small shadow ≤ 0.10R; small body ≤ 0.30R;
  - long body ≥ 1.5 × mean body over t−20..t−1;
  - doji `B ≤ 0.05R` and `R>0`;
  - rare doji: under 10% of the last 60 bars are doji.
- Pivots (causal; a pivot exists only from its `confirm_date`):
  - `ZZ-S` (swing): high confirmed on the first close ≤ `H_run·(1−θ_t)`, with `θ_t = max(0.05, 3·ATR_t/C_t)`. Lows are symmetric. Extremes are taken on H and L.
  - `ZZ-P` (primary): the same with `θ = max(0.10, 6·ATR/C)`.
  - `PF5` (divergences only): close-based fractal, `C_p = min/max(C[p−5..p+5])`, confirmed at `p+5`.
- Zones: `ZZ-S` pivots confirmed in the last 252 days (p52). Cluster greedily by price within `w = max(1%, 0.5·ATR/C)` (p50). A zone needs at least 2 pivots. Level = mean pivot price; strength = pivot count.
- Valid break (book p66): close beyond the level by 3%, or 3 consecutive closes beyond it. Dated on the first day the condition is true.
- Event decay for features: `dir·exp(−age/10)`, zero after 42 days (PR).
- Cooldown: after an event of detector D in stock i, further events of D in the same direction are ignored for `h*` days (the primary horizon of D).
- Bar masks:
  - `bad_bar` = `H==L`, or `V==0`, or any OHLC missing, or a bar touched by `clean_prices` (±1 day), or a split/bonus/ex-dividend date from `yfinance.actions`, or `|O_t/C_{t−1}−1| > 20%`.
  - `limit_bar` = `|C/C_prev−1|` within 0.15 points of 5%, 10% or 20% and (`C==H` for up, `C==L` for down).
  - No event may have its pattern bars, signal bar or entry bar masked. Masked candidates are counted in the census.

### 0.3 Evidence tiers

- **T1 confirmatory:** in an FDR or FWER family; exactly one primary horizon `h*` and one primary metric each.
- **D descriptive:** reported, no decision.
- **U untestable or not modelled:** listed in the graveyard with the reason.

Direction `dir` is +1 (book predicts outperformance), −1 (underperformance) or ± (book contradicts itself, two-sided test).

---

## 1. Consolidated claim register

Primary metric codes:
- **AR** = mean signed matched abnormal return at `h*` (section 2).
- **Δ** = difference of AR between two event sets.
- **FP** = first-passage hit-rate difference: +1 ATR in the predicted direction before −1 ATR against, within 21 days, against placebo.
- **MONO** = Spearman trend of AR across ordered terciles.
- **rIC** = mean monthly residual rank IC (section 2.9).

Flags: **S** = flattered by survivorship (long side after weakness); **O** = needs OHLC; **K** = known-factor alias (listed in section 6.5).

### Family A: candles (pp. 16-43). BH. `h* = 5` unless stated. All need OHLC.

| ID | Claim (pages) | Operationalisation (signal day `s`) | dir | Metric |
|---|---|---|---|---|
| A01 | Bullish reversal candles precede above-normal returns (21-39) | Union of A03-A08 events, first per stock per 5 days | + | AR (S,K) |
| A02 | Bearish reversal candles precede below-normal returns (22-36) | Union of A09-A13 | − | AR |
| A03 | Hammer (21-22) | ctx down; `LS≥2B` (book); `US≤0.10R`; confirmation `O[t+1]>C[t]` and `C[t+1]>O[t+1]` (book p22); `s=t+1` | + | AR |
| A04 | Inverted hammer (23-24) | ctx down; `US≥2B` (book); `LS≤0.10R`; `B≤0.30R`; confirmation `C[t+1]>O[t+1]`; `s=t+1` | + | AR |
| A05 | Bullish engulfing, "major reversal" (26-27) | ctx down; `C[t−1]≤O[t−1]`; `C[t]>O[t]`; `O[t]<C[t−1]`; `C[t]>O[t−1]`; `s=t` | + | AR |
| A06 | Piercing (29-30) | ctx down; long black `t−1`; white `t`; `O[t]<L[t−1]` (book p30, strict); `C[t]>mid[t−1]`; `C[t]<O[t−1]`; `s=t`. Loose `O[t]<C[t−1]` is secondary only. | + | AR |
| A07 | Bullish harami (33-34) | ctx down; long black `t−1`; white `t`, body inside the prior body; confirmation `C[t+1]>C[t]`; `s=t+1` | + | AR |
| A08 | Morning star (38-39, 43) | ctx down; long black `t−2`; `B[t−1]≤0.30R` with `max(O,C)[t−1]<C[t−2]`; white `t`; `C[t]≥mid[t−2]` (book); `s=t` | + | AR |
| A09 | Hanging man (22) | A03 shape; ctx up; confirmation `C[t+1]<C[t]` (PR); `s=t+1` | − | AR |
| A10 | Shooting star (24-26) | ctx up; `O[t]>C[t−1]`; `US≥2B`; `LS≤0.10R`; `B≤0.30R`; confirmation `C[t+1]<O[t+1]`; `s=t+1` | − | AR |
| A11 | Bearish engulfing (28) | Mirror of A05, ctx up | − | AR |
| A12 | Bearish harami (31-32) | Mirror of A07; confirmation `C[t+1]<C[t]` | − | AR |
| A13 | Evening star (35-36) | Mirror of A08; `C[t]≤mid[t−2]` | − | AR |
| A14 | Doji at a top is a reversal warning (40-42) | Doji at `t`; ctx up; long white at `t−1`; rare doji; `s=t` | − | AR |
| A15 | Doji at a bottom (42) | Mirror: ctx down, long black at `t−1` | + | AR |
| A16 | Confirmation improves reliability (21-41) | A03, A04, A07, A09, A10, A12 shapes: confirmed vs unconfirmed, **both entered at the open of `t+2`** so the confirmation bar's return is in neither arm | conf > unconf | Δ |
| A17 | Large volume strengthens the signal (22, 27, 30, 36) | A01 ∪ A02 events split at `RV≥1.5` on the pattern bar | hi > lo | Δ |
| A18 | Enhancements add strength (22-36) | Score 0-3 = [RV≥1.5] + [shadow or penetration above the event-type median, computed on a trailing 252-day window] + [opening gap in the pattern direction] | rising | MONO |
| A19 | Harami cross is less reliable than harami (34) | A07 ∪ A12 with a doji second candle vs a non-doji one | cross < plain | Δ |
| A20 | Doji is more reliable at tops than bottoms (42) | |AR(A14)| − |AR(A15)| in the signed direction | top > bottom | Δ |
| A21 | Doji matters only where doji are rare (41) | A14 ∪ A15 with rare doji vs the same context without the rarity condition | rare > common | Δ |
| A22 | Context is required (21-26) | Same shapes in the correct context vs the reversed context, scored with the correct-context direction | correct > reversed | Δ |
| A23 | Piercing ends a 6-15 day minor downtrend (29) | A06 events: P(no close below `L[t]` within 10 days) vs matched controls | + | FP-type rate |
| A24 | A bullish index helps stock signals (11) | AR(A01) in the bull index regime minus AR(A01) in the bear regime | + | Δ |
| A25 | Weekly and monthly engulfing (28-29) | A05 and A11 on completed calendar-month bars; `s` = month end; `h*=21` | signed | AR |

### Family B: support/resistance and chart patterns (pp. 46-70). BH. All need OHLC.

| ID | Claim (pages) | Operationalisation | dir | h* | Metric |
|---|---|---|---|---|---|
| B01 | Support holds (46-50) | First day `L ≤ level·(1+w)` for the nearest zone below, after 5 days entirely above `level·(1+2w)`. Compared with placebo levels (section 2.8). | + | 21 window | FP (S) |
| B02 | Resistance caps (48-50) | Mirror of B01 | − | 21 | FP |
| B03 | More touches means a more important level (52) | B01 ∪ B02 hold rate by zone-strength tercile | rising | 21 | MONO |
| B04 | Role reversal (51-52, 60) | After a valid break, on the first return within `w` of the level inside 20 days: P(fails to re-cross within 10 days) vs a placebo level at equal ATR distance | + | 10 | rate Δ |
| B05 | Valid upside break continues (48, 66) | Valid break above the nearest resistance zone | + | 21 | AR (K) |
| B06 | Valid downside break continues (47, 66) | Mirror of B05 | − | 21 | AR |
| B07 | The 3%/3-day filter plus volume makes a break more valid (54, 58, 66) | 2×2 of filter × `RV≥1.5` on zone crossings; primary contrast is (filter and volume) minus (neither) | + | 21 | Δ |
| B08 | Volume matters more for bottoms than tops (58, 67) | (hi − lo volume AR on upside breaks) − (hi − lo volume AR on downside breaks) | + | 21 | Δ |
| B09 | New-high breakout on volume (48, 112, 113) | `C_t > max(C_{t−55..t−1})`, `RV≥1.5`, first in 21 days | + | 21 | AR (K) |
| B10 | Breakdown on heavy volume is followed by a sharp decline (115) | `C_t < min(C_{t−55..t−1})`, `RV≥1.5` | − | 21 | AR |
| B11 | Double top is a reliable reversal (63-66) | P1 = `ZZ-S` high that is a 126-day high with a positive 126-day return. T = later confirmed low with `(P1−T)/P1 ∈ [0.10, 0.20]` (book). P2 = highest high after T, with `|P2−P1|/P1 ≤ 3%` (book) and 21-126 days after P1 (book: at least a month). Trigger: valid break of T. Void if `C > 1.03·P1` first. `s` = trigger. | − | 21 | AR |
| B12 | Double bottom (66-69) | Mirror of B11; troughs within 3%; rally 10-20%; at least 21 days apart | + | 21 | AR (S,K) |
| B13 | H&S top marks a major reversal (53-57) | Confirmed H1, L1, H2, L2; H3 = highest high after L2 (at least 5 days after). `H2>H1`, `H2>H3`; `|H1−H3|/H2 ≤ 10%` (PR); `L2<H1` (book); `C` at H1 at least 15% above `C` 126 days earlier (PR). Neckline through L1 and L2. Trigger: valid break of the neckline within 42 days of H3. | − | 21 | AR |
| B14 | Inverse H&S is "most reliable" (57-62) | Mirror of B13. Volume is mandatory (book p58): `RV≥1.5` on the trigger day. | + | 21 | AR (S) |
| B15 | Pooled bearish patterns | B11 ∪ B13 | − | 21 | AR |
| B16 | Pooled bullish patterns | B12 ∪ B14 | + | 21 | AR (S) |
| B17 | Measured-move targets are reached or exceeded (54, 63, 66, 68) | B15 ∪ B16: P(target hit before a return through the neckline by 1 ATR, within 63 days) minus the same barrier geometry at placebo dates (P2) | + | 63 | rate Δ |
| B18 | Neckline slope matters (53, 58, 59) | B13: down-sloping vs up-sloping; B14: up vs down | stated | 21 | Δ |
| B19 | The volume pattern improves reliability (54, 56, 63-64, 67) | B15 ∪ B16 split on a score: lower volume on the second or third rally (or decline) and `RV≥1.5` at the trigger | hi > lo | 21 | Δ |
| B20 | Rounded top and bottom (69-70) | Quadratic fit of log C over 84 days: curvature sign, vertex in the middle third, `R² ≥ 0.6`, completion by a close beyond the left-rim close (all PR) | signed | 21 | AR |

Realistic expectation: B13, B14, B18, B19, B20 and probably B11 and B12 will be UNDERPOWERED or UNTESTABLE in 74 names. The census decides.

### Family C: gaps (pp. 70-74). BH. All need OHLC.

Gap: up if `L[t] > H[t−1]` (book p70), with size `g = (L[t]−H[t−1])/ATR[t−1] ≥ 0.5` (PR). Down gaps mirror.

Ex-ante class at `t`, in priority order (all PR except where marked):
- **Exhaustion:** the 63-day return to `t−1` in the gap direction is at or above the stock's own trailing-252-day 90th percentile; `RV≥2.0` (book); `g≥1.0`.
- **Breakaway:** at `t−1` the 20-day high-low range over price is in the stock's own trailing-252-day bottom 30%; `C[t]` is beyond the prior 20-day extreme; `RV≥1.5`.
- **Runaway:** the 20-day return in the gap direction exceeds `1.5·σ20·√20`; not congestion; `RV≥1.0`.
- **Common:** `O` and `C` inside the prior 20-day high-low range and `RV≤1.0`.
- Otherwise unclassified.

Fill: first `u>t` with `L[u] ≤ H[t−1]` (book p71).

| ID | Claim (pages) | Test | dir | h* | Metric |
|---|---|---|---|---|---|
| C01 | Common gaps fill in days; breakaway gaps on volume do not (71-72, 74) | P(fill ≤ 10 days), common minus breakaway; Kaplan-Meier curves reported | + | 10 | rate Δ |
| C02 | Breakaway gaps continue (72) | AR in the gap direction | + | 21 | AR (K) |
| C03 | Runaway gaps continue (73) | AR in the gap direction | + | 21 | AR (K) |
| C04 | Exhaustion gaps reverse, "easiest to trade" (73-74) | AR against the gap direction, ex-ante class only | + | 5 | AR |
| C05 | Pooled volume-gap drift (70: earnings gaps) | All gaps with `g≥0.5` and `RV≥1.5`, in the gap direction | + | 21 | AR |
| C06 | Island clusters are "powerful reversals" (74) | Up gap at `a`, opposite gap at `b`, 1-10 days later, with `min L[a..b−1] > max(H[a−1], H[b])`; `s=b` | reversal | 10 | AR |
| C07 (D) | How much of the exhaustion edge is hindsight (74) | C04 with the hindsight label "filled within 5 days", shown beside the ex-ante result | | | descriptive |

### Family D: moving averages (pp. 81-89, 163, 168). BH. Close only.

| ID | Claim (pages) | Test | dir | h* | Metric |
|---|---|---|---|---|---|
| D01 / D02 | Price crossing above / below the MA is a buy / sell (87) | `C` crosses SMA50; persists one further day (book p88) | + / − | 21 | AR (K) |
| D03 / D04 | 200-day gives "excellent buy or sell signals" (88-89) | The same with SMA200 | + / − | 21 | AR (K) |
| D05 | A longer MA gives a more significant crossover (86) | Signed pooled AR for N = 20, 50, 100, 200 | rising in N | 21 | MONO |
| D06 | 5/20 double crossover (88) | Sign change of SMA5 − SMA20; signed pooled | + | 10 | AR |
| D07 | 20/100 (88) | As D06 | + | 21 | AR |
| D08 | 50/200 (86, 116) | As D06 | + | 21 | AR (K: the sign of `sma_50_200`) |
| D09 | 4-9-18 triple (88) | Alignment `4>9>18` first becomes true (or its mirror) | + | 10 | AR |
| D10 | A violation of a flat or turned MA is "fairly conclusive" (87) | D02 events: `SMA50_t ≤ SMA50_{t−10}` vs rising | flat more negative | 21 | Δ |
| D11 | The one-period filter reduces false signals (88) | Share reversed within 10 days: filtered vs unfiltered SMA50 crosses | filtered lower | 10 | rate Δ |
| D12 | A double crossover gives fewer whipsaws than a single MA (88) | Whipsaw rate: 5/20 vs price/SMA20 | double lower | 10 | rate Δ |
| D13 | MAs work when trending and are ineffective in ranges (84, 86, 111) | Monthly IC of the average rank of `trend_200`, `sma_50_200`, `mom_12_1` within the top and bottom same-date `ER63` terciles | trending > ranging | 21 | paired ΔIC |
| D14 | The 200-day MA is pivotal support (88, 168) | First `L ≤ SMA200·1.01` from above with SMA200 rising; FP against placebo lengths 170 and 230 | + | 21 | FP (S) |
| D15 | EMA and SMA differ very little (82) | IC of `trend_200` and `sma_50_200` rebuilt with EMAs; TOST equivalence, margin ±0.005 IC | equivalent | 21 | ΔIC |

Per-stock MA length tuning (pp. 14, 83, 85) is not tested. The lengths 89 and 150 appear only in the `ma_stack` reserve feature.

### Family E: oscillators (pp. 89-110, 124). BH.

Parameters:
- RSI14 Wilder (the existing `_rsi`).
- Stochastic %K(14) on H and L, %D = SMA3 (book).
- MFI(14) on typical price (period PR).
- MACD 12/26/9 (book), normalised by `C`.
- Bollinger 20 / 2σ (book), `ddof=0`.
- ADX Wilder 14; strong = `ADX>30` and `ADX_t > ADX_{t−5}` (book: 30 and rising).

Williams %R is an exact transform of %K (`%R = %K − 100`); it is not tested separately and a unit test asserts the identity.

| ID | Claim (pages) | Test | dir | h* | Metric |
|---|---|---|---|---|---|
| E01 | RSI crossing back above 30 is a buy (90, 99) | `RSI[t−1]<30`, `RSI[t]≥30` | + | 10 | AR (S,K) |
| E02 | RSI crossing back below 70 is a sell (90, 99) | Mirror | − | 10 | AR |
| E03 | The re-cross beats entering the zone (99) | E01 ∪ E02 vs the first day inside the zone | re-cross > entry | 10 | Δ |
| E04 / E05 | Prices correct from stochastic overbought / rally from oversold (94-95, 97) | %K crosses above 80 / below 20 | − / + | 5 | AR (O,K) |
| E06 / E07 | %K/%D cross in the zone (95) | %K crosses above %D with `min(%K,%D)[t−1]<20`; mirror above 80 | + / − | 5 | AR (O) |
| E08 / E09 | MFI 80 / 20 (107-108) | MFI crosses above 80 / below 20 | − / + | 10 | AR (O) |
| E10 | In an uptrend a dip to 40 is a buy (102, 112) | `C>SMA200` and RSI crosses below 40 | + | 21 | AR (S) |
| E11 | In an uptrend 70 is not a short (100, 102, 112) | `C>SMA200` and RSI crosses above 70 | + (continuation) | 21 | AR (K) |
| E12 | In a downtrend sell rallies to 60 (101-102, 112) | `C<SMA200` and RSI crosses above 60 | − | 21 | AR |
| E13 | In a downtrend oversold is not a buy (112) | `C<SMA200` and RSI crosses below 30 | − | 21 | AR |
| E14 | Oscillators work in ranges, not trends (90, 99) | Monthly IC of `−ret_1m` and `−rsi_14` (average rank) in the bottom vs top `ER63` tercile | ranging > trending | 21 | paired ΔIC |
| E15 | With ADX above 30 and rising, counter-trend signals fail (102) | Signed AR of E01, E02, E04, E05 pooled: weak ADX minus strong ADX | + | 10 | Δ |
| E16 | An RSI zone shift is an early trend-change signal (101-102) | Up: `RSI_t≥70` with `max RSI[t−126..t−1] ≤ 65`. Down: `RSI_t≤30` with `min RSI[t−126..t−1] ≥ 35` (PR). Signed pooled. | + | 63 | AR (K) |
| E17 (D) | RSI holds 40-80 in bull phases and 20-60 in bear phases (99-100) | Distribution of the 126-day RSI min and max by SMA200-slope sign | | | descriptive |
| E18 / E19 | MACD signal-line cross (104, 107) | Histogram crosses zero up / down | + / − | 21 | AR (K) |
| E20 | Crosses far from the zero line are best (104) | E18 ∪ E19 by tercile of `|macd/C|` against the stock's own trailing 252 days | rising | 21 | MONO |
| E21 | Centerline cross (105) | MACD crosses zero; signed pooled | + | 21 | AR (K) |
| E22 / E23 | MACD divergence is "most reliable, biggest moves" (105-106) | `PF5` lows `p1<p2`, 10-60 days apart, `C_p2<C_p1` and `MACD_p2>MACD_p1`; `s=p2+5`. Bearish mirrors on highs. The extra control arm is `PF5` lower lows (or higher highs) without divergence. | + / − | 21 | AR (S) |
| E24 / E25 | RSI divergence (91-93) | The same with RSI14 | + / − | 21 | AR |
| E26 | Stochastic and MFI divergence (95-98, 108-109) | The same with %D and MFI; signed pooled | + | 21 | AR (O) |
| E27 | Divergences are more reliable than crossovers (105-106) | AR(E22 ∪ E23) − AR(E18 ∪ E19), signed; event counts reported (the "least common" sub-claim) | + | 21 | Δ |
| E28 | Strong divergence beats moderate (92) | Moderate = `|C_p2/C_p1−1| ≤ 1%` | strong > moderate | 21 | Δ |
| E29 | MACD "most effective in wide-swinging markets" (104) vs "avoid in trading markets" (107) | AR(E18 ∪ E19) in the top vs bottom `ER63` tercile | ± | 21 | Δ, two-sided |
| E30 | A Bollinger squeeze precedes a big move (110) | Monthly Fama-MacBeth slope of `|21-day forward excess|` on `bb_width_pctile`, controlling ranked `vol_63` | + | 21 | slope t |
| E31 | Outside the band: continuation (110, point 3) or band as support/resistance (110, point 2) | First close above the upper band (or below the lower); signed by the breakout direction | ± | 10 | AR, two-sided (K) |
| E32 | A top outside the band followed by a top inside it means reversal (110, point 4) | `PF5` high `p1` with `C>upper`; next `PF5` high `p2` within 60 days with `C<upper`; `s=p2+5`; mirror | reversal | 21 | AR |
| E33 | Regime tool kit: buy oversold in bull markets, ignore it in bear markets (112) | AR(E01 ∪ E05), bull index regime minus bear index regime | + | 10 | Δ |
| E34 | Sell-crosses are more valid than buy-crosses in bear phases; overbought crosses are false in bull phases (113-114) | [signed AR(E07) − signed AR(E06)] in the bear regime minus the same in the bull regime | + | 5 | Δ |
| E35 | Elder impulse (124) | State +1 if `EMA13` and the MACD histogram both rise, −1 if both fall (13 is Elder's value, PR). Event = state turns ±1; signed pooled. | + | 5 | AR |

### Family F: volume (pp. 54-60, 75, 111-117, 132, 136, 163). BH. Close and volume only.

| ID | Claim (pages) | Test | dir | h* | Metric |
|---|---|---|---|---|---|
| F01 | Volume expands in the direction of the trend (132, 117) | `udvr_63 = log(ΣV on up-close days / ΣV on down-close days)` over 63 days | + | 21 | rIC |
| F02 | Volume confirms the trend (132) | Monthly IC of `mom_12_1` in the top vs bottom same-date `udvr_63` tercile | hi > lo | 21 | paired ΔIC |
| F03 | OBV gives advance warning off the bottom (112-113) | Month-end stocks with `(C−min126)/(max126−min126) ≤ 1/3`: top vs bottom tercile of `obv_slope_63 = (OBV_t−OBV_{t−63})/ΣV_63` | + | 21 | Δ (S) |
| F04 | OBV is late or useless at tops (112-114) | |effect of F03| minus |the mirrored effect at range position ≥ 2/3| | + | 21 | Δ |
| F05 | New highs on falling volume are weaker (132, 136) | First new 252-day closing high in 21 days: `mean V21/mean V126 < 1` vs ≥ 1 | falling worse | 63 | Δ |
| F06 | "Big volume kills moves" (163) | Day with `V ≥ 3 × median(V, 63)` and `|ret| ≥ 2σ20`, with the 21-day return to `t−1` in the same-date top (or bottom) decile in the same direction. Signed continuation, compared with the same conditions at `RV<1.5`. | climax lower | 10 | Δ |
| F07 | Distribution days (75) | Count of (`V_t>V_{t−1}` and `C_t≤C_{t−1}`) over 25 days | − | 21 | rIC |

### Family G: Dow, Elliott, Fibonacci (pp. 127-156, 163, 170). BH.

| ID | Claim (pages) | Test | dir | h* | Metric |
|---|---|---|---|---|---|
| G01 | A higher-high/higher-low trend persists (128, 132) | `dow_state` from `ZZ-S`: +1 if the last two confirmed highs and lows both ascend; −1 if both descend; else 0. Event = state change; signed. | + | 21 | AR (K) |
| G02 | Pullbacks end at Fibonacci ratios (147-148) | Depth `d=(H−P)/(H−L)` for a confirmed up-leg L→H followed by a confirmed low P>L. Mean share of depths within ±0.02 of {0.382, 0.5, 0.618} minus the mean share within ±0.02 of placebo {0.30, 0.44, 0.56, 0.70}. 0.236 is excluded because the zigzag floor censors shallow pullbacks. | + | n/a | share Δ |
| G03 | Fibonacci levels act as support (147) | First `L` inside a ±0.02 band during a pullback from a confirmed H; FP at book levels minus FP at placebo levels | + | 21 | FP Δ |
| G04 | Retracements beyond 61.8% fail (148, 150) | At confirmation of P: outcome = `C>H` within 63 days. Logistic on `d` over [0.45, 0.80] with a step `1[d>0.618]`. | step < 0 | 63 | step t |
| G05 | Wave-3 breakout (135, 154-155) | Confirmed L0, H1, L2 with `L2>L0` and `(H1−L2)/(H1−L0) ∈ [0.382, 0.786]`; first `C>H1` within 63 days of L2's confirmation | + | 21 | AR (K) |
| G06 | Wave 3 is 1.618 or 2.618 times wave 1 (148) | For G05 events with a later confirmed high H3: ratio `(H3−L2)/(H1−L0)`. Share within ±5% of {1.618, 2.618} minus the share within ±5% of {1.30, 2.00, 2.30, 3.00}, per band. | + | n/a | share Δ |
| G07 | "Holy grail": buy pullbacks in an established uptrend (150-151, 170) | `C>SMA200`, `SMA50>SMA200`, running retracement of the last confirmed up-leg in [0.236, 0.618], and `C_t > max(H_{t−5..t−1})`. Primary AR against the matched baseline; contrast against the same trigger outside an uptrend. | + | 21 | AR (S) |
| G08 | Wave-5 exhaustion (136, 152) | Confirmed high above the previous confirmed high, with lower mean volume on its up-leg; trigger = first `C` below the last confirmed low within 42 days | − | 21 | AR |
| G09 | "The first sharp dip always finds buyers" (163) | `max(C_{t−5..t−1}) − C_t ≥ 2.5·ATR[t−6]`, after 63 straight closes above SMA50 ending at `t−6`; first in 63 days (PR) | + | 10 | AR (S) |
| G10 | Corrections of 10% or more in an uptrend are temporary (42, 116) | First day the drawdown from the 252-day high is ≤ −10% with `C>SMA200` | + | 63 | AR (S) |
| G11 | Bottoms take longer than tops (68, 163) | Days with `C` within 5% of the pivot price in the 63 days before the pivot's confirmation: `ZZ-S` lows vs highs | lows longer | n/a | median Δ |
| G12-G14 (D) | Wave-rule frequencies; alternation; wave 5 ≈ wave 1; swing durations of 3 weeks to 3 months (129-130, 142-145) | Frequencies and distributions on mechanical pivots | | | descriptive |

### Family R: index and regime (single time series). Holm, α = 0.05.

| ID | Claim (pages) | Test |
|---|---|---|
| R01 | A 200-day cross on the index signals a correction; "bulls live above the 200 day" (89, 163) | NIFTYBEES 21- and 63-day forward return and realised volatility, above vs below SMA200; placebo lengths 170 and 230 |
| R02 | Dow signals are late (133) | Exposure switched by the index `ZZ-P` state vs the SMA200 rule: return, max drawdown, switches, lag |
| R03 | Index divergence warns (131-132) | NIFTY 50 at a 126-day high within 21 days while the Midcap 50 has none in 63 days: 63-day forward index return and drawdown |
| R04 | The overbought/oversold count imbalance anticipates a regime change (113-115) | Breadth = share of stocks with RSI>70 minus share with RSI<30; its 63-day change against the 63-day forward index return |
| R05 | An index RSI zone shift leads the MA signal (101) | Lead in days over the SMA200 cross; false-positive share |
| R06 | The one-day or 3% filter reduces regime whipsaws (88, 66) | The existing dial with and without the filter: switches, Sharpe, max drawdown |

All have 30 or fewer independent episodes. They are reported with the number of episodes. No change to `regime.py` is adopted unless Holm-significant; none is expected.

### Family H: risk rules (pp. 159-170). Holm, α = 0.05.

Evaluated on saved R1 predictions through `run_backtest(predictions=…)` with `score_mode="ml"`, fully invested, 20 bps. No model runs are spent.

| ID | Claim (pages) | Variant (fixed) | Metric |
|---|---|---|---|
| H01 | Stops limit loss to 2% of equity per trade (161-162) | Exit at the next open once `C ≤ entry·(1 − 0.02/w_i)`; hold cash until the next rebalance. Needs a daily exit path in `_simulate`. | Δ net Sharpe; Δ max drawdown and Δ after-tax CAGR reported |
| H02 | Breakeven trailing stop (161) | After a gain equal to the stop distance, the stop moves to the entry price | same |
| H03 | Reward/risk of at least 1.5 (150, 161) | Keep top-ranked names with `q90/|q10| ≥ 1.5`, filling down the list. Precondition: empirical coverage of [q10, q90] within 80% ± 5%, otherwise UNTESTABLE. | same |
| H04 | "Never more than 10% in a sector" (162) | `sector_cap = 0.10` | same |
| H05 | 6-8 stocks are enough (167) | `top_n = 8` | same |
| H06 | Long only above the 200-day (163) | Eligibility `C > SMA200` | same |
| H07 (D) | "The best systems are right 60-65% of the time"; five losses in a row (160-161) | Measured monthly hit rate and longest losing streak | descriptive |
| H08 (D) | Risk budget of `w × stop ≤ 2%` (162) | Share of positions where it binds | descriptive |

### Untestable or not modelled (graveyard section U)

- Intraday rules: TICK, last hour, "avoid the open", scalping, daily pivots, 12-2pm (120-124, 163).
- Open interest (9, 116) and tick volume (111).
- Discretionary Elliott counts, alternation, accumulation and distribution phases (130-145). Only the mechanical proxies G05-G08 are tested.
- "Price leads the economy by 6-9 months" (12).
- Per-security MA or MACD tuning (14, 83, 104).
- Dark cloud cover, kicking, triple top, point-and-figure, kagi: named but not defined.
- Price targets as forecasts, beyond B17.
- Commodity and FX examples.
- Unsourced statistics (60-65%, 70%, 90%).
- Index MFI: no index volume, and NIFTYBEES volume is ETF flow.

### Count of pre-registered inferential hypotheses

| Family | A | B | C | D | E | F | G | R | H | M (model, section 4) | Total |
|---|---|---|---|---|---|---|---|---|---|---|---|
| T1 tests | 25 | 20 | 6 | 15 | 34 | 7 | 11 | 6 | 6 | 2 | **132** |

In addition: family X, 19 candidate features (section 2.9), and 9 descriptive items (C07, E17, G12-G14, H07, H08, plus the E27 event counts and the G02 depth histogram).

---

## 2. Event-study design (to implement as `quantmodel/eventstudy.py`)

### 2.1 Event record

`Event(detector_id, ticker, signal_date s, direction ∈ {+1, −1}, inputs_last_date, attrs)`

Invariant: `inputs_last_date ≤ s`. Entry is at `s+1`.

### 2.2 Returns

- **Primary entry (next open):** `r_h(i,s) = C_i[s+h] / O_i[s+1] − 1` for h ∈ {1, 5, 10, 21, 63}. `h=1` is the open-to-close return of day `s+1`.
- **Robustness entry (close):** `C_i[s+h] / C_i[s] − 1`.
- **Excess:** `x_h(i,s) = r_h(i,s) − mean_{j≠i} r_h(j,s)`. The mean is leave-one-out over all universe stocks with unmasked entry and exit bars, on the same entry convention and window.
- **Signed:** `y = direction · x_h`.

### 2.3 Matched baseline (same date)

Cells are computed from the cross-section at `s` only:
- `ret21` tercile (`C[s]/C[s−21]−1`);
- `vol_63` tercile;
- trend sign (`C > SMA200`);
- liquidity half (`dollar_vol_63` against the same-date median).

Controls are stocks `j≠i` in the same cell on date `s`, with no event of the same family and direction in `[s−10, s]` and an unmasked entry bar.

With about 74 names the 36-cell design is sparse, so a fallback ladder is fixed now:
- L1: all four variables, at least 2 controls.
- L2: drop liquidity.
- L3: drop the trend sign.
- L4: `ret21` tercile only.

The level used is recorded per event. If more than 30% of a detector's events fall to L4, the result is flagged "weak match".

Matched abnormal return: `a = y_i − mean_controls(y_j)`, with `y_j` signed by the event's direction.

### 2.4 Characteristic-adjusted return (mandatory overlap check)

On date `s`, fit OLS over non-event stocks (at least 30) of `x_h` on an intercept plus the same-date ranks of `ret_1m`, `mom_12_1`, `trend_200`, `rsi_14`, `dist_52w_high`, `vol_63` and `dollar_vol_63`.

`a_resid = direction · (x_h(i) − x̂_h(i))`

The event stock is never in the fit.

### 2.5 Aggregation and standard errors

- Point estimate: `θ̂ = Σ_e a_e / N` (event-weighted).
- Month-clustered t (cluster g = calendar month of the entry date, G clusters): `V = G/(G−1) · Σ_g (Σ_{e∈g}(a_e−θ̂))² / N²`; `t = θ̂/√V`; df = G−1.
- Date-block bootstrap: circular moving-block bootstrap over the ordered list of all calendar months, including months with no events. Block length is 2 months for h ≤ 10, 3 for h = 21 and 6 for h = 63. B = 5,000. `p_boot = P*(θ̂* − θ̂ ≥ θ̂)`, one-sided.
- Decision p-value: `p = max(p_cluster, p_boot)`. It is one-sided in the book's direction, and two-sided for E29 and E31.
- Contrasts (Δ, MONO): stack the arms and compute the same statistics on the difference (Δ), or on the Spearman trend across terciles (MONO), bootstrapping months jointly.
- IC-type tests (D13, D15, E14, F01, F02, F07, family X): monthly series, Newey-West lag 1.
- Also reported: hit rate `P(a>0)`, median, 5% and 95% bootstrap bounds, and a calendar-time version with one observation per date.

### 2.6 Verdict rule for an AR claim

SUPPORTED in DISCOVERY requires all of:
1. FDR rejection (section 3) on the matched `a` at `h*` with next-open entry.
2. `a_resid` has the same sign with t ≥ 1.65. Otherwise the verdict is **KNOWN-FACTOR**.
3. Close-entry `a` has the same sign.
4. All placebos pass (2.8). Otherwise **PLACEBO-EQUIVALENT**.
5. The sign is the same in both halves of DISCOVERY (2007-14 and 2015-22).

### 2.7 Costs and tax

- Stand-alone trade: round trip = 2 × 20 bps = 40 bps. `net = gross signed excess − 0.40%`.
- Break-even one-way cost: `θ̂/2`, in bps.
- Stress case: 80 bps round trip.
- Bearish events in a long-only book are scored as an avoid or exit rule: the value is the avoided underperformance less 40 bps for exit and re-entry.
- STCG for long-side events: the mean absolute (not excess) net return, multiplied by 0.8 when positive.
- A claim is **TRADEABLE** only if `net > 0` with a lower 5% bootstrap bound above 0. Otherwise it is **SUPPORTED, NOT TRADEABLE**. It can still enter the model as a tilt, where the marginal turnover is measured in section 4.

### 2.8 Placebos (all run for every T1 AR claim, through the identical pipeline)

- **P1 reversed context.** The same shape or trigger in the opposite `ctx10` or trend context, scored with the original direction. Pass: `θ̂_real − θ̂_P1 > 0` at one-sided p < 0.10. A22 is this test at family level.
- **P2 random dates.** For each real event draw 20 pseudo-events: same stock, same calendar year, same `ret21` tercile and trend sign, at least `h*` days from any real event of that detector. Repeat for 1,000 placebo sets. Pass requires both:
  - the placebo-set mean of `a` has |t| < 2 (pipeline unbiased);
  - the real `θ̂` exceeds the 95th percentile of placebo-set means.
- **P3 placebo levels and parameters.**
  - Fibonacci levels: {0.30, 0.44, 0.56, 0.70} against {0.382, 0.5, 0.618}.
  - Fibonacci multiples: {1.30, 2.00, 2.30, 3.00} against {1.618, 2.618}.
  - Support/resistance: for each zone a pseudo-level at `level ± u·w`, `u ~ U(3, 6)`, on the same side of price, containing no pivot within `w`.
  - SMA200: lengths 170 and 230.
  - Pass: real minus placebo > 0 at p < 0.10.
- **P4 lagged signal.** Event dates shifted +63 trading days in the same stock. Pass: |t| < 2.
- **P5 synthetic null.** The pytest noise test of section 5.

### 2.9 Feature-level test (family X; month ends in DISCOVERY)

For each candidate feature f:
- raw IC = Spearman(f, `fwd_ret`) per month;
- residual IC (rIC): regress the same-date rank of f on the 17 existing ranked features by OLS, then take Spearman(residual, `fwd_ret`);
- report the mean, the Newey-West(1) t, the maximum |rank correlation| with any existing feature, and rIC with f lagged one trading day. The lagged rIC must keep at least 70% of the unlagged value, because the NSE close is not known until after the close.

Candidates (19).

**TA-FULL block (12 features, fixed now, no selection):**

| Feature | Definition |
|---|---|
| `clv_21` | 21-day mean of `(C−L)/(H−L)` |
| `candle_net_10` | Count of confirmed bullish minus bearish candle events (A03-A13) in the last 10 days; raw |
| `gap_signal` | Decayed sign of the last gap with `g≥0.5` and `RV≥1.5`; raw |
| `breakout_55_vol` | Decayed sign of the last B09 or B10 event; raw |
| `pattern_rev_score` | Decayed sign of the last B11-B14 trigger, with τ = 15 days; raw |
| `retr_depth` | `(C−L_last)/(H_last−L_last)` from the two latest confirmed `ZZ-S` pivots, clipped to [−0.5, 1.5] |
| `dow_state` | +1 / 0 / −1 as in G01; raw |
| `er_63` | Efficiency ratio over 63 days |
| `macd_hist_pct` | `(MACD − signal)/C` |
| `bb_width_pctile` | Percentile of the 20-day bandwidth in the stock's own trailing 252 days |
| `div_score` | Decayed sign of the last RSI or MACD divergence (E22-E25); raw |
| `udvr_63` | As in F01 |

**Reserve (7):** `rsi_floor_126`, `vol_trend_21_126`, `mfi_minus_rsi`, `dist_days_25`, `stoch_k_14`, `elder_frac_10`, `ma_stack`.

Features marked "raw" bypass `cross_sectional_rank` through a `RAW_PASSTHROUGH` set in `build_panel`, because ranking sparse flags creates date-dependent tie values. The others are ranked as the existing features are. Nothing is added to `BOOK_WEIGHTS`.

### 2.10 Minimum counts (decided on the census alone, before any return is computed)

| Class | Rule | Treatment |
|---|---|---|
| Confirmatory | At least 200 events, 60 event-months and 30 stocks; no calendar year with more than 25% of events. Contrasts: each arm at least 100 events and 40 months. | In the FDR family |
| UNDERPOWERED | 100-199 events, or 36-59 months | Estimate and interval reported; excluded from the FDR denominator; cannot gate |
| UNTESTABLE | Fewer than 100 events | Count only; no return statistic is computed |
| Hold-out check | At least 50 hold-out events | Otherwise "no hold-out evidence" |

Power, for calibration: with a 5-day abnormal standard deviation near 4% and 200 events, the standard error is at least 0.28% before clustering. Only effects of roughly 0.7% or more per event are detectable.

---

## 3. Multiple-testing control

- **Count:** 132 pre-registered inferential hypotheses (118 in A-G, 14 in R, H and M), plus 19 feature tests. Under a global null at one-sided 5%, families A-G alone would produce about 6 false "discoveries".
- **Benjamini-Hochberg, q = 0.10,** within each of A, B, C, D, E, F, G and X. Reason: these are large screening families with positively dependent tests, and a false positive is still caught by the model-level gate. Benjamini-Yekutieli q-values are reported beside them as a dependence-robust sensitivity.
- **Holm, family-wise α = 0.05,** for R, H and M. Reason: a single rejection there changes the production regime dial, the portfolio rules or the model.
- **Gate into the model (TA-GATED).** A feature qualifies only if all of these hold:
  1. its rIC is BH-significant in family X;
  2. its rIC has the same sign in 2010-15 and 2016-22;
  3. its lagged-rIC retention is at least 70%;
  4. its linked event claims are not KNOWN-FACTOR or PLACEBO-EQUIVALENT.

  A linked claim also earns the label "strong" if it passes a global BH at q = 0.10 across all powered A-G tests, or has |t| ≥ 3.0 (Harvey-Liu-Zhu).
- **Contradiction.** A two-sided BH pass at q = 0.10 with the opposite sign is labelled CONTRADICTED.
- **Everything is reported.**
  - `output/ta/all_tests.csv` has one row per (hypothesis × 5 horizons × 2 entries × {raw, matched, residualised}), about 3,500 rows, each with N, estimate, both p-values and an informational global BH q.
  - Only the `h*`, next-open, matched row is inferential.
  - The graveyard table (section 7, T11) lists every hypothesis that is not SUPPORTED, with a reason code.
  - Sensitivity grids (pivot k ∈ {3, 5, 10}, loose piercing, `RV` threshold 2.0) are reported and never used to select.
- **Deviations.** Any change to a definition after Stage 0 is logged (date, reason, before and after) and the affected test becomes POST-HOC.

---

## 4. Model-level acceptance rule

### 4.1 The four walk-forward runs

Each is about 45 CPU-minutes at 17 features. Expect about 75 minutes at 29 features, since tree fitting scales with the number of columns.

| Run | Features | Purpose | Spent when |
|---|---|---|---|
| **R1** | B0: the 17 existing features, on the frozen snapshot | Paired baseline on identical data and code. Its `ml_score` is compared with the existing predictions CSV and the maximum absolute difference is reported as a data-drift check. | Always |
| **R2** | B0 + TA-FULL (12) | **Primary confirmatory test, M1.** The block content was fixed before any outcome, so its walk-forward IC carries no selection bias. | Always |
| **R3** | B0 + TA-GATED: the family-X survivors, at most 6, largest |t| of rIC first | **Secondary test, M2.** Its DISCOVERY IC is selection-contaminated, because survivors were chosen on 2010-22. It is judged with a stricter t and mainly on the hold-out. | Only if GATED is non-empty and differs from FULL; otherwise unspent |
| **R4** | B0 + PLACEBO: the candidate block (FULL if M1 passes, else GATED, else FULL) with each TA column permuted across tickers within each date, fixed seed | Null for "adding K columns of this shape". | Always |

No fifth run is allowed, and no re-specified block after seeing R2 or R3.

At about 37,000 training rows, with no early stopping and no feature subsampling, HistGradientBoosting should be deterministic. A two-fit unit test confirms this. If it holds, re-seeding is not a useful noise control, which is why R4 is a permutation placebo.

All runs use the unchanged `Config` (8-year window, quarterly refit, purge 21, embargo 5, seed 7, 150 iterations) and unchanged hyperparameters. Predictions are saved to `output/ta/pred_R{k}.csv` with the snapshot hash. All portfolio variants reuse them.

### 4.2 Paired IC test

For each prediction month m: `d_m = IC_m(B0+TA) − IC_m(B0)`. Both are Spearman of `ml_score` against `fwd_ret` on the same stock set. Report the mean, the Newey-West(1) t and the share of months with `d_m > 0`.

Honest power note: the baseline IC standard deviation is about 0.14 per month. If sd(d) is about 0.06, then 154 months give a standard error near 0.005, so only an improvement of about +0.010 IC (a quarter of the baseline) reaches t = 2. Smaller true gains will correctly not be adopted.

### 4.3 Acceptance criteria (all must hold)

| # | Criterion | Threshold |
|---|---|---|
| 1 | DISCOVERY paired improvement | Mean `d ≥ +0.005` and paired `t ≥ 2.0` for M1 (R2). For M2 (R3): `t ≥ 2.5`. Holm across M1 and M2. |
| 2 | Beats the placebo | Mean(`d_TA − d_placebo`) > 0 with paired `t ≥ 1.65`; and the placebo's own |t| < 2, else the pipeline is suspect and nothing is adopted. |
| 3 | Sub-period stability (DISCOVERY) | Mean `d > 0` in each of 2010-14, 2015-19 and 2020-22; no sub-period with paired `t < −1.0`. |
| 4 | Hold-out (Stage 4, one look) | Mean `d ≥ 0` over 2022-12 onward; combined 2020-26 mean `d > 0`; full-sample 2010-26 paired `t ≥ 2.0`. For M2 the hold-out mean `d` must be strictly positive. |
| 5 | Sanity | Full-sample mean IC of the +TA model below 0.10 (METHODOLOGY: higher usually means a bug); all section-5 tests green; noise-market IC `|mean| < 0.05`. |
| 6 | Portfolio, net of 20 bps (`ml / fully invested` and `ml / risk overlay`, from saved predictions) | Δ Sharpe ≥ 0 and Δ CAGR ≥ 0 in both variants; the 90% block-bootstrap interval of Δ Sharpe (6-month blocks) not entirely below 0; Q5−Q1 spread not lower; max drawdown not worse by more than 3 points. |
| 7 | Turnover and cost stress | Average turnover up by at most 15% relative. If higher, criterion 6 must also hold at 40 bps. |
| 8 | After tax | `india_after_tax` (STCG 20%) CAGR of +TA at or above the baseline in both variants. |

### 4.4 Decision

- **ADOPT** (extend `FEATURES`): criteria 1-8 hold.
- **REPORT-ONLY** (checklist items in `analyze`, no model weight): criteria 1-3 hold but 4 or 6-8 fail; or event claims are SUPPORTED but the block fails.
- **REJECT:** otherwise.

If both M1 and M2 pass, adopt the smaller block (GATED). The decaying baseline (2020-26 IC 0.021, t 1.54) is the reference for "does it help now", so criterion 4's 2020-26 condition is not waivable.

---

## 5. Pytest additions (`tests/test_ta.py`; every detector registers in `DETECTORS`, every feature in `TA_FEATURES`, and tests iterate over the registries)

Prerequisite: `synthetic_ohlc(n_assets, n_days, seed, signal=0.0, vwap_close=False)`.
- Daily log returns come from the existing generator. The overnight share of variance is 30%.
- Each day has 26 intraday steps: `O` = first, `H`/`L` = the path envelope, `C` = last. With `vwap_close=True`, `C` is the mean of the last two steps, mimicking NSE.
- Volume is lognormal with correlation 0.4 to `|ret|`.
- The arithmetic drift is zero for every asset, regardless of volatility.

| # | Test | Assertion |
|---|---|---|
| 1 | `test_future_shock_invariance` | For 3 cuts: multiply O, H, L, C, V after `cut` by random factors (keeping `L ≤ O,C ≤ H`). Every event with `signal_date ≤ cut` and every feature value at or before `cut` is exactly equal. |
| 2 | `test_truncation_equivalence` | `detector(data[:cut])` equals `detector(data)` restricted to `signal_date ≤ cut`; the same for features. This catches full-sample quantiles, backfills and zigzag relabelling. |
| 3 | `test_pivots_dated_at_confirmation` | Every pivot has `confirm_date > pivot_date`. `PF5`: the positions differ by exactly 5. Zigzag: the confirm bar is the first bar meeting θ, computed with ATR at that bar. Confirmed pivots are append-only: the list at `t` is a prefix of the list at `t+n`. |
| 4 | `test_event_timing` | `inputs_last_date ≤ signal_date`; the entry bar is the first trading day after `signal_date`; the forward window starts at the entry. For A16 both arms enter at `t+2`. |
| 5 | `test_scale_invariance` | Multiplying one stock's whole OHLC history by a constant leaves its events and features unchanged. This catches rupee thresholds and back-adjustment sensitivity. |
| 6 | `test_no_edge_on_noise_events` | `synthetic_ohlc(60, 2520, seeds 0-4, signal=0)`, with `vwap_close` both ways. For every detector with at least 200 events and every horizon: `|t| < 3.0`. Across all detector-horizon pairs the share with `|t| > 2` is at most 10%. Each P2 placebo set has `|t| < 2`. |
| 7 | `test_planted_pattern_recall` | Canonical templates are injected at known bars: confirmed hammer, engulfing, morning star, 1.5-ATR gap with 2× volume, double bottom (troughs 2% apart, 30 days, 15% rally), H&S top, RSI bullish divergence, MACD cross, 55-day breakout. Recall is at least 0.9, and each `signal_date` equals the template's confirmation bar, never earlier. |
| 8 | `test_planted_effect_recovery` | Add +2% drift over the 10 days after planted events. The event study recovers 2% within 2 standard errors at h = 10. The pre-event window `[s−10, s]` shows no effect attributed to the signal. The P4 lagged placebo is null. |
| 9 | `test_no_edge_on_noise_model` | The existing noise test with B0 + TA-FULL on `synthetic_ohlc(signal=0)`: `|mean IC| < 0.05`. The existing planted-momentum test still passes. |
| 10 | `test_permuted_block_is_null` | The within-date permuted TA block has mean `|rIC| < 0.01` on synthetic data, and the permutation preserves each date's marginal distribution. |
| 11 | `test_ohlc_cleaning_consistent` | After `clean_ohlc`: `L ≤ min(O,C) ≤ max(O,C) ≤ H`; the same adjustment factor on O, H, L and C on repair days; repaired bars ±1 day are in `bad_bar`; a planted demerger and a planted bad tick create no gap, engulfing or island event. |
| 12 | `test_zero_range_and_limit_bars` | Bars with `H==L`, zero volume or a limit lock produce no event and no NaN or infinite feature. |
| 13 | `test_matched_baseline_rules` | Controls share the event date, exclude the event stock and any stock with a same-family event in `[s−10, s]`. Cell terciles use the same-date cross-section only. The fallback level is recorded. |
| 14 | `test_excess_return_by_hand` | A three-stock toy frame: next-open and close-entry returns, the leave-one-out universe mean, and the sign convention. |
| 15 | `test_holdout_sealed` | Any evaluation touching an exit date on or after `HOLDOUT_START` raises without `unseal=True`. Embargoed events are dropped and counted. |
| 16 | `test_bh_holm_known_vectors` | BH and Holm implementations match hand-computed vectors. No new dependency. |
| 17 | `test_cluster_and_bootstrap_calibration` | On a seeded null with date-clustered events, the month-clustered t rejects at 5% in 2-9% of 400 replications, and the bootstrap interval covers zero in 91-98%. |
| 18 | `test_williams_r_is_stochastic` | `%R == %K − 100` exactly. |
| 19 | `test_gbm_deterministic` | Two fits on the same rows give identical predictions. |
| 20 | `test_ta_features_do_not_look_ahead` | The existing look-ahead test extended to OHLC inputs and all 19 candidates. |

---

## 6. Specific traps and the fixed mitigations

### 6.1 Survivorship (today's 74 constituents)

Every long-side test conditioned on prior weakness is flattered, because the names whose bottoms failed are missing. This covers A01, A03-A08, A15, B01, B12, B14, B16, D14, E01, E05, E09, E10, E22, E24, F03, G07, G09 and G10. Short-side effects are understated.

Mitigations:
- Excess against the same-date survivor universe, plus matching on `ret21` and trend, removes the common survivor drift. It does not remove conditional selection.
- Every flagged row carries **S** in the tables.
- A pre-registered haircut is applied to S-flagged long events whose context is "below SMA200 or bottom `ret21` tercile": 12 bps per 21 days, pro-rated by h. It assumes 3% a year attrition and a 50% loss on exit. The claim must stay positive after the haircut to be TRADEABLE.
- The long-minus-short spread is reported per family, since the bias partly offsets.
- Sub-period results are always shown, because the early years are inflated most.
- External replication, event studies only: every SUPPORTED claim is re-run unchanged on `us_large` and `asx`. It is reported, not required.

### 6.2 NSE close is the volume-weighted average of the last 30 minutes

- Yahoo's `.NS` close is this average, not a last trade. It shrinks bodies and distorts shadows, which matters for hammers, doji and engulfing. It cannot be traded at with certainty. The primary entry is therefore the next open.
- NSE's open has come from a pre-open call auction since October 2010 (verify the exact date). Results for families A and C are reported separately for before and after that date.
- All candle rules are ratios with a 5%-of-range doji tolerance, not "within a few ticks".
- The synthetic `vwap_close=True` variant is part of the noise test.
- The census reports the share of bars with `O == C_prev` and with `H==L`; if either exceeds 2% for a ticker-year, that ticker-year is dropped from families A and C.
- State in the results that the book's US charts used last-trade closes, so the candle tests are of an approximation.

### 6.3 Circuit limits and halts

- `limit_bar` and `bad_bar` (section 0.2) exclude events whose signal or entry bar is locked. The entry after a limit-up is unfillable, and those cases are counted.
- Market-wide halt days are masked for every detector. Candidates to verify against NSE circulars: 2006-05-22, 2007-10-17, 2008-01-22, 2009-05-18, 2020-03-13, 2020-03-23.
- F&O ban and ASM/GSM periods are not in the data; this is stated as a limitation.

### 6.4 Corporate-action gaps and adjustment

- O, H, L and C come from the same auto-adjusted call. `clean_ohlc` applies one factor to all four fields and masks the repair days.
- Split, bonus and ex-dividend dates from `yfinance.actions` are masked for families A, B01-B04 and C. The book itself names ex-dividend gaps (p71).
- Overnight moves above 20% are masked and listed for manual review.
- Dividend back-adjustment shifts historical absolute levels, so "within 3%" and zone comparisons differ slightly from what traders saw. Test 5 guarantees no rule depends on absolute price.
- OHLC is never forward-filled. A missing bar is `bad_bar`. The existing `ffill(limit=5)` on closes would otherwise create fake zero-range bars.
- Yahoo volume is NSE only. Zero or missing volume is masked.

### 6.5 Overlap with existing features (a "pattern edge" must not be a known factor)

Three layers:
1. matching on `ret21`, volatility, trend and liquidity;
2. the residual on seven ranked characteristics (2.4), which must keep its sign with t ≥ 1.65;
3. the residual IC on all 17 features (2.9).

Known aliases, flagged **K** and expected to fall to KNOWN-FACTOR:

| TA signal | Existing feature it mostly restates |
|---|---|
| Hammer, bullish candles, RSI re-cross of 30, stochastic and MFI oversold, lower Bollinger band, first dip | `−ret_1m` (short-term reversal), `rsi_14` |
| Breakouts, new highs, upper Bollinger band, breakaway and runaway gaps, wave-3 breakout | `dist_52w_high`, `mom_3_1`, `ret_1m` |
| Price against SMA200, D03, D04 | `trend_200` (identical) |
| 50/200 cross | Sign of `sma_50_200` (identical) |
| MACD line and centerline | `mom_3_1`, `ret_1m` |
| `dow_state`, zone shift | `trend_200`, `mom_6_1` |
| Double bottom, corrections | `max_dd_252`, `mom_3_1` |
| %b and stochastic %K | `rsi_14` (rank correlation typically above 0.8) |

Tables always show raw, matched and residualised results side by side.

### 6.6 Overlapping windows and clustering

- A per-stock cooldown of `h*` days.
- Month clustering and a month-block bootstrap whose block length grows with h (2.5).
- Events cluster on crash days, for example dozens of hammers on one date, so the calendar-time version (one observation per date) is reported beside the event-weighted one.
- Monthly IC series use Newey-West lag 1, because month-end 21-day labels can overlap by a few days in short months.
- At h = 63 the effective sample is roughly a third of the event-month count; the results state this.

### 6.7 Further traps

- **Confirmation bias in A16.** A confirmed pattern includes an up-day. Both arms enter at the open of `t+2`.
- **Hindsight labels.** Exhaustion against runaway gaps, H3 and P2 are defined without waiting for later confirmation. C07 quantifies the hindsight share.
- **Zigzag censoring.** The minimum reversal truncates shallow pullbacks, so 0.236 is not tested and the placebo levels are interleaved with the book levels.
- **Trailing quantiles only.** `bb_width_pctile`, "rare doji", the MACD distance tercile and the enhancement medians use trailing windows. Test 2 enforces this.
- **Absolute against relative.** The book's claims are about absolute direction; the model's label is relative. Absolute returns are reported as a secondary column. Decisions use excess returns.
- **Index-level claims.** Single series with few episodes: family R is descriptive unless Holm-significant.
- **Data revisions.** One frozen snapshot with its hash. R1 quantifies the drift from the published baseline.
- **Forking paths.** One parameter set per claim. Sensitivities are reported and never selected.

---

## 7. Results template for `docs/TA_RESULTS.md`

Verdict codes: CONFIRMED (supported in DISCOVERY, and the hold-out has the same sign at one-sided p < 0.10) · SUPPORTED-DISCOVERY-ONLY · NOT SUPPORTED · CONTRADICTED · KNOWN-FACTOR · PLACEBO-EQUIVALENT · UNDERPOWERED · UNTESTABLE · POST-HOC.

**T0. Manifest**

| Pre-registration commit | Snapshot SHA-256 | Data range | Stocks | DISCOVERY / EMBARGO / HOLD-OUT events | Code commit | Tests passed | Deviations |
|---|---|---|---|---|---|---|---|

**T1. Detector census (Stage 1, no returns)**

| ID | Events (DISCOVERY) | Events (HOLD-OUT) | Per year | Stocks | Event-months | Max year share | Masked (bad / limit / action) | Class |
|---|---|---|---|---|---|---|---|---|

**T2. Primary results, one table per family**

| ID | Claim | Pages | Dir | N | Months | h* | Raw excess | Matched AR | Residualised AR | t (cluster) | p (bootstrap) | Hit rate | Net of 40 bps | Break-even bps | After haircut (S) | BH q | BY q | Flags | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|

**T3. Horizon profile (matched AR, t in brackets)**

| ID | Entry | h=1 | h=5 | h=10 | h=21 | h=63 |
|---|---|---|---|---|---|---|

Two rows per ID: next open and close.

**T4. Placebos**

| ID | Real AR | P1 reversed context | P2 random dates (mean, 95th percentile) | P3 placebo level or parameter | P4 lag 63 | All pass? |
|---|---|---|---|---|---|---|

**T5. Contrasts and dose-response (Δ, MONO, FP)**

| ID | Arm A (N, estimate) | Arm B (N, estimate) | Difference or ρ | t | p | BH q | Verdict |
|---|---|---|---|---|---|---|---|

**T6. Stability of supported claims**

| ID | 2007-14 | 2015-22 | Before Oct 2010 | After Oct 2010 | Bull regime | Bear regime | Range | HOLD-OUT (N, AR, p) | US replication | ASX replication |
|---|---|---|---|---|---|---|---|---|---|---|

**T7. Feature-level (family X)**

| Feature | Block (FULL / reserve) | Raw IC | t | Residual IC | t | Lag-1 retention | Max |ρ| with existing (which) | Sign 2010-15 / 2016-22 | BH q | In GATED? |
|---|---|---|---|---|---|---|---|---|---|---|

**T8. Model-level runs**

| Run | Features | Mean IC (DISCOVERY) | IC t | Mean d vs R1 | Paired t | Share d>0 | d 2010-14 | d 2015-19 | d 2020-22 | d vs placebo (t) | HOLD-OUT IC | HOLD-OUT d | 2020-26 d | Full-sample paired t | Criteria 1-5 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|

**T9. Portfolio (from saved predictions)**

| Run | Variant | Cost | CAGR | Vol | Sharpe | Max DD | Turnover | Q5−Q1 | After-tax CAGR | Δ Sharpe vs R1 (90% interval) | Criteria 6-8 |
|---|---|---|---|---|---|---|---|---|---|---|---|

Rows: R1-R4 × {ml / fully invested, ml / risk overlay} × {20, 40 bps}, plus equal weight and NIFTYBEES.

**T10. Families R and H**

| ID | Rule | Episodes or months | Baseline | Variant | Difference | p | Holm-adjusted p | Δ Max DD | Δ after-tax CAGR | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|

**T11. Graveyard (every hypothesis not SUPPORTED, plus section U)**

| ID | Claim (page) | What the book says | What was tested | N | Estimate (t) | Reason code | Note |
|---|---|---|---|---|---|---|---|

**T12. Descriptive items**

| ID | Statement (page) | Measured value | Comment |
|---|---|---|---|

**T13. Final decision**

| Block | Criteria 1-8 (pass/fail each) | Decision (ADOPT / REPORT-ONLY / REJECT) | Features added | Expected IC gain, stated as the hold-out estimate, not the DISCOVERY one |
|---|---|---|---|---|

Closing paragraph to include: the count of tests run, the expected number of false positives under the null, and the survivorship, close-construction and small-universe caveats.

---

### Critical Files for Implementation
- /home/user/MASCOM/quant/quantmodel/data.py (add open/high/low and masks to `PriceData`, the cache key, `clean_ohlc`, `synthetic_ohlc`)
- /home/user/MASCOM/quant/quantmodel/features.py (TA primitives, pivots, the 19 candidates, `RAW_PASSTHROUGH` in `build_panel`; new sibling `quantmodel/eventstudy.py` for section 2 and `quantmodel/ta_detectors.py` for the registry)
- /home/user/MASCOM/quant/quantmodel/model.py (`features` argument for `walk_forward_predict` and `fit_latest`, so R1-R4 can run with different column sets)
- /home/user/MASCOM/quant/quantmodel/backtest.py (pass the feature set through; daily exit path in `_simulate` for H01 and H02; reuse of saved predictions for T9)
- /home/user/MASCOM/quant/tests/test_quantmodel.py (plus new `tests/test_ta.py` holding the 20 tests of section 5); protocol and results in `/home/user/MASCOM/quant/docs/TA_PREREG.md` and `/home/user/MASCOM/quant/docs/TA_RESULTS.md`