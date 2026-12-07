# Implementation plan: NSE NCFM Technical Analysis workbook into `quantmodel`

All four notes files and the whole codebase were read. I did not open the PDF: the notes disagree only on parameters the book never gives, and those are settled by pre-registration (section 3.1). Nothing was edited or run.

Three facts from the code shape the plan:

- **Feature list is a module global.** `model.py` and `analyze.py` use `FEATURES` directly (`train[FEATURES]`, `rows_t[FEATURES]`). The feature list must become a parameter.
- **Overlays are cheap to test.** `run_backtest(predictions=...)` already re-simulates without refitting, so every regime, stop, risk-budget and reward/risk variant costs seconds. Only a change to the ML feature set costs a full run.
- **No saved baseline exists.** `output/` is empty, and an OHLC download needs a new cache key. The 17-feature baseline must be rerun on the new data for a paired comparison; that is Run A.

Run cost is an estimate, not a measurement: HistGradientBoosting time grows roughly linearly with feature count, so I expect about 80 minutes for 31 features and about 2 hours for 47, against 45 for 17.

---

## 1. Triage of every book concept

Legend:
- **F-core**: model feature in the pre-registered core block.
- **F-full**: model feature only in the full block.
- **E**: event study or IC study only (no ML).
- **R**: regime input, report-only until a cheap re-simulation passes.
- **P**: portfolio/risk option, default OFF.
- **A**: `analyze` checklist.
- **N**: do not build.
- **Have**: already in the model.

### Ch.1 Introduction (p9-15)

| Concept (pages) | Class | Reason |
|---|---|---|
| Price discounts everything; "what" over "why" (p9-11) | N | Framing; not testable, and conflicts with the fundamentals layer, which stays |
| Trends persist; TA is trend-following (p10-11) | Have | `mom_*`, `trend_200`, `sma_50_200` |
| Top-down: index, sector, 3-5 groups, 9-12 stocks (p11) | A + E | Checklist lines (index state, sector 6-month rank); E: IC of sector relative strength; top_n 12 already matches |
| Price leads the economy 6-9 months (p12) | N | Macro claim, untestable in a cross-sectional ranker |
| Trading range is deadlock; break means demand or supply wins (p12) | F-core | `breakout_state` |
| Stock versus index relative strength (p13) | Have + A | Cross-sectional momentum; one report line |
| "Advanced significantly, wait for pullback"; buy near support or on breakout (p13) | E + A | `pullback_resume` study; support/resistance features below |
| Per-stock tuning: 50-day Infosys, 70-day Reliance (p14, 83, 85, 104, 115) | N | One fitted parameter per stock is overfitting |
| Control risk before profit; capital is opportunity (p14) | Have | Caps, vol target, regime dial |
| "80% psychological", art not science (p15) | N | Not a signal |

### Ch.2 Candles (p16-45)

| Concept (pages) | Class | Reason |
|---|---|---|
| Bar and candle anatomy: body, shadows, range, white/black (p16-19) | F-core | `clv_21`, `shadow_bal_21`: dense "buying/selling pressure" without pattern names |
| Overnight versus intraday split (from anatomy; ours) | F-core | `overnight_21`; needs Open; splits `ret_1m` |
| Hammer, hanging man (p21-22) | E + F-full + A | Pooled into `candle_net`; individually too sparse for 300-sample leaves |
| Inverted hammer, star, shooting star (p23-26) | E + F-full + A | Same |
| Bullish and bearish engulfing (p26-28) | E + F-full + A | Same; no confirmation bar required |
| Piercing; 6-15 day minor downtrend (p29-30) | E + F-full + A | Same; strict (open below prior low) is the registered form, loose is reported |
| Bearish and bullish harami; harami cross "less reliable" (p31-34) | E + F-full + A | Cross kept as a separate arm for that claim |
| Evening star, evening doji star, morning star (p35-39, 43) | E + F-full + A | Three-bar; dated at bar 3 |
| Doji: only where rare, at tops, after a long white candle or overbought (p40-42) | E + A | Context-conditional event; not a feature |
| Confirmation requirement (p21-41) | E | Built into dating; study compares confirmed with unconfirmed |
| Enhancements: volume, gap, shadow length, penetration (p22-36) | E | Strength-tercile split |
| Weekly and monthly candles (p28-29) | E | Monthly engulfing on completed months is the least mismatched with a 21-day horizon |
| Dark cloud cover (p44, named only) | E | Built as the mirror of piercing, labelled non-book |
| Bearish kicking (p45, named only) | N | Undefined in the book |
| No candles below 30-minute bars (p41) | N | No intraday data |
| Index candle patterns | A | One series, too few events for a dial |
| Correction under two months; bear markets give poor entries (p42) | Have | 200-day regime dial |
| Delay entry until bullish confirmation (notes proposal) | E (optional) | Execution-timing study after Open exists |

### Ch.3 Patterns (p46-78)

| Concept (pages) | Class | Reason |
|---|---|---|
| Support and resistance levels (p46-49) | F-core + E + A | `dist_sup_atr`, `dist_res_atr`; placebo-level study is essential |
| Zones, not prices; width grows with volatility and timeframe (p50) | parameter | Zone half-width `max(1%, 0.5·ATR/C)` |
| Role reversal (p51-52) | E + A | Zones pool pivot highs and lows, so polarity flip is built in |
| Importance from dwell time, volume, touches (p52) | E + A | Zone strength is touches; monotonicity test |
| One-year memory; prior tops as targets (p52) | parameter + A | 252-day pivot lookback; "next level" lines |
| Trendlines as angled support/resistance (p46) | N | No construction rule in the book beyond necklines |
| Head and shoulders top, nine components (p53-57) | E + F-full + A | Count first; pooled into `reversal_pattern_score` |
| Inverse head and shoulders; volume "absolutely required" (p57-62) | E + F-full + A | Volume is a hard filter for bottoms |
| Neckline slope strength (p53, 58, 59) | E + A | Almost certainly underpowered; report counts |
| Measured-move targets (p54, 60, 63, 66, 68) | A + E | Report-only; hit rate versus first-passage baseline |
| Retest, "second chance" (p54, 60, 65, 68) | E + A | `retest_hold` event |
| Double top: 3% peaks, 10-20% trough, at least a month apart (p63-66) | E + F-full + A | The only quantified pattern; pooled |
| Double bottom: 4 weeks, volume more important (p66-69) | E + F-full + A | Same |
| 3% price filter, 3-day time filter (p66) | parameter | Used in every "valid break" |
| Triple top (p77 Q7) | A | Reported as a zone with three or more touches |
| Rounded top and bottom, U-shaped volume (p69-70) | E + F-full | Proxy is ours (quadratic fit); pooled only |
| OBV, Chaikin Money Flow, Accumulation/Distribution as volume checks (p54, 59, 69) | E / N | OBV: see Ch.4. CMF(20): E and A with the standard formula, labelled non-book. A/D line: N, redundant with CMF |
| Gap definition: low stays above prior high (p70) | detector | `gaps()` |
| Common, breakaway, runaway, exhaustion gaps (p71-74) | F-core + E + A | Pooled `gap_signal`; class dummies only in the event study |
| Gap fill (p71, 74) | F-full + E | `gap_unfilled`; time-to-fill curves by class |
| "Breakout point becomes support" (p72) | E | Covered by `retest_hold` |
| Island cluster (p74) | E + A | Count first; probably untestable |
| Ex-dividend gaps (p71) | data | Auto-adjusted OHLC removes them; repaired bars are masked |
| Futures limit moves (p73) | N | Not cash equities; zero-range circuit bars are masked instead |
| Distribution day (p75) | F-full + R | `distrib_days_25`; universe-breadth version for the regime report |
| Breakout "with heavy volume" (p75), breakdown (p115) | parameter | Volume qualifier on `breakout_state` |
| Uptrend and downtrend as successive peaks and troughs (p75, 84, 117, 128) | detector | `dow_state` |
| Overbought/oversold "very subjective" (p76); macro terms | N | Nothing codable |

