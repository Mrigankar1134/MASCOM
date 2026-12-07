# NSE NCFM Technical Analysis Module: reading notes, PDF pages 1-45

Read in full, charts included, by a reader agent. PDF page numbers equal the
printed page numbers. Covers Chapter 1 (Introduction) and Chapter 2 (Candle
charts).

**Headline:** the candle chapter gives few hard numbers. The only numeric
thresholds in pages 1-45 are:

* shadow at least 2× the body (hammer, inverted hammer, shooting star);
* close at least halfway into the prior body (piercing, morning and evening
  star);
* a "minor" downtrend of 6-15 trading days (piercing);
* doji: open equals close "within a few ticks".

Everything else ("small body", "long candle", "uptrend apparent") is
qualitative. The charts are annotated illustrations (1989-90 US futures and
Dow charts) and add no thresholds. An implementation must choose the missing
parameters before looking at results. They are marked NOT FROM THE BOOK below.

## 1. Page-by-page notes

**Admin and blank pages:**

* p1: cover.
* p2: NCFM test-fee table.
* p3-6: contents.
* p7: curriculum weights (Ch1 12, Ch2 candles 13, Ch3 patterns 20,
  Ch4 indicators 20, Ch5 strategies 12, Ch6 Dow/Elliott 12, Ch7
  psychology/risk 11) and the 2013 copyright.
* p8: blank.
* p44-45: model questions.

### Chapter 1: Introduction

* **p9.** TA is the "art and science of forecasting future prices based on an
  examination of the past price movements". Inputs are prices, volumes and
  open interest, at timeframes from 1-minute to monthly. Three Dow-derived
  bases: price discounts everything; price movements are not totally random;
  "what" matters more than "why".
* **p10.** Price "fully reflects all the possible material information". TA
  "is a trend following system"; "prices move in trends". It claims universal
  applicability.
* **p11.** A top-down procedure:
  1. Check the index first.
  2. If the broad market is bullish, pick sectors.
  3. Narrow to 3-5 industry groups.
  4. Look at 10-20 stock charts per industry.
  5. Pick 3-5 per group, leaving 9-12 stocks; optionally cut to the best 3-4.

  Three assumptions: the market discounts everything; price moves in trends
  ("once a trend has been established, the future price movement is more
  likely to be in the same direction"); history repeats.
* **p12.** Price "generally leads the economy by 6 to 9 months". Accumulation
  precedes advances, distribution precedes declines. "Open, high, low and
  close reflect forces of supply and demand." A trading range is deadlock: a
  break above its upper band means demand is winning, below its lower band
  that supply is winning.
* **p13.** A chart shows reactions to events, volatility, volume and the
  "relative strength of the stock versus the index". TA is for timing:
  "fundamental analysis is used to decide what to buy and technical analysis
  is used to decide when to buy". A breakout above resistance, or buying near
  support, "can improve returns". If a stock "has already advanced
  significantly, it may be prudent to wait for a pullback". Weaknesses:
  analyst bias, room for interpretation, and signals that come "too late".
* **p14.** "Always another level"; "not all the signals work"; "what works
  for one particular stock may not work for another" (a 50-day MA for
  Infosys, a 70-day one for Reliance). "It is more important to control risk
  than to maximize profits"; "your capital is your opportunity".
* **p15.** The market is "80% psychological and 20% logical". TA "is more an
  art form than a science".

### Chapter 2: Candle charts

* **p16-17.** A line chart joins the closes. A bar chart shows high, low,
  open and close. Range = High − Low.