### Ch.4 Indicators (p79-119)

| Concept (pages) | Class | Reason |
|---|---|---|
| Use at most five, complementary indicators (p80, 118) | design + E | Core block kept small; Run B versus Run C tests the claim |
| Leading versus lagging taxonomy (p80) | N | Classification only |
| SMA and EMA formulas (p81-82) | primitive | `sma`, `ema` |
| EMA versus SMA "little difference" (p82-83) | E | Swap inside `trend_200` and `sma_50_200`, compare IC |
| MA lengths 21/50/89/150/200 (p85, 87) | F-full + A | `ma_stack`; high overlap expected |
| MA direction test (p85) | F-full | `sma200_slope_21` |
| Location and crossover tests (p85-86) | Have | `trend_200`, `sma_50_200` |
| Longer MA crossovers more significant (p86) | E | Only the book's lengths are allowed |
| MAs fail in ranges; "flat and conflicting MAs" (p84, 86) | E | IC of trend features split by trend-quality tercile |
| Break of a flat or turned MA (p87) | E | Slope-conditioned cross study |
| One-period filter (p88) | R | Variant of the 200-day dial; cheap re-simulation |
| 5/20, 20/100, 4-9-18 crossover systems (p88) | E | Horizon of days and 20 bps costs; book's own chart shows false signals |
| 200-day MA pivotal; index 200-day (p88-89, 163) | Have + R | Existing dial; filter variants |
| Linearly weighted and variable MAs (p87) | N | No formula or testable claim |
| RSI 70/30, re-cross rule (p90-91, 99) | E + F-full + A | In pooled `osc_event_score`; `rsi_14` already exists |
| RSI fails in trends; own caveats (p91, 99-100) | E | Conditioning split |
| Divergence, strong and moderate, for RSI, stochastic, %R, MACD, MFI (p91-93, 95-96, 98, 105-106, 108-109, 116) | E + F-full + A | Pooled `div_score`; baseline is "new low without divergence" |
| Stochastic %K(14), %D(3), 80/20, in-zone crossover (p93-96) | F-full + E + A | `stoch_d`; expected redundant with `rsi_14` (the book itself says so, p80) |
| Williams %R (p97-98) | A | Exactly %K minus 100; zero information as a feature |
| RSI ranges: bull 40-70+, bear 30-60; zone shift (p99-102) | F-core + E + R + A | `rsi_mid_126`; index version for the regime report |
| ADX above 30 and rising (p102) | F-core + E + A | `adx_14` as the trees' trend-or-range conditioner; formula is standard Wilder, not in the book |
| "Dip to 40 in an uptrend is a buy; 70 is not a short" (p102, 112) | E + book-score candidate | Cleanest 2×2 test in the book |
| Step down to a 60-minute chart (p102) | N | No intraday data |
| MACD 12/26/9 (p103) | F-core + A | `macd_hist_pct`, normalised by price |
| MACD signal crossover and distance filter (p104) | E + F-full | In `osc_event_score`, weighted by distance from zero |
| MACD centerline crossover (p105) | E | Identical to EMA12 crossing EMA26 |
| MACD "avoid in" versus "most effective in" trading markets (p104, 107) | E | Split by ADX tercile to resolve the contradiction |
| Money Flow Index, 80/20, divergence (p107-109) | F-full + E + A | `mfi_minus_rsi`; period 14 is standard, not from the book |
| Index-level MFI (p109) | N | Spot index has no volume; ETF volume is fund flow |
| Bollinger squeeze (p109-110, rule 1) | F-core + E | `bb_width_pctile`; also scored on q10/q90 pinball loss |
| Bands as support/resistance versus breakout continuation (p110, rules 2-3) | E + F-full | `bb_pctb`; the sign of the study decides between the two readings |
| Outside-then-inside reversal (p110, rule 4) | E | Pivot-confirmed |
| Point-and-figure, kagi, swing and basic charting, tic volume (p110-112) | N | Named without rules, or needs tick data |
| Relative Strength "counts up and down days" (p110) | N | Textual error; keep Wilder |
| OBV: early at bottoms, late at tops (p111-115) | F-core + E + A | Bounded form `updown_vol_63`; asymmetric `obv_slope` study |
| Bull, bear and range toolkits (p112) | R + F-full + E | Market state {bull, range, bear}; `mkt_state` as a date-level tree input; 3×2 table |
| Transition diagnostic: overbought/oversold count imbalance (p113-115) | R + E | Breadth version; per-stock version is subsumed by `rsi_mid_126` |
| Stochastic crossover asymmetry at transitions (p113-114) | E | Hit rate by regime |
| "Greater than normal loss" narrative (p113) | N | Hindsight |
| Elliott toolkit: "buy breakouts of previous highs" (p112) | F-core | Same as `breakout_state` |
| Correction is a decline of at least 10% (p116) | E + A | `in_correction` flag |
| "Higher volume, more significant move" (p117) | E | 2×2 of filter × volume on breakouts |
| Consolidation/base (p115) | parameter | Congestion flag in the gap classifier |
| Open interest (p116) | N | No data |
| Swing trading over 1-4 days (p117) | N | Horizon |

### Ch.5 Strategies (p120-126)

| Concept (pages) | Class | Reason |
|---|---|---|
| Day trading, scalping, fading, daily pivots, news momentum, time of day (p120-124) | N | Intraday; no rules or parameters |
| Elder impulse: EMA slope plus MACD-histogram slope (p124) | F-full + E + A | `elder_impulse_10`; daily-horizon study with costs; EMA 13 is Elder's, not the book's |

### Ch.6 Dow, Elliott, Fibonacci (p127-158)

| Concept (pages) | Class | Reason |
|---|---|---|
| Dow 1: discounts everything (p127) | N | Framing |
| Dow 2: primary, secondary, minor trends and durations (p128-130) | F-full + E + A | `dow_state` on major-scale pivots; swing-duration table; "ignore minor trends" supports dropping day-scale rules |
| Dow 3: accumulation, participation, distribution (p130-131) | N | Defined by sentiment, not price |
| Dow 4: indexes must confirm (p131-133) | R | NIFTY 50 versus Midcap 50 divergence flag; 10-20 episodes, anecdotal |
| Dow 5: volume confirms trend (p132) | F-core + E | `updown_vol_63` |
| Dow 6: trend intact until clear reversal (p132) | R + A | Index Dow state versus the 200-day rule |
| Dow caveats: late signals, outdated pairing (p133) | reporting | Quoted next to results |
| Elliott 5-3 counts, personalities, fractals, alternation, wave 5 = wave 1 (p133-145) | N | Subjective, re-countable, hindsight; the book concedes it (p150) |
| Three "indispensable rules" (p142-143) | filter | Used as validity filters in `breakout_123` and `pullback_resume` |
| 5-7% wave-4 overlap for derivatives (p143) | N | Futures only |
| Volume by wave: wave 5 on less volume than wave 3 (p134-141) | F-core + E | `vol_trend_21_126`; new-high-on-falling-volume study |
| Fibonacci retracement levels (p146-147) | F-core + E + A | `retr_depth` continuous; levels printed in the report; placebo-level study |
| Fibonacci wave ratios and targets (p148-149) | A + E | Targets shown as "book guideline"; hit rate versus placebo multiples |
| "Trade only clear patterns", "don't trade corrective waves" (p150) | N | Discretionary |
| Wave-4 entry: retrace ≤ 61.8%, first higher high/higher low, stop below 61.8% (p150-151) | E + F-full + A | `pullback_resume` |
| End of wave 5: "immediate bottom taken off" (p152-154) | E + F-full + A | `wave5_exhaust`; Dow-break line |
| Wave-3 emergence: wave-1 high taken out, stop below wave 2 (p154-156) | E + F-full | `breakout_123` |

### Ch.7 Psychology and risk (p159-172)

| Concept (pages) | Class | Reason |
|---|---|---|
| Always use a stop (p159-162) | P + A | Stop overlay in the simulator, default OFF |
| Trade size from equity and stop price (p159-162) | P + A | Risk budget |
| "Never exceed a loss of 2 to 5%" per trade (p162) | P + A | `risk_budget` 0.02; PASS/MIXED/FAIL line |
| Reward/risk at least 1.5 (p150, 153, 161) | P + A | Filter, two modes |
| Trail the stop to breakeven (p161) | P | `stop_trail` |
| Profit targets, "set and forget" (p161, 169) | P | `profit_target_r`; expected to cap winners |
| Sector at most 10% (p162) | P (exists) | `--sector-cap 0.10` sensitivity grid |
| Six to eight stocks (p167) | P (exists) | `--top-n` grid |
| No borrowed money (p162) | Have | Exposure never exceeds 100% |
| Losing streaks of 5-8; "60-65% right" (p159-161) | report | Measure the model's own hit rate and longest streak |
| Drawdown tolerance; flat is a position (p168, 170) | Have | Max drawdown reported; cash allowed |
| "Bulls live above the 200 day" (p163) | Have | In the model twice |
| "Big volume kills moves"; climax (p163) | E + F-full | `climax_vol` |
| "First sharp dip always finds buyers" (p163) | E | First dip versus later dips |
| "Bottoms take longer than tops" (p68, 163) | E | Pivot-duration asymmetry, descriptive |
| "Price has memory"; "trends test last support" (p162-163) | covered | Zones and retest |
| "Holy grail": buy pullbacks in an established uptrend, avoid ranges (p170) | E + book-score candidate | Tests whether the −0.10 weight on `ret_1m` should depend on trend |
| Avoid too-volatile stocks (p166) | Have | Low-vol tilt, inverse-vol weights |
| Look at every timeframe; 100-day MA (p168-169) | A | Weekly Dow-state line |
| TICK, last hour, avoid the open (p163) | N | Intraday |
| Psychology lists, paper trading, complexity trap (p159-169) | N | Not signals; pre-registration and walk-forward are the process equivalent |
| Unsourced statistics: 60-65%, 70%, 90% (p150, 160, 167) | N | Never cited as fact |

---

## 2. Data layer (`quantmodel/data.py`)

### 2.1 `PriceData`

```python
@dataclass
class PriceData:
    close: pd.DataFrame
    volume: pd.DataFrame | None = None
    open: pd.DataFrame | None = None
    high: pd.DataFrame | None = None
    low: pd.DataFrame | None = None
    repaired: pd.DataFrame | None = None   # bool; True where a bar was filled, clipped or repaired
    @property
    def has_ohlc(self) -> bool: ...
    def subset(self, tickers) -> "PriceData"   # must carry all six frames (today it passes two positionally)
```

### 2.2 Download and cache

```python
def _cache_key(tickers, start, end, version: str = "") -> str        # version="" reproduces today's keys
def download_prices(tickers, start="2005-01-01", end=None, use_cache=True,
                    min_obs=300, ohlc: bool = False) -> PriceData
```

- **`ohlc=False`**: current behaviour, byte for byte, with the same keys and files.
- **`ohlc=True`**: key built with `version="ohlcv2"`, five files `{open,high,low,close,volume}_{key}.csv.gz`, all from one `yf.download(auto_adjust=True)` call so the adjustment factor is shared.
- **Migration**: no in-place upgrade. Old close-only files are left alone. Never combine an old cached close with freshly downloaded O/H/L, because Yahoo re-bases adjusted history at every dividend.
- **Holiday fills**: where the existing `ffill(limit=5)` filled a close, set O = H = L = the filled close, leave volume NaN and set `repaired=True`. The bar has zero range and every detector skips it.
- **Benchmark**: `download_series` is unchanged. Benchmark OHLC, used only for the index checklist and ADX, comes from `download_prices([bench], ohlc=True)`.

### 2.3 Consistent repairs

```python
def _clean_series(s: pd.Series, spike, max_drop
                  ) -> tuple[pd.Series, pd.DatetimeIndex, pd.Series, list[str]]
    # the existing loop body, moved; also returns bad-tick dates and the cumulative back-adjust factor
def clean_prices(close, spike=0.30, max_drop=-0.35)          # same signature; wraps _clean_series; bit-identical output
def sanitize_ohlc(data: PriceData, max_wick: float = 0.25) -> tuple[PriceData, list[str]]
def clean_ohlcv(data: PriceData, spike=0.30, max_drop=-0.35) -> tuple[PriceData, list[str]]
def resample_ohlc(data: PriceData, rule: str) -> PriceData   # "W-FRI" or "ME"; completed bars only, stamped on the bar's last trading day
```

`sanitize_ohlc` runs first:
- Any of O, H, L that is NaN or ≤ 0 while the close is valid: set O = H = L = C and flag.
- Enforce H ≥ max(O, C) and L ≤ min(O, C).
- Clip H to `max(O,C)·1.25` and L to `min(O,C)/1.25` and flag. The 25% is ours; NSE's widest circuit band is 20%.
- If `|O/C[t−1] − 1| > 0.25` while `|C/C[t−1] − 1| < 0.15`, set O = C[t−1] and flag.

`clean_ohlcv` then applies the close-derived plan:
- **Bad-tick dates**: O = H = L = C = the forward-filled close, volume NaN, flagged.
- **Demerger factor**: multiply O, H, L and C by the same cumulative factor before the event date, and flag the event bar.
- **Volume is not rescaled**, because today's code does not rescale it and the 17 baseline features must not move.
- **Invariant**: `clean_ohlcv(d).close` equals `clean_prices(d.close)` exactly.

### 2.4 Synthetic OHLC

```python
def synthetic_prices(n_assets=40, n_days=2520, seed=0, signal=1.0, ohlc: bool = True)
```

- Close, volume, benchmark and sectors stay bit-identical for a given seed. The O/H/L draws come from a separate generator, `np.random.default_rng([seed, 1])`, created after all existing draws.
- With `r_t` the log close return and `σ_i` the asset's idiosyncratic daily vol:
  - `O_t = C_{t−1}·exp(0.3·r_t + 0.3·σ_i·z1)`
  - `H_t = max(O,C)·exp(|0.5·σ_i·z2|)`
  - `L_t = min(O,C)·exp(−|0.5·σ_i·z3|)`
- O/H/L therefore carry no information about future closes. With `signal=0`, every TA feature and event must show no edge.

### 2.5 CLI loader

`cli._load(args)` calls `download_prices(..., ohlc=True)` when `--ta-features` is not `off` or the command needs OHLC (`analyze`, `ta-study`, `overlay-study`). It runs `sanitize_ohlc` and, for `uni.clean_prices`, `clean_ohlcv`. `Loaded` gains a `data: PriceData` field; `Loaded.close` and `Loaded.volume` remain.