* **p18-19.** Candle anatomy:
  * real body = open to close;
  * upper shadow = high − max(open, close);
  * lower shadow = min(open, close) − low;
  * white = close > open ("buying pressure"); black = close < open ("selling
    pressure").
* **p20.** Candles give "the psychology of short term trading". The horizon
  is explicitly short term.
* **p21. Hammer.** Candles are best "combine[d] with other technical analysis
  tools" to "select entry and exit points". Criteria:
  1. Lower shadow at least 2× the body.
  2. No upper shadow, or a very small one.
  3. Body at the upper end of the range; colour unimportant, white "slightly
     more bullish".
  4. "The following day needs to confirm the Hammer signal with a strong
     bullish day."

  It occurs in a downtrend.
* **p22. Hammer enhancements:** a longer lower shadow; large volume ("blow
  off day"); a gap down, "provided the day after the Hammer signal opens
  higher". Confirmation is "a higher open with yet a still higher close on
  the next trading day". **Hanging man:** the same shape in an uptrend; it
  "requires confirmation during the next trading session" (the form of
  confirmation is not specified).
* **p23-24. Inverted hammer:** small body, upper shadow "at least two times
  greater than the body", little or no lower shadow, at the bottom of a
  decline. "A positive day is required the following day to confirm."
  Enhancements: a longer upper shadow, a gap down, large volume, a higher open
  the next day.
* **p24. Star:** "a small real body that gaps away from the large real body
  preceding it" (the bodies must not overlap).
* **p24-25. Shooting star:**
  1. Upper shadow at least 2× the body.
  2. "Prices gap open after an uptrend."
  3. Small body near the low; black is "slightly more bearish".
  4. Lower shadow "virtually non-existent".
  5. Confirmation the next day "with a black candle or better yet, a gap down
     with a lower close".

  Large volume helps, "although it is not a necessity".
* **p26.** In the book's own example chart, shooting stars 1-3 sit inside an
  advance that kept rising. Its examples include signals that failed.
* **p26-27. Bullish engulfing**, "a major reversal pattern": the second day
  "opens lower than the previous day's close and closes higher than the
  previous day's open". The prior body must be "completely overshadowed", in
  a decline "even if it has been in short term". Enhancements: a small body
  covered by a large one; large volume; the engulfing body also covers the
  prior day's shadows; a bigger opening gap. The book claims, without
  numbers, that it "can lead to highly profitable trades and consistent
  results".
* **p28. Bearish engulfing:** a small white candle "with short shadows", then
  a large black candle that engulfs it. The example chart is **weekly**.
* **p29.** The example chart is **monthly** (crude oil, 1985-90). **Piercing:**
  in a downtrend, a long black candle; the next session gaps lower but
  "closes at least halfway into the prior black candlestick's real body".
  "With daily candles, the piercing pattern will often end a minor downtrend
  (a downtrend that lasts between six and fifteen trading days)."
* **p30. Piercing criteria:** the second day "opens lower than the trading of
  the prior day" (below the prior low, which is stricter than p29) and closes
  more than halfway up the black candle. Enhancements: a larger gap, longer
  candles, a deeper close. "Large volume during these two trading days is a
  significant confirmation."
* **p31-32. Bearish harami:** in an uptrend, a large white candle, then a
  black candle that opens below the prior close and closes above the prior
  open. "Confirmation is needed. The next day should show weakness."
* **p33-34. Bullish harami** (mirror image): only the **body** has to sit
  inside the prior body (unlike the Western "inside day", which also needs
  the shadows inside). "Further confirmation is required." Volume is usually
  above normal. "Harami crosses" (second candle a doji) "are however less
  reliable as reversal patterns".
* **p35-36. Evening star:** a tall white body; a small body that "gaps above
  the first real body"; a third, black candle closing "at least halfway down
  the white candle". "The optimal Evening Star signal would have a gap before
  and after the star day." Enhancements: long first and third candles, more
  indecision in the middle, both gaps, deep penetration, "big volume".
* **p37-38.** Evening doji star. **Morning star:** a tall black body; a small
  body gapping below; a white candle closing well into the first body. The
  key is the third-day confirmation.
* **p39.** The third candle closes "at least halfway up the black candle of
  two days prior".
* **p40-41. Doji:** "same open and close price", "a significant reversal
  indicator"; open and close "within a few ticks". "This is subjective and
  there are no rigid rules."
  * A near-doji among "a series of very small real bodies" is not
    significant.
  * A doji counts at "an important market junction" or in the "mature part
    of a bull or bear move".
  * "It is better to attend to a false warning than to ignore a real one."
  * Reversal is more likely "if subsequent candlesticks confirm".
  * "Doji sessions are important only in markets where there are not many
    doji."
  * Do not use candles on intraday charts under 30 minutes.
  * A doji at a top is a warning "especially ... after a long white
    candlestick in an uptrend" or when "overbought".
* **p42.** "Doji need more confirmation to signal a bottom than they do a
  top." A correction is "a short-term trend that has duration shorter than
  two months"; bear markets "rarely provide great entry points".
* **p43.** Glossary entry for the morning star: the third candle "opens above
  the middle candle and closes near the center of the first bar's body".
* **p44-45.** The model questions mention "dark cloud cover" and a "bearish
  kicking pattern", which are not defined in pp.1-45.

## 2. Implementable rules (causal, daily OHLCV)

Every candle rule needs Open, High and Low.

**Notation** at day t:

* O, H, L, C, V: open, high, low, close, volume;
* B = |C−O| (body); R = H−L (range);
* US = H−max(O,C) (upper shadow); LS = min(O,C)−L (lower shadow);
* top = max(O,C); bot = min(O,C);
* white = C>O; black = C<O;
* mid(t) = (O+C)/2.

**Parameters NOT FROM THE BOOK** (fix them in advance):

* small shadow: US ≤ 0.10 R (or LS ≤ 0.10 R);
* small body: B ≤ 0.30 R;
* long body: B ≥ 1.5 × the trailing 20-day mean body, using the window up to
  t−1;
* trend: C[t−1] compared with C[t−11] (the book's only number is 6-15 days);
* doji: B ≤ 0.05 R and R > 0;
* large volume: V ≥ 1.5 × the trailing 20-day mean.

| Rule | Pages | Definition |
|---|---|---|
| R1 Hammer | p21-22 | Downtrend; LS ≥ 2B; small US; confirmed at t+1 by O[t+1]>C[t] and C[t+1]>O[t+1]. **The signal is dated t+1.** |
| R2 Hanging man | p22 | Same shape in an uptrend; confirmed by C[t+1]<C[t] (the form is our choice) |
| R3 Inverted hammer | p23-24 | Downtrend; US ≥ 2B; small LS; small body; confirmed by a white day at t+1 |
| R4 Shooting star | p24-26 | Uptrend; O[t]>C[t−1]; US ≥ 2B; small LS; small body; confirmed by a black candle or a gap down with a lower close at t+1 |
| R5 Bullish engulfing | p26-27 | Downtrend; black[t−1] (or doji); white[t]; O[t]<C[t−1]; C[t]>O[t−1]. No confirmation required |
| R6 Bearish engulfing | p28 | Uptrend; small white[t−1]; black[t]; O[t]>C[t−1]; C[t]<O[t−1] |
| R7 Piercing | p29-30 | Downtrend of 6-15 days; long black[t−1]; white[t]; O[t]<L[t−1] (strict) or O[t]<C[t−1] (loose); C[t]>mid(t−1); C[t]<O[t−1] |
| R8 Bearish harami | p31-32 | Uptrend; long white[t−1]; black[t]; O[t]<C[t−1]; C[t]>O[t−1]; confirmed by C[t+1]<C[t]. Doji at t = harami cross, flagged "less reliable" |
| R9 Bullish harami | p33-34 | Mirror of R8; confirmed by C[t+1]>C[t] |
| R10 Evening star | p35-36 | Uptrend; long white[t−2]; small body at t−1 with bot[t−1]>C[t−2]; black[t]; C[t] ≤ mid(t−2) |
| R11 Morning star | p38-39, 43 | Mirror of R10; C[t] ≥ mid(t−2); p43 adds O[t]>top[t−1] |
| R12 Doji | p40-42 | B ≤ 0.05 R. Significant only where doji are rare (under 10% of the last 60 days) and in context (after a long white candle in an uptrend, or overbought by RSI) |
| R13 Top-down filter | p11 | Buy only when the index is bullish and the sector is among the strongest |
| R14 Trend persistence and relative strength | p10-13 | Already covered by mom_*, trend_200, sma_50_200 |

## 3. Feature and signal proposals

**The horizon does not match.** The book says candles are for "short term
trading" and for "entry and exit points"; its one duration number is a
6-15 day minor trend. The model forecasts 21 trading days, and a rare binary
flag gives the trees, with 300 samples per leaf, little to split on.

* **A. Continuous candle-anatomy features**, ranked across stocks (the best
  fit). Trailing 21-day averages of:
  * close location (C−L)/R;
  * lower-shadow share LS/R and upper-shadow share US/R;
  * body share B/R and signed body (C−O)/R;
  * the overnight gap O[t]/C[t−1]−1 compared with the intraday return C/O−1.

  These are the book's "buying/selling pressure" reading (p19) without
  pattern names. Ratios within one bar are not affected by price adjustment.
* **B. Event flags with decay**: exp(−days since the last confirmed pattern
  / 5), plus a net count of bullish minus bearish patterns over 10 and 21
  days. Feed them raw to the trees; ranking sparse flags creates ties.
* **C. Weekly and monthly candles.** The book shows a weekly (p28) and a
  monthly (p29) engulfing. Monthly bars from completed months match the
  month-end rebalance and 21-day horizon, so this is the least mismatched use.
* **D. Index patterns** (R6, R10, R12 on NIFTY BeES): dashboard only, because
  one series gives too few events to set a dial.
* **E. Report-only checklist in `analyze`**: recent confirmed candle signals,
  the top-down check (p11), and "advanced significantly, wait for a
  pullback" (p13).
* **F. Optional execution-timing test**: does delaying a scheduled buy until a
  bullish confirmation (at most k days) beat buying at the rebalance close?

**Plumbing:**

* PriceData needs open, high and low; with `auto_adjust` Yahoo adjusts them
  consistently with the close.
* `clean_prices` must apply the same factor to all four prices, or gap and
  engulfing rules will fire on repair artefacts.
* The synthetic generator needs OHLC so the leakage and noise tests cover the
  new features.
* Confirmed patterns must be dated at the confirmation bar.

## 4. Testable claims

| | Claim | Pages |
|---|---|---|
| C1 | Bullish patterns precede above-normal returns; bearish ones below-normal | |
| C2 | Confirmation improves reliability | p21-41 |
| C3 | Enhancements (shadow length, volume, gap, penetration) add strength | |
| C4 | A harami cross is less reliable than a harami | p34 |
| C5 | A doji is more reliable at tops, and only where doji are rare | p41-42 |
| C6 | A piercing pattern ends 6-15 day downtrends | p29 |
| C7 | Trends persist, and a bullish index helps stock selection | p11 |
| C8 | Price leads the economy by 6-9 months | p12 |

**Method:**

* **Event study:** excess return over the same-date universe mean at 1, 3,
  5, 10 and 21 days. Enter at the signal close, and at the next open as a
  robustness check.
* **Matched baseline:** compare with non-pattern stock-days in the same
  trend context (similar trailing 10-day return and volatility). Otherwise a
  "hammer edge" is just short-term reversal, which ret_1m already captures.
* **Inference:** cluster by date, report t-stats on the monthly mean
  difference, and net of the 20 bps cost.
* **Model level:** add the block to the walk-forward and keep it only if the
  out-of-sample IC improves with a paired t > 2 and survives sub-periods.
* **Multiple testing:** 12 patterns × 5 horizons × 2 confirmation states ×
  free thresholds is hundreds of comparisons. Fix the parameters in advance,
  apply Benjamini-Hochberg or Bonferroni, and add a placebo (reversed trend
  context, or random dates with matched context).
* **Leakage:** extend the no-look-ahead and pure-noise tests to OHLC.

The reader's prior, which is not from the book: published tests of daily
candlestick patterns mostly find little or no edge after costs. Expect a null
result at 21 days.

## 5. What should not be modelled

* **Subjective calls**: "no rigid rules" for doji; "important market
  junction"; "mature part of a move" (p41).
* **"Better to attend to a false warning than to ignore a real one"**
  (p41): a discretionary risk attitude, not a rule.
* **Per-stock parameter tuning** (50-day MA for Infosys, 70-day for
  Reliance, p14): a recipe for overfitting.
* **Narratives and framing**: the psychology stories; "80% psychological"
  (p15); "price discounts everything" (p9-11). The last conflicts with the
  fundamental layer but is no reason to drop it.
* **"Leads the economy by 6-9 months"** (p12): a macro claim that cannot be
  tested inside a cross-sectional ranker.
* **Reliability claims without numbers** (p27): nothing to take on
  authority.
* **Dark cloud cover and bearish kicking**: named but not defined.
* **Outside the data**: intraday candles and open interest.
* **NSE data cautions** (the reader's knowledge, not the book):
  * the NSE close is a weighted average of the last half hour, not the last
    trade, which distorts shadows;
  * circuit-limit days give zero-range bars, so guard every division by R;
  * thin days can show O=H=L=C;
  * unrepaired corporate actions create false gaps.