---

## 3. New module `quantmodel/technical.py`

Conventions:
- Wide DataFrames (dates × tickers) in and out.
- Every rolling window ends at t.
- Every event is dated at its confirmation bar.
- Every division by range, ATR or volume is NaN-guarded.
- Bars with `repaired=True`, zero range or zero volume are invalid for candle and gap logic, and so is the bar after them.

### 3.1 Frozen parameters (`quantmodel/ta_params.py`)

One `@dataclass(frozen=True) class TAParams`, with a hash printed in every study report. Committed with `docs/TA_PREREGISTRATION.md` before any study is run.

**From the book:**

| Parameter | Value | Page |
|---|---|---|
| Hammer, inverted hammer, shooting star shadow | ≥ 2× body | p21-25 |
| Piercing and star penetration | past the midpoint of the prior body | p29-39 |
| Minor downtrend | 6-15 days | p29 |
| Double top/bottom peak match | within 3% | p64, 67 |
| Double top/bottom trough depth | 10-20%, minimum 10% | p64-65 |
| Peak separation | at least 21 trading days; norm 21-63 | p64-65 |
| Trough separation | at least 20 trading days | p68 |
| Valid break | 3% beyond the level, or 3 consecutive closes | p66 |
| Exhaustion-gap volume | about 2× normal | p74 |
| MA lengths | 21, 50, 89, 150, 200; 5/20, 20/100, 4-9-18 | p85, 88 |
| RSI lines | 70/30; bull 70/40; bear 60/30 | p90, 99-101 |
| Stochastic | 14, 3, 80/20 | p93-94 |
| ADX | above 30 and rising | p102 |
| MACD | 12, 26, 9 | p103 |
| MFI zones | 80/20 | p107 |
| Bollinger | 20, 2σ | p109 |
| Correction | ≥ 10% | p116 |
| Fibonacci levels | 0.236, 0.382, 0.5, 0.618; multiples 1.618, 2.618, 4.23 | p147-149 |
| Reward/risk | ≥ 1.5 | p150, 161 |
| Loss per trade | 2-5% | p162 |
| Sector limit | 10% | p162 |

**Not from the book (pre-registered defaults):**

| Parameter | Value | Note |
|---|---|---|
| ATR | Wilder 14, used everywhere | Notes split between 14 and 20 |
| Volume baseline | median of the prior 50 days | Notes split between 20-day mean and 50-day median |
| Volume expansion | ≥ 1.5× baseline | |
| Zigzag "swing" threshold | `θ = max(5%, 2·ATR14/C)` | Reconciles the two notes' definitions |
| Zigzag "major" threshold | `θ = max(10%, 4·ATR14/C)` | |
| Zone half-width | `max(1%, 0.5·ATR14/C)` | |
| Pivot lookback for zones | 252 days | Motivated by p52 |
| Breakout channel | 63 days | |
| Gap size floor | 0.5 ATR | |
| Candle small shadow | ≤ 0.10 of range | |
| Candle small body | ≤ 0.30 of range | |
| Candle long body | ≥ 1.5× mean body of the prior 20 days | |
| Candle trend | C[s−1] versus C[s−11], s = first bar of the pattern | |
| Doji | body ≤ 0.05 of range | |
| Rare-doji condition | fewer than 10% of the last 60 bars | |
| MFI period | 14; typical price (H+L+C)/3 | |
| Elder EMA | 13 | |
| RSI range window | 126 days | |
| Bandwidth percentile window | 252 days | |
| Divergence pivot separation | 10-60 days | |
| Moderate divergence tolerance | 1% | |
| Shoulder tolerance | 10% of head height | |
| Decay constants τ | 5 (candles, oscillators), 10 (breakout, gap, divergence, Elliott proxies, climax), 21 (chart patterns) | |
| Maximum event age | 21, 42, 63 days respectively | |

### 3.2 Primitives

```python
def sma(x, n, min_periods=None)
def ema(x, n)                    # ewm(span=n, adjust=False, min_periods=n); alpha = 2/(n+1) (p82)
def true_range(high, low, close)
def atr(high, low, close, n=14)  # Wilder
def rel_volume(volume, n=50)     # V / rolling_median(V.shift(1), n); zero volume -> NaN
def candle_anatomy(open_, high, low, close) -> dict
    # body, rng, upper, lower, clv=(C-L)/R, body_signed=(C-O)/R, shadow_bal=(lower-upper)/R, white, black, valid
def macd(close, fast=12, slow=26, signal=9) -> dict     # macd_pct, signal_pct, hist_pct (each divided by C)
def stochastic(high, low, close, n=14, d=3) -> dict     # k, d
def williams_r(high, low, close, n=14)                  # k - 100; report only
def mfi(high, low, close, volume, n=14)
def bollinger(close, n=20, k=2.0) -> dict               # mid, upper, lower, pctb, width, width_pctile; ddof=0
def adx(high, low, close, n=14) -> dict                 # adx, plus_di, minus_di
def obv(close, volume)
def updown_volume_ratio(close, volume, n=63)            # log(sum V on up closes / sum V on down closes), min 40
def volume_trend(volume, fast=21, slow=126)             # log(mean V fast / mean V slow)
def distribution_days(close, volume, n=25)              # count of V[t] > V[t-1] and C[t] <= C[t-1]
def cmf(high, low, close, volume, n=20)                 # non-book; E and A only
def efficiency_ratio(close, n=63)                       # event-study conditioner only
def elder_impulse(close, ema_n=13)                      # +1, 0, -1
def rsi_range(close, n=14, window=126) -> dict          # floor, ceil, mid, zone
```

The EMA is not seeded with the SMA as p82 describes. The difference decays away and is recorded as a deviation.

### 3.3 Causal pivots

```python
def zigzag(high: pd.Series, low: pd.Series, close: pd.Series, theta: pd.Series) -> pd.DataFrame
    # columns: pivot_pos, pivot_date, price, kind (+1 high / -1 low), confirm_pos, confirm_date
def zigzag_all(data: PriceData, scale: str = "swing") -> dict[str, pd.DataFrame]
def pivot_state(pivots, index, columns) -> dict[str, pd.DataFrame]
    # as of each date, using only pivots with confirm_pos <= t:
    # last_hi, prev_hi, last_lo, prev_lo, their positions, last_kind
def dow_state(ps, close) -> pd.DataFrame
def fib_retracement(ps, high, close) -> dict[str, pd.DataFrame]
```

- **Zigzag rule.** While looking for a high, track the running maximum of High since the last confirmed low. The high is confirmed on the first day t with `C_t ≤ runmax·(1 − θ_t)`, with θ evaluated at t. Lows are symmetric, using the running minimum of Low from the bar after the pivot.
- **Dow state.** +1 if `last_hi > prev_hi` and `last_lo > prev_lo`; −1 if both are lower; otherwise 0. A separate `dow_break` is true when the state is +1 and `C < last_lo` (p152).
- **Retracement depth.** `(Hrun − C)/(Hrun − last_lo)`, where Hrun is the maximum High since `last_lo`'s pivot bar. Clipped to [0, 1.5]; NaN until two pivots exist. One formula covers both a running up-leg and a confirmed pullback.
- **Completed pullback depth.** `(prev_hi − new_lo)/(prev_hi − prev_lo)`, emitted when a new low is confirmed; used for the Fibonacci clustering test.

### 3.4 Support/resistance, breakouts, gaps

```python
def sr_zones(piv: pd.DataFrame, asof_pos: int, px: float, atr_px: float,
             lookback: int = 252) -> list[dict]          # level, lo, hi, touches, last_touch_pos, side
def sr_features(pivots, data, atr_, dates) -> dict       # computed on panel dates only
def breakouts(data: PriceData, n: int = 63) -> pd.DataFrame      # long event table
def retests(events, data, atr_, window: int = 20) -> pd.DataFrame
def gaps(data: PriceData, atr_) -> pd.DataFrame          # one row per gap
def islands(gap_table, data, max_len: int = 10) -> pd.DataFrame
```

- **Zones.** Confirmed swing pivots of both kinds from the last 252 days, sorted by price and merged greedily while the next price is within the half-width of the running zone mean.
- **Zone features.** `dist_res_atr = (nearest zone above − C)/ATR` and `dist_sup_atr = (C − nearest zone below)/ATR`, each capped at 10; 10 when no zone exists on that side. Touch counts go to the report and the event study.
- **Breakout.**
  - Level `X_t = max(High[t−63 .. t−1])`.
  - On the first close above X, freeze the level as `L*` at day s.
  - The event is the first day `t ≤ s+10` with `C_t ≥ 1.03·L*`, or with three consecutive closes above `L*`.
  - Volume-confirmed if the maximum volume over [s, t] is at least 1.5× the baseline at s−1.
  - Mirror for breakdowns.
- **Gap.** Up gap if `L_t > H_{t−1}`, with `g = (L_t − H_{t−1})/ATR_{t−1} ≥ 0.5` and both bars valid.
- **Gap class**, known on the gap day:
  - *Exhaustion*: prior 63-day return in the stock's own top decile over the trailing year (or C more than 3 ATR above its 20-day SMA), volume at least 2× baseline, and g in the top quartile of the stock's own trailing gaps.
  - *Breakaway*: prior 20-day range at most 2.5 ATR, the close beyond the 20-day extreme, and volume at least 1.5× baseline.
  - *Runaway*: prior 20-day return in the gap direction above 1.5 times its 20-day sigma, and volume above baseline.
  - *Common*: everything else.
- **Fill.** The first later day with `L ≤ H[gap−1]`, dated on that day.
- **Island.** An up gap at a and a down gap at b, 1-10 bars later, with `min(L[a..b−1]) > max(H[a−1], H[b])`. Dated at b; mirrored for bottoms.

### 3.5 Pattern detectors

Each returns a long event table: `ticker, date, kind, direction, level, target, stop, strength, vol_confirmed`.

```python
def candle_patterns(data: PriceData) -> pd.DataFrame
def double_tops_bottoms(pivots, data) -> pd.DataFrame
def head_shoulders(pivots, data) -> pd.DataFrame
def rounded(data, window: int = 126) -> pd.DataFrame
def divergences(pivots, data, indicator: pd.DataFrame, name: str) -> pd.DataFrame
def elliott_proxies(pivots, data) -> pd.DataFrame        # breakout_123, pullback_resume, wave5_exhaust
def oscillator_events(data) -> pd.DataFrame              # rsi_recross, stoch_zone_cross, macd_cross
def climax_volume(data) -> pd.DataFrame
def first_sharp_dip(data, atr_) -> pd.DataFrame
def events_to_wide(events, index, columns, kinds=None) -> pd.DataFrame   # signed int8
def decay(events_wide, tau: float, max_age: int) -> pd.DataFrame         # sum of sign * exp(-age/tau)
```

**Candles** (B body, R range, US and LS upper and lower shadow; "down" means C[s−1] < C[s−11]):

| Pattern | Rule | Dated |
|---|---|---|
| Hammer | down; LS ≥ 2B; US ≤ 0.1R; confirmed by O[t+1] > C[t] and C[t+1] > O[t+1] | t+1 |
| Hanging man | up; same shape; confirmed by C[t+1] < C[t] | t+1 |
| Inverted hammer | down; US ≥ 2B; LS ≤ 0.1R; B ≤ 0.3R; confirmed by a white bar | t+1 |
| Shooting star | up; O[t] > C[t−1]; US ≥ 2B; LS ≤ 0.1R; B ≤ 0.3R; confirmed by a black bar, or a gap down with a lower close | t+1 |
| Bullish engulfing | down; black or doji at t−1; white at t; O[t] < C[t−1]; C[t] > O[t−1] | t |
| Bearish engulfing | mirror | t |
| Piercing | down; long black at t−1; white at t; O[t] < L[t−1]; midpoint(t−1) < C[t] < O[t−1] | t |
| Dark cloud cover (non-book) | mirror of piercing | t |
| Bearish harami | up; long white at t−1; black at t with its body inside the prior body; confirmed by C[t+1] < C[t]; `is_cross` if t is a doji | t+1 |
| Bullish harami | mirror | t+1 |
| Evening star | up; long white at t−2; B[t−1] ≤ 0.3R with its body above C[t−2]; black at t; C[t] ≤ midpoint(t−2) | t |
| Morning star | mirror, plus O[t] above the middle body (p43) | t |
| Doji | B ≤ 0.05R; "significant" only if rare, and after a long white bar in an uptrend or with RSI above 70 | t+1 if the next close is lower |

`strength` records volume ≥ 1.5× baseline, shadow/body ratio, gap size and penetration, for the enhancement split.

**Double top** (swing pivots P1, T, P2; event on the confirmed break):
- P1 is a 126-day high with a positive 126-day return.
- `|P2/P1 − 1| ≤ 3%`.
- `(P1 − T)/P1 ≥ 10%`; a flag records whether it is also ≤ 20%.
- P1 and P2 at least 21 trading days apart; a flag for the 21-63 norm.
- Trigger: first close below `0.97·T`, or three closes below T, within 42 days of P2's confirmation.
- Invalidated by a close above `max(P1, P2)`.
- Target `T − (P1 − T)`. Stop `max(P1, P2)`.
- `vol_confirmed` if break-day volume is at least 1.5× baseline.
- **Double bottom** is the mirror, with at least 20 days between troughs, and it requires `vol_confirmed`.

**Head and shoulders** (last five alternating swing pivots H1, L1, H2, L2, H3):
- Prior uptrend: H1 is a 126-day high.
- H2 above both H1 and H3; `|H1 − H3| ≤ 10%` of head height; L2 below H1.
- Neckline through L1 and L2, extrapolated.
- Trigger: the valid-break rule on the neckline within 30 days of H3's confirmation.
- Target: neckline minus head height at the head date.
- Strength: neckline slope sign, and falling volume across the three rallies.
- **Inverse** is the mirror, and is rejected unless breakout volume is at least 1.5× baseline and volume on the final rally exceeds volume on the right-shoulder decline.

**Rounded bottom:** a quadratic fit to log C over 126 days with positive curvature, the fitted minimum in the middle third and R² ≥ 0.6; the same fit to log V also convex; event on the first close above the window's left-rim price. Top is the mirror.

**Divergence** (at confirmation of swing low p2, against the previous confirmed swing low p1, 10-60 days apart):
- Strong bullish: `Low[p2] < Low[p1]` and `I[p2] > I[p1]`.
- Moderate bullish: lows within 1% and `I[p2] > I[p1]`.
- Bearish: mirror on highs.
- Indicators: RSI14, `macd_pct`, MFI14, and stochastic %D for the study only.

**Elliott proxies:**
- `breakout_123`: swing pivots L0 < H1 > L2 with L2 > L0 and `(H1 − L2)/(H1 − L0)` in [0.382, 0.786]; event on the first close above H1; stop L2; targets `L2 + {1.618, 2.618}·(H1 − L0)`.
- `pullback_resume`: Dow state +1, C above SMA200, SMA50 above SMA200, `retr_depth` between 0.236 and 0.618 in the last 10 days; event on the first close above the prior 5-day high; stop at the 61.8% level.
- `wave5_exhaust`: a new swing high above the previous one with `volume_trend` < 0 at the high, then the first close below `last_lo`.

**Oscillator events:**
- RSI re-cross of 30 from below (+) or 70 from above (−).
- %K crossing %D with the prior value below 20 (+) or above 80 (−).
- MACD histogram sign change, weighted by `|macd_pct|` relative to its trailing 252-day median and capped at 2.

**Climax:** volume above 3× its 63-day median, with `|return|` above twice the 63-day sigma.

**First sharp dip:** a fall of at least 2 ATR within 5 days, after 63 or more days above SMA50.

### 3.6 Feature block and snapshot

```python
def ta_feature_block(data: PriceData, benchmark: pd.Series | None, level: str = "core",
                     dates: pd.DatetimeIndex | None = None) -> dict[str, pd.DataFrame]
def ta_snapshot(data: PriceData, ticker: str, benchmark: pd.Series | None) -> dict   # for analyze
```

**Core block (14 features):**

| Feature | Formula | Encoding |
|---|---|---|
| `updown_vol_63` | `updown_volume_ratio` | ranked |
| `vol_trend_21_126` | `volume_trend` | ranked |
| `macd_hist_pct` | MACD histogram / C | ranked |
| `bb_width_pctile` | percentile of Bollinger width in its own 252 days | ranked |
| `rsi_mid_126` | (126-day min + max of RSI14) / 2 | ranked |
| `adx_14` | Wilder ADX | ranked |
| `clv_21` | 21-day mean of (C−L)/R, min 15 valid bars | ranked |
| `shadow_bal_21` | 21-day mean of (LS−US)/R | ranked |
| `overnight_21` | 21-day sum of log(O_t / C_{t−1}) | ranked |
| `retr_depth` | section 3.3, swing scale | ranked |
| `dist_res_atr` | section 3.4 | ranked |
| `dist_sup_atr` | section 3.4 | ranked |
| `breakout_state` | direction × (1 if volume-confirmed, else 0.5) × exp(−age/10), age ≤ 42 | raw |
| `gap_signal` | sign × min(g,5)/5 × min(relative volume,3)/3 × exp(−age/10) of the latest gap, age ≤ 42 | raw |

**Full block (core plus 16):**

| Feature | Formula | Encoding |
|---|---|---|
| `stoch_d` | %D(14,3) | ranked |
| `mfi_minus_rsi` | MFI14 − RSI14 | ranked |
| `bb_pctb` | Bollinger %b | ranked |
| `ma_stack` | count of C>SMA21, SMA21>SMA50, SMA50>SMA150, SMA150>SMA200 | ranked |
| `sma200_slope_21` | SMA200[t]/SMA200[t−21] − 1 | ranked |
| `distrib_days_25` | `distribution_days` | ranked |
| `elder_impulse_10` | 10-day mean of the impulse state | ranked |
| `dow_state` | major-scale Dow state | raw |
| `gap_unfilled` | ±1 for an unfilled gap ≤ 42 days old with volume ≥ 1.5× baseline | raw |
| `candle_net` | decay(τ 5, age ≤ 21) of signed confirmed candles | raw |
| `div_score` | decay(τ 10, age ≤ 42); strong 1, moderate 0.5; RSI + MACD + MFI | raw |
| `reversal_pattern_score` | decay(τ 21, age ≤ 63) of double, head-and-shoulders and rounded events | raw |
| `elliott_proxy_score` | decay(τ 10, age ≤ 42): `breakout_123` +, `pullback_resume` +, `wave5_exhaust` − | raw |
| `osc_event_score` | decay(τ 5, age ≤ 21) of oscillator events | raw |
| `climax_vol` | signed decay(τ 10, age ≤ 42) | raw |
| `mkt_state` | benchmark: +1 above a rising SMA200, −1 below a falling one, else 0; same value for every stock | raw |

Raw event features are 0 when there is no event and NaN only before the stock has 252 bars. `mkt_state` cannot change a cross-sectional rank by itself; it is there for the trees to interact with, per the p112 toolkits.

---

## 4. Wiring into `features.py`, the panel, the model and the CLI

### 4.1 `features.py`

- `FEATURE_INFO` and `FEATURES` (the 17) are not touched, and the baseline code path is not reordered.
- Add:

```python
TA_FEATURE_INFO_CORE: dict[str, str]
TA_FEATURE_INFO_FULL: dict[str, str]          # core plus 16
RAW_FEATURES: frozenset[str]                  # the sparse/ordinal ones listed above
def feature_list(ta: str = "off") -> list[str]            # FEATURES, plus the chosen block
def compute_features(close, volume=None, benchmark=None, *,
                     ohlc: PriceData | None = None, ta: str = "off") -> dict[str, pd.DataFrame]
def build_panel(close, features, dates, horizon,
                raw_features: frozenset[str] = frozenset()) -> pd.DataFrame
```

- `compute_features` builds the 17 exactly as now, then, if `ta != "off"`, merges `technical.ta_feature_block(ohlc, benchmark, ta)`. It raises a clear error if `ohlc` is missing or lacks O/H/L.
- `build_panel`: for names in `raw_features`, the model column holds the raw value, unranked. Everything else is ranked as today. `raw_{name}` is still written for all. The row filter on `raw_mom_12_1` is unchanged.

### 4.2 `config.py`

```python
ta_features: str = "off"           # "off" | "core" | "full"
stop_mode: str | None = None       # None | "pct" | "atr" | "swing"
stop_pct: float = 0.10
stop_atr_k: float = 3.0
stop_fill: str = "next_open"       # or "intraday"
stop_trail: str | None = None      # None | "breakeven"
profit_target_r: float | None = None
risk_budget: float | None = None   # e.g. 0.02
rr_min: float | None = None        # e.g. 1.5
rr_mode: str = "levels"            # or "quantile"
regime_ta_rules: tuple[str, ...] = ()
regime_trend_rule: str = "sma200"  # "sma200" | "sma200_1d" | "sma200_3pct" | "dow"
```

### 4.3 `model.py`

- `walk_forward_predict(..., features: list[str] | None = None)` and `fit_latest(..., features=None)`. `None` means `FEATURES`. Replace the three `[FEATURES]` uses.
- `BOOK_WEIGHTS` is unchanged.
- `book_score(panel, weights=BOOK_WEIGHTS)` gains the optional `weights` argument, so candidate book rules can be scored offline without editing the constant.

### 4.4 `backtest.py`, `analyze.py`, `cli.py`

- `run_backtest(..., ohlc: PriceData | None = None)` passes `ohlc` and `cfg.ta_features` to `compute_features`, `RAW_FEATURES` to `build_panel`, and `feature_list(cfg.ta_features)` to `walk_forward_predict`.
- `analyze.latest_predictions(..., ohlc=None)` does the same.
- CLI:
  - `--ta-features {off,core,full}` on `backtest`, `ablation`, `rank`, `analyze`.
  - The stop, risk and reward/risk flags of section 6.
  - `--save-pred PATH` and `--load-pred PATH`.
  - New commands `ta-study` (section 7) and `overlay-study`.
  - Output files get a `_ta-core` or `_ta-full` suffix so the baseline is never overwritten.

---

## 5. `analyze`: "Technical checklist (NCFM workbook)"

`stock_report(ticker, table, regime, horizon, ta: dict | None = None)` appends one section built from `technical.ta_snapshot`. Every line is PASS / FAIL / MIXED / n/a with the page reference. A header states that none of it carries model weight unless the study table says so.

1. **Top-down (p11).** Index Dow state and above/below SMA200; sector's 6-month return rank among sectors; stock's rank within its sector.
2. **Trend (p84-86, 128, 163).**
   - Dow state at swing and major scale, with the last two highs and lows and their confirmation dates.
   - Weekly Dow state from `resample_ohlc`.
   - MA stack; SMA200 slope; ADX value and whether it is above 30 and rising.
   - "In a ≥ 10% correction within an uptrend" (p116).
3. **Support and resistance (p46-52).**
   - The two nearest zones on each side: level, band, touches, last touch date, distance in % and ATR.
   - Role-reversed zones marked; three-touch zones labelled triple top/bottom.
   - Last valid breakout or breakdown, with volume flag and retest status.
4. **Patterns in the last 63 days (p53-74).** Each with its confirmation date, neckline, measured target labelled "rough guide" (p55), whether volume confirmed, and neckline slope.
   - Double top/bottom, head and shoulders, rounded.
   - Gaps with ex-ante class and filled/unfilled; island.
5. **Candles in the last 10 days (p21-42).** Confirmed patterns with dates; the book's short horizon stated.
6. **Indicators, at most five in the agreement count (p80).**
   - RSI14 with range regime (bull 40-80, bear 20-60) and the p100-102 reading: "RSI above 70 in an uptrend is not a sell".
   - MACD line, signal, histogram, centerline state, last cross date.
   - Stochastic %K/%D, with %R shown as the same number shifted.
   - MFI; Bollinger %b and squeeze flag; Elder impulse.
   - Confirmed divergences in the last 42 days.
   - Agreement count over {trend, MACD, RSI regime, volume, Bollinger}.
7. **Volume (p132, 163).** Up/down volume ratio, 21-versus-126-day volume trend, distribution days in 25, CMF(20), last climax day.
8. **Fibonacci (p147-151).** Last leg low and high with dates, current retracement depth, the 23.6/38.2/50/61.8% prices, and "beyond 61.8%: wave-4 entry invalid" (p150).
9. **Stop and size (p159-162).**
   - Three stop candidates: below the nearest support zone or last swing low, the 61.8% level, and 3 ATR.
   - For each: stop distance, loss at the suggested weight (`w × distance`), PASS if ≤ 2%, MIXED if ≤ 5%, FAIL above.
   - The weight at which loss equals 2%.
10. **Reward/risk (p150, 161).** `(nearest resistance or active pattern target − price) / (price − stop)`, PASS if ≥ 1.5; "no overhead resistance within a year" when at highs. The model's `q90/|q10|` is shown beside it, labelled as a different quantity.
11. **Honesty line.** A link to `docs/TA_RESULTS.md` and each item's measured result (passed, failed, or untestable with its event count).

`regime_summary` gains report-only keys:
- `breadth_above_200d`, `breadth_dow_up`, `rsi_breadth_imbalance`;
- `index_dow_state`, `index_rsi_zone`;
- `index_confirmation` (NIFTY 50 versus Midcap 50: one at a 126-day high within 21 days while the other has had none in 63);
- `distribution_breadth`.

---

## 6. Portfolio and risk options (Ch.7), all default OFF

### 6.1 Stop overlay

```python
def _simulate_with_stops(weights_by_date, close, open_, low, cost_bps, cfg,
                         stop_levels: dict[pd.Timestamp, pd.Series]
                         ) -> tuple[pd.Series, pd.Series, pd.DataFrame]
    # daily returns, turnover, stop log (ticker, entry, stop date, exit price, later 21-day return)
```

- A daily loop over position values inside each rebalance period. `_simulate` stays as is and is used whenever `cfg.stop_mode is None`.
- **Stop set at entry**, on the rebalance close:
  - `pct`: entry × (1 − `stop_pct`).
  - `atr`: entry − `stop_atr_k` × ATR14.
  - `swing`: the last confirmed swing low, less 0.5 ATR.
- **Default trigger and fill**: a close below the stop on day d, exit at the open of d+1. This assumes no intraday fill. The `intraday` variant is a sensitivity only: triggered when the Low touches the stop, filled at `min(stop, Open)`.
- Proceeds sit in cash until the next rebalance. Cost is charged on the weight sold.
- A name held across rebalances keeps its entry and stop. A stopped name may be bought again at the next rebalance.
- `stop_trail="breakeven"`: once the close reaches entry + 1R, the stop moves to entry (p161).
- `profit_target_r=m`: exit at the next open after a close at or above entry + m·R.

### 6.2 Risk budget and reward/risk filter

- **Risk budget.** After `select_and_weight`: `w_i = min(w_i, risk_budget / stop_distance_i)`, with the excess left in cash. It will rarely bind: at a 12% cap it needs a stop more than 16.7% away.
- **Reward/risk filter.** Names below `rr_min` go into `select_and_weight(exclude=...)`.
  - `levels` mode: `(resistance − C)/(C − stop)`, infinite when no resistance exists.
  - `quantile` mode: `q90/|q10|`. It is allowed only after a new `metrics.quantile_coverage(pred, realized)` shows out-of-sample coverage of q10 and q90 within 3 points of nominal.
- **Sector cap and holdings count.** `--sector-cap 0.10` and `--top-n 6|8` already exist. Note that `_pick` then allows one name per sector, so cash will rise.

### 6.3 Cheap grid

`overlay-study --load-pred` re-simulates the whole grid from saved predictions:
- stops {none, pct 10/15/20, atr 3, swing} × trail {none, breakeven};
- risk budget {none, 2%, 5%};
- reward/risk {none, 1.5 in levels mode};
- sector cap {10, 20, 30}% × top_n {6, 8, 12, 16};
- trend rule {sma200, sma200_1d, sma200_3pct, dow};
- regime TA rules, each a −0.10 cut only: `breadth_below_40`, `index_divergence`, `idx_dow_down`.

Every cell is reported with CAGR, Sharpe, max drawdown, turnover, after-tax CAGR, number of stops and the share of stopped positions that recovered within 21 days. A new `metrics.losing_streaks` adds the hit rate and longest losing run (p159-161).

No cell becomes a default from this grid alone. The regime series is one history with about 20-30 switches, so results are descriptive.

---

## 7. Build sequence, tests and compute budget

### 7.1 Steps

| # | Step | Effort | Tests added |
|---|---|---|---|
| 0 | Freeze golden values from the current code: synthetic seed-1 `ml_score` checksum, `compute_features` checksum, `clean_prices` output. Confirm Yahoo is reachable. | 0.5 h | `test_baseline_golden` |
| 1 | Data layer (section 2) | 4 h | `clean_prices` bit-identical; `clean_ohlcv().close == clean_prices(close)`; repaired bars have L ≤ O,C ≤ H and no gap across a demerger; synthetic close/volume unchanged for old seeds; `resample_ohlc` uses completed bars only; `ohlc=False` cache key unchanged |
| 2 | `ta_params.py` and `docs/TA_PREREGISTRATION.md`, committed before step 6 | 1.5 h | Parameter-hash test |
| 3 | Primitives (3.2) | 3 h | Hand-computed fixtures: %K worked example p93 (50, 40, 55 gives 66.7); EMA multiplier 18.18% for n=10; MACD above 0 iff EMA12 > EMA26; %R = %K − 100; MFI and %K within [0, 100]; Bollinger at constant price |
| 4 | Zigzag, pivot state, Dow state, retracement (3.3) | 4 h | **Truncation test**: results on `data[:cut]` equal results on full data for every row confirmed by `cut`. A sawtooth fixture yields the exact pivots. No pivot is confirmed before price has reversed by θ |
| 5 | Zones, breakouts, gaps, all detectors (3.4-3.5) | 10 h | One constructed fixture per detector that fires exactly once on the right date; negative fixtures (peaks 5% apart, peaks 10 days apart, inverse head and shoulders without volume); the truncation test over every event table; repaired bars never produce gaps or candles |
| 6 | `quantmodel/eventstudy.py` and the `ta-study` command | 6 h | A planted drift is recovered; a noise market gives a maximum \|t\| below 3.5 at a fixed seed; the matched control excludes event rows |
| 7 | Feature block and wiring (3.6, section 4) | 4 h | `--ta-features off` reproduces the step-0 golden values exactly; look-ahead truncation test over all 30 TA features; raw features are not ranked; `test_no_edge_on_pure_noise` repeated with `ta="full"` on synthetic OHLC |
| 8 | `analyze` section and regime report keys (section 5) | 4 h | Snapshot test on synthetic data; stop and reward/risk arithmetic; the report renders with no events |
| 9 | Stop overlay, risk budget, reward/risk filter, `overlay-study` (section 6) | 6 h | With stops off, `_simulate_with_stops` equals `_simulate`; a crash fixture is exited at the next open; a gap through the stop fills at the open, not the stop; weights never exceed caps; a stopped name pays cost once |
| 10 | Run the studies and the full runs; write `docs/TA_RESULTS.md` and `docs/TA_BOOK.md` (concept-to-code map from section 1); update METHODOLOGY and RESULTS | 5 h plus compute | — |

Total: about 48 hours of implementation.

### 7.2 Event-study harness

```python
def event_study(events: pd.DataFrame, data: PriceData, horizons=(1, 3, 5, 10, 21, 63),
                entry: str = "close", controls: dict[str, pd.DataFrame] | None = None,
                min_events: int = 100) -> pd.DataFrame
def residual_ic(feature: pd.DataFrame, panel: pd.DataFrame, base=FEATURES) -> dict
def placebo_levels(...); def first_passage_baseline(...)
def bh_adjust(pvalues: pd.Series, q: float = 0.10) -> pd.Series
```

- **Outcome**: forward return in excess of the same-date universe mean.
- **Control**: non-event stocks on the same date in the same `ret_1m` × `vol_63` tercile cell.
- **Inference**: t-statistic on the monthly mean difference, Newey-West for horizons beyond 21 days, also reported net of 20 bps.
- **Power**: any study with fewer than 100 events, or fewer than 36 event months, is reported as "untestable in this universe".
- **Bar**: `|t| ≥ 3` and Benjamini-Hochberg at q = 10% across the whole registered list.
- **Periods**: 2010-2022 and 2023-2026 shown separately.
- **Reporting**: every result is published, failures included, with the survivorship caveat beside every long-side result.

Registered studies, one specification each:
- Candles, pooled and per pattern.
- Confirmed versus unconfirmed; enhancement split; harami cross.
- Zone bounce versus placebo levels; zone strength; role reversal.
- Breakout 2×2 (filter × volume).
- Double and head-and-shoulders completions; target first-passage.
- Gap continuation by class; time to fill.
- MA crossover family, book lengths only.
- RSI 2×2 (trend × ≤40 / ≥70); re-cross versus level.
- MACD cross by distance tercile and by ADX tercile.
- Divergence versus new-low baseline.
- Bollinger outside-band sign; squeeze versus forward absolute return and pinball loss.
- Toolkit 3×2 table.
- Elder impulse at 1-5 days with costs.
- Dow state residual IC; Fibonacci clustering and the step at 0.618 versus placebo levels.
- `breakout_123`, `pullback_resume`, climax, first dip, pivot-duration asymmetry.
- `residual_ic` for all 30 features.

### 7.3 Full walk-forward runs (maximum four)

| Run | Feature set | Purpose | Estimated time |
|---|---|---|---|
| A | 17 baseline, new OHLC cache, `--save-pred` | Paired baseline; checks IC is near 0.040; feeds `overlay-study` | 45 min |
| B | 17 + core (31) | The registered primary test | about 80 min |
| C | 17 + full (47) | "Everything the book defines"; also tests p80's "more than five is futile" | about 2 h |
| D | Conditional | If B or C passes: the same block on `us_large` as an independent-market replication. If neither passes: India with the features that cleared the `residual_ic` bar, reported as exploratory because the set was selected on outcomes | 45-90 min |

**Decision rule, fixed now** (using a new `metrics.paired_ic_test(ic_a, ic_b)`):
- The block becomes the default only if the monthly ML IC difference against Run A has a paired t of at least 2.24 (Bonferroni for the two blocks B and C).
- And the difference is not negative in any of 2010-14, 2015-19 and 2020-26.
- And it is not negative in 2023-26.
- Otherwise `--ta-features` stays `off`, the block ships as an option, and RESULTS.md says it did not help.

Portfolio CAGR is reported but is not a criterion.

### 7.4 Gate for `BOOK_WEIGHTS` (scored offline, no ML run)

Three candidates only, each at a fixed weight of +0.06, scored through `book_score(panel, weights=...)`:
- (a) `updown_vol_63` (p132).
- (b) `pullback_in_uptrend`: `1[trend_200 > 0 and sma_50_200 > 0] × rank(−ret_1m)` (p102, 170).
- (c) `breakout_state` (p12, 112).

A candidate enters `BOOK_WEIGHTS` only if all hold:
- its residual IC has `|t| ≥ 3` in the claimed direction on India;
- the sign is the same in all three sub-periods;
- the sign is the same on US and ASX;
- it raises the book-score IC with a paired t of at least 2;
- it survives the Benjamini-Hochberg adjustment.

The realistic outcome is that few or none pass. That is reported as the result.

### 7.5 Risks to plan for

- **Baseline shift.** The new download will change adjusted closes slightly, so Run A may not print exactly 0.040. That is why A is rerun instead of quoted.
- **Bad OHLC on older NSE bars.** Yahoo's O/H/L can be zero or equal to the close on old bars. `sanitize_ohlc` flags them, and `ta-study` must print the share of flagged bars per year before any candle or gap result is read.
- **Event counts.** Seventy-four names give few double-top, head-and-shoulders and island events. The harness reports counts first and stops below the floor; it does not loosen parameters.
- **NSE close convention.** The NSE close is a last-half-hour average, so shadows are distorted. This is stated in the candle results.

### Critical Files for Implementation
- /home/user/MASCOM/quant/quantmodel/data.py
- /home/user/MASCOM/quant/quantmodel/features.py
- /home/user/MASCOM/quant/quantmodel/model.py
- /home/user/MASCOM/quant/quantmodel/backtest.py
- /home/user/MASCOM/quant/tests/test_quantmodel.py

New files: /home/user/MASCOM/quant/quantmodel/technical.py, /home/user/MASCOM/quant/quantmodel/ta_params.py, /home/user/MASCOM/quant/quantmodel/eventstudy.py, /home/user/MASCOM/quant/docs/TA_PREREGISTRATION.md, /home/user/MASCOM/quant/docs/TA_RESULTS.md, /home/user/MASCOM/quant/docs/TA_BOOK.md. Also touched: /home/user/MASCOM/quant/quantmodel/analyze.py, cli.py, config.py, regime.py, metrics.py.