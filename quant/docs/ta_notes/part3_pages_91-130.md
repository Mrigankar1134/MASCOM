REPORT: NSE NCFM Technical Analysis workbook, PDF pages 91-130 (all 40 pages read, charts included)

Page numbering: the PDF page index equals the printed page number throughout this range.

What the range covers:
- p91-102: Ch.4 section 4.3.1, the rest of RSI (divergence, real-life problems, range shift), Stochastic, Williams %R.
- p102-107: 4.3.2 MACD.
- p107-109: Money Flow Index.
- p109-110: Bollinger Bands.
- p110-115: 4.4 "Using multiple indicators", the regime-by-regime tool kit.
- p115-119: Ch.4 glossary and model questions.
- p120-126: Ch.5 Trading Strategies (day trading, Elder impulse system).
- p127-130: start of Ch.6 Dow Theory (principles 1-3; continues past p130).
- Not in this range: Elliott Wave detail and Fibonacci. ADX is only mentioned (p102); its formula is not given here.

Repo context checked (read-only): `quantmodel/features.py` has 17 features, all close/volume only, with `_rsi` as a Wilder EWM. `data.py` `PriceData` holds only `close` (auto-adjusted) and `volume`. `regime.py` cuts exposure when the index is below its 200-day average, among other dials. The universe is 50-70 names, the label is 21-day relative return, and training is 8 years walk-forward, refit quarterly, with a 21-day purge and 5-day embargo.

============================================================
1. PAGE-BY-PAGE NOTES
============================================================

p91. Top chart: Silver daily with RSI, horizontal lines at about 70 and 30. A BUY is circled where RSI dips below 30 and comes back. A SELL is circled where RSI exceeds 70 and falls back. A third circle is labelled "FAILURE IN UPTREND": an overbought sell signal that failed while price kept rising. Caption: "buy and sell points and also the failure in trending market".
4.3.1.4 Divergence: "If the price makes a new higher peak but the momentum does not make a corresponding higher peak this indicates there is less power driving the new price high... a reversal could be expected." The mirror holds for troughs ("a reversal upward could soon be expected"). "A bullish divergence represents upward price pressure and a bearish divergence represents downward price pressure."

p92. Two schematic diagrams.
- "Strong Divergence": bullish = price lower low with indicator higher low; bearish = price higher high with indicator lower high.
- "Moderate Divergence": bullish = price equal lows (double bottom, flat line) with indicator higher low; bearish = price equal highs (double top) with indicator lower high.
- Wipro chart (RSI lines at about 70 and 30): positive divergence "A" over roughly Aug-Oct (price trending down, RSI troughs rising from about 30). Two negative divergences "B" (price rising over 3-5 weeks, RSI peaks falling near 60-70). Swing spacing in the examples is roughly 2-8 weeks.

p93. Commentary on the Wipro chart: a bearish divergence is a new higher price peak that is "not supported by at least an equal high in the RSI". Natural Gas chart "Strong Bullish Divergence": price falls July to early September, RSI troughs rise from about 25 to about 32, and a multi-month rally follows. Note the divergence spans about 2 months and the first RSI trough is below 30.
4.3.1.5 Stochastic (George Lane). "Most commonly 14 periods stochastic is used."
Formula: %K = (today's Close − Lowest low over period) / (Highest high over period − Lowest low over period), times 100. Worked example: close 50, 14-day low 40, high 55 gives 0.666. (The text says "high and low ... are 40 and 55 respectively", which is a transposition.)

p94. "A moving average of %K is then calculated which is designated by %D. The most commonly 3 period's %D is used." Range is 0-100. Three uses:
(a) Overbought above 80, oversold below 20: "book profit in buy side positions and should avoid new buy side positions in an overbought zone", and the mirror for oversold. Chart: Nifty Sep 2011 to Oct 2012 with 80/20 lines. The oscillator hits each zone about 1-2 times a month; it is a very fast signal.

p95. Claim on the Nifty chart: "It is clearly visible that in most of the cases prices have corrected from overbought zone and similarly prices have rallied from oversold zone." No statistics are given.
(b) "Buy when %K line crosses %D line (dotted line) to the upside in oversold zone and sell when %K line crosses %D line to the downside in overbought zone." Chart: Nifty Dec 2011 to Oct 2012 with crossovers labelled.
(c) Divergences. Positive: "price makes new low, but stochastic oscillator fails to make new low" suggests reversal from down to up.

p96. Chart: Nifty Mar-Jun 2012 making new lows while stochastic troughs are flat or higher; the trend reversed. Negative divergence: "price makes new high, but stochastic oscillator fails to make new high". Chart: Nifty Jan-Feb 2012 rally with stochastic flat-topped near 85-95; reversal in March. Each divergence spans about 3-8 weeks.

p97. 4.3.1.6 Williams %R (Larry Williams): "almost similar to stochastic oscillator except for a negative scale", range 0 to −100. No formula is printed. The standard form is %R = −100 × (HighestHigh_n − Close) / (HighestHigh_n − LowestLow_n), which equals %K − 100. Overbought is 0 to −20, oversold −80 to −100. Same book-profit and avoid-new-positions rules. Same claim: "in most of the cases prices have corrected from overbought zone". The Nifty 2012 chart shows %R pinned in the overbought zone for most of the Jan-Feb 2012 and Sep-Oct 2012 rallies, which visibly contradicts the claim during trends.

p98. %R divergences, defined identically to stochastic (positive: price new low, %R fails to make a new low; negative: mirror). Charts: Nifty Mar-Jun 2012 (positive) and Nifty Aug-Nov 2010 (negative, ahead of the Nov 2010 to Feb 2011 decline).

p99. "To Summarize": RSI belongs to "trend leading indicators. These are usually used in ranging markets and are not suitable for trending markets." Two methods: overbought/oversold regions, and divergence.
Entry timing rule (important): "When the indicator first moves into the overbought zone and then crosses back through the overbought line this is a signal to go short. Similarly when the indicator moves into the oversold region and then crosses back across the oversold line this is a signal to go long." The signal is the re-cross, not the level.
Strong divergence restated: price higher peak with indicator lower peak means short; lower price troughs with higher momentum troughs means long.
4.3.1.7 Real-life problems (the book's own reliability caveats):
- "RSI in overbought levels does not always signify an overbought Market"; same for oversold.
- "The RSI can remain in overbought / oversold zones for long periods of time."
- "A bullish divergence may not always lead to a rally"; "A bearish divergence may not always lead to a decline."
4.3.1.8 Advanced Concepts: "In Bull Markets the level is 70 and 40."

p100. Gold chart (uptrend 2006-08): RSI holds a "BULL TREND RSI ZONE", with dips bottoming in the 30-40 band (shaded) and rarely below 30. "IN Bear Markets the level is 60 and 30." Infosys downtrend chart: RSI rallies capped in the 60-70 band.
"Overbought and oversold levels cannot be used to buy and sell under all circumstances." Concluding sell at RSI above 70 or buy at RSI below 30 is called "erroneous". 70/30 are "extreme zones", an "alert that the security may be ready for a buy or sell trade. But, the trade may or may not actually happen."

p101. "Low risk trades when RSI is in extreme zones": extreme zones are 70/40 in a bull market and 60/30 in a bear market. "A zone shift is an indication of a change in trend... one of the first indications that a change in trend is taking place."
Bear-to-bull signs: (i) in bear rallies RSI "usually finds resistance around 60"; if in a rally RSI "crosses 60 and finds resistance around 70", a zone shift has occurred. (ii) RSI that used to find support at 20-30 now "finds support around 40".
Chart: Reliance weekly, RSI range shifting from about 45-62 to about 55-75 before and during the 2006-07 uptrend. The example is on weekly bars.

p102. Bull-to-bear signs: (i) RSI support was about 40; in a decline it "crosses 40 and finds support around 30". (ii) RSI resistance was about 70; it now "finds resistance around 60".
After a zone shift: "look for a signal to trade in the direction of the new trend. If possible, step down to a lower time frame" (daily to 60-minute).
ADX filter: "When the ADX is above 30 and rising, assume that a strong trend is in place... When the market is trending use the extreme levels to identify trades only in the direction of the trend." "IF the market is in an up trend, then a dip to 40 should be considered as an opportunity to buy. But a rally to 70 is NOT an opportunity to short sell."
4.3.2 MACD (Gerald Appel, late 1970s): "a refinement of the two moving averages system and measures the distance between the two moving average lines." Hybrid of trend-leading and trend-following. Two lines: fast line and slow/signal line.

p103. Nifty chart (2007-08) with MACD and signal line; index MACD values range about +250 to −250 in points, i.e. unnormalised.
Calculation: Step 1, 12-period EMA of close. Step 2, 26-period EMA of close. Step 3, fast MACD line = EMA12 − EMA26. Step 4, signal line = 9-period EMA of the MACD line.
4.3.2.2 Benefits: "As a trend-following indicator, it will not be wrong for very long." "MACD divergences can be key factors in predicting a trend change." A negative divergence is "an alert for traders to take some profits in long positions". Applicable to daily, weekly or monthly charts; "any combination of moving averages can be used".

p104. MAs "can be tailored for each individual security... For weekly charts, a faster set... For volatile stocks, slower moving averages". (This is a parameter-fitting licence and an overfitting hazard.)
4.3.2.3 Three signal sources: moving-average (signal-line) crossover, centerline crossover, divergence.
Crossover: "The MACD proves most effective in wide-swinging trading markets." "Go long when the fast line crosses above the slow line. Go short when the fast line crosses below the slow line." Filter: "These signals are best when they occur some distance above or below the reference line. If the lines remain near the reference line for an extended period as usually occurs in a sideways market, then the signals should be ignored."
Infosys chart 2007-08: 6 crossover signals in about 7 months (SELL, BUY, SELL, BUY, SELL, BUY), so the average holding period is about 4-6 weeks.

p105. Centerline crossover: bullish when MACD moves above zero, "momentum has changed from negative to positive". It "can act as a confirmation signal" after a positive divergence and bullish signal-line crossover. Bearish when MACD goes below zero; "can act as an independent signal, or confirm a prior signal". Tata Steel chart 2007-08: 5 centerline crossings circled, including two quick whipsaw pairs (Aug-Sep 2007 and Mar 2008).
Divergence: positive divergence "occurs when MACD begins to advance and the security is still in a downtrend and makes a lower reaction low"; MACD forms "a series of higher lows or a second low that is higher than the previous low". Reliability claim: "Positive divergences are probably the least common of the three signals, but are usually the most reliable and lead to the biggest moves."

p106. Negative divergence: "forms when the security advances or moves sideways and MACD declines... either a lower high or a straight decline. Negative divergences are probably the least common of the three signals, but are usually the most reliable and can warn of an impending peak."
Infosys chart: three successive price lows (Nov 2007, Jan 2008, Mar 2008), each lower, with MACD troughs each higher (about −80, −70, −55). Troughs are about 2 months apart.
Nifty chart "MACD NEGATIVE DIVERGENCE IN NIFTY BEFORE THE STEEP FALL": price higher highs Oct 2007 to Jan 2008, MACD peaks falling from about 250 to about 120, then the Jan 2008 crash. The divergence spans about 3 months.

p107. MACD summary: hybrid; long on fast crossing above slow; short on the reverse; "MACD should be avoided in trading markets". This contradicts p104 ("most effective in wide-swinging trading markets") and p103. The consistent reading is that it works in broad swings or trends and fails in narrow sideways ranges.
4.3.2.4 Money Flow Index ("smart money flow indicator"). "Day's average price" is not defined in the book; the standard is typical price (H+L+C)/3. Positive money flow when today's average price exceeds yesterday's, negative when below. Money flow = average price × volume. Sum positive and negative flows separately over "a specified number of periods" (period not stated; standard 14). Money ratio = positive MF / negative MF. "MFI = 100 − 100/(1 + money ratio)."
Interpretation (a): overbought above 80, oversold below 20; same book-profit and avoid-new-positions rules.

p108. Nifty chart Jun 2011 to Jun 2012 with MFI 80/20 lines: only about 3 overbought and 4 oversold touches in 12 months, so much rarer than stochastic. Same "in most of the cases" claim. (b) Divergences: positive when "price is making new lows, but MFI fails to break previous lows". Chart: Nifty Jul-Dec 2011 new lows, MFI flat lows near 15-20, reversal Jan 2012. Span about 5 months.

p109. Negative divergence: "price is making new highs, but MFI fails to make new high". Chart: Nifty Nov 2009 to Jan 2010. Note that the Nifty spot index has no real traded volume; the text itself says "Nifty Future trend", so futures volume was presumably used. This is a data caveat for index-level MFI.
4.3.2.5 Bollinger Bands (John Bollinger): "20 period simple moving average with upper and lower bands. The upper band is 2 standard deviation above the moving average and similarly lower band is 2 standard deviation below."

p110. Nifty chart with bands (2010-11). Four interpretations:
1. "Big move in price is witnessed on either side when bands tightens/contracts as volatility lessens." (Squeeze; direction not specified.)
2. "The upper band act as area of resistance and lower band act as area of support."
3. "When prices move outside the band, it signifies breakout, hence continuation of the trend."
4. "Bottoms and tops made outside the band, followed by tops and bottoms made inside the band suggests reversal of the trend."
Rules 2 and 3 conflict unless regime-conditioned; the book does not reconcile them.
4.4 Using multiple indicators. 4.4.1 Price-sensitive techniques: Moving Averages ("general trend... tells when the trend has been broken"); Relative Strength (described, loosely, as "comparing number of up and down days").

p111. Continued list: Percentage R; Oscillators; Stochastic; Point-and-Figure/kagi; Basic Charting; Swing Charting. 4.4.2 Volume-sensitive: Tic Volume; On-Balance Volume ("Discovers 'smart money's' moves by balancing the volume of days with rising prices against falling days"). The OBV formula is not given in this range. 4.4.3 Composite: Elliott Wave.
4.4.4 How to use:
- MAs "very good signals in a trending market, but can reduce profits in a trading market".
- Relative Strength "confirms other methods in trading markets. Users have to keep adjusting the scale in trending markets".
- Stochastic "Accurate for predicting trading market lows and highs".
- P&F "can be unreliable in strongly trending markets".

p112. Swing charting works in trending markets. OBV "Gives good advance warning of when the market will move off the bottom, but is late on tops". Elliott "Predicts major market moves".
Regime tool kits (the most model-relevant content in this range):
- 4.4.5 Trading (range) market: MAs "Fade breakouts"; RSI/oscillators "Sell overbought, buy oversold"; Stochastic "Sell crossovers to downside and buy crossovers to upside"; OBV/Tic "Useless as forecasting indicators but can be viable as confirming".
- 4.4.6 Bull market: MAs "Buy the upside crossovers"; RSI/oscillators "Buy oversold indicators and ignore the overbought indicators"; Stochastics "Buy the crossovers to the upside; do not sell crossovers to the downside"; OBV useless for forecasting; Elliott "Buy breakouts of previous highs".
- 4.4.7 Bear market: MAs "Sell the downside crossovers"; RSI "Sell the overbought indicators and ignore the oversold indicators"; Stochastics "Sell the crossovers to the downside; do not buy crossovers to the upside"; OBV "Too late for forecasting, and non-effective as confirming"; Elliott "Sell the breakdowns of previous lows".

p113. 4.4.8 Trading-to-bull transition: a fade trade showing "a greater than normal loss" signals change; "Traders must buy all crossovers from the oversold conditions and not execute trades on overbought signals"; OBV: "Accumulation can be observed and hence eventual upside price breakouts can be forecasted with high accuracy" (strong claim, no evidence); "aggressively buy when the price breaks into new highs moving above the trading range high".
4.4.9 Trading-to-bear transition: "It is best not to fade the markets on the buy side using moving averages after the markets have had a severe run up going into a trading range market". Oscillator-count diagnostic: "a growing number of oversold indicators and a diminishing number of overbought signals using standard parameters. This signals an impending change in the state of the market condition." Stochastic: "Crossovers from the overbought side to the downside are more valid than crossovers to the upside from the oversold level." OBV "unreliable for forewarning traders of impending weakness"; best case is "a flattening of the OBV pattern". Elliott: "one-in-two chance" a correction becomes a bear sell-off (zigzag vs flat).

p114. Continues: cannot tell until late. 4.4.10 Bull-to-trading transition: price "finally crosses the moving averages to the downside after leading the averages from above"; "oversold and overbought indicators become equal in number. The fact that the numbers even out indicates the complexion of the market is changing from uptrend to trading"; in a bull trend "crossovers from overbought were more often than not false signals"; OBV "fails when you try to use it to forecast imminent price breakdowns". Elliott: corrections alternate between flat and zigzag.
4.4.11 Bear-to-trading transition: MAs flatten and price no longer lags far below.

p115. Continues: continuing to sell breakdowns gets "continually whipsawed"; in the bear trend "an overwhelming number of oversold signals and a dearth of overbought signals. They could have adjusted the overbought parameter to the downside"; at the turn the counts "equal each other"; stochastic crossovers become equally valid; OBV flattening is "after-the-fact confirmation... not a reliable anticipatory signal"; Elliott wave labelling.
New terms: Breakdown (move through support "usually followed by heavy volumes and a sharp decline"); Consolidation ("Lengthy periods of consolidation are often known as a base").

p116. Glossary:
- Correction: "A reverse movement, usually negative, of at least 10%".
- Divergence: negative divergence is price at a new high while the indicator "fails to do the same and instead closes lower than the previous high".
- Momentum: "rate of acceleration of a security's price or volume".
- Moving average. Open interest ("often used to confirm trends and trend reversals for futures and options").
- SMA: "the 50- and 200-day EMAs are used as signals of long-term trends" (sic).
- EMA: "The 12- and 26-day EMAs are the most popular short-term averages".

p117. Swing trading: "attempts to capture gains in a stock within one to four days". Uptrend: "each successive peak and trough is higher". Volume: "The higher the volume during that price move the more significant the move." Indicators definition.

p118-119. Ch.4 model questions (no answer key in range). Informational points embedded: indicators "alert, confirm, predict"; "5 or less than 5" indicators at a time; momentum oscillators are RSI, Stochastic and ROC (not MA crossovers); MACD above zero means the 12-day average exceeds the 26-day; RSI is a "leading" indicator; Percentage R compares the close to the recent range; RSI should not be used in strongly trending markets.

p120-122. Ch.5 Trading Strategies. 5.1 Day trading: definition, advantages (zero overnight risk, leverage, profit in either direction, "high returns"), risks (large losses, time demands, stress, overtrading, borrowed money, expenses, technology). No rules or parameters. Unsubstantiated: "Some day traders manage to earn millions per year".

p123. 5.2.1 Day-trading strategies: Scalping; Fading ("shorting stocks after rapid moves upwards", on three assumptions: overbought, early buyers taking profits, existing buyers scared out; "considerable amount of risk"); Daily pivots (buy the low of day, sell the high of day; pivot formula not given); Momentum trading ("strong trending moves supported by high volume... price target is when volume begins to decrease and bearish candles start appearing"). 5.2.2 Momentum strategies: momentum traders trade "stocks in the news... the high percentage and volume movers of the day".

p124. Elder Impulse System (Dr Alexander Elder). Two indicators: an EMA ("market inertia") and the MACD histogram (momentum). "When EMA rises, the inertia favors the bulls"; "When the slope of the MACD histogram rises, bulls are becoming stronger". "The system issues an entry signal when both the EMA and MACD move in the same direction, and an exit signal is issued when these two indicators diverge." Exit: "exit your position at the very moment either indicator turns down". The EMA period is not stated (Elder's original uses a 13-period EMA and the 12/26/9 MACD histogram; that parameter is mine, not the book's). The book explicitly refers to the "daily EMA and MACD histogram".
Times to trade: avoid 12-2pm; trade the first and last hour (intraday).

p125-126. Ch.5 glossary (Day trader, Position, Short, Volatility, Whipsaw, Fading) and model questions. Nothing quantitative.

p127. Ch.6 Dow Theory and Elliott Wave. History (Dow 1851-1902, 255 WSJ editorials; Nelson, Hamilton, Rhea, Schaefer, Russell). Six principles (only three appear by p130). First: the market discounts all information, "makes tops and bottoms ahead of the economy", except natural calamities.

p128. Second: three trends. The primary trend is "the largest trend lasting for more than a year"; "trader should trade in direction of this trend". Rising if "each successive top is higher than previous top and each successive bottom is higher than previous bottom" (Figure 1: A-H zigzag); falling is the mirror.

p129. Figure 2 (falling). Secondary trend: the move against the primary (corrections in a rising market, pullbacks in a falling one), "usually lasts for three weeks to three months" (Figures 3 and 4).

p130. Minor trend: within the secondary, "usually lasts for one day to three weeks... minor trends are unimportant and needs no attention. If too much focus is placed on minor trends, it can lead to total loss of capital". Third principle: the primary trend has three phases, Accumulation (after a significant down move; pessimism; "beginning of the new bull market"), Participation (improving fundamentals; "the longest phase... largest price movement... best phase for the technical trader"), Distribution (excess optimism; text continues on p131).

============================================================
2. IMPLEMENTABLE RULES (causal, daily OHLCV)
============================================================
Notation: C, H, L, V at day t. All rolling windows end at t. "Needs HLC" means Open/High/Low must be added to the `data.py` download (Open is never needed in this range).

Data caveat for anything using H/L: Yahoo `auto_adjust=True` adjusts O/H/L/C consistently, so ratios such as %K are safe. The existing `clean_prices` repair operates on close only and would have to be applied consistently to H/L, otherwise %K and MFI will exceed [0, 100] around repaired days.

R1. Stochastic %K/%D (p93-94). Needs H, L.
- LL = rolling_min(L, 14); HH = rolling_max(H, 14); %K = 100·(C − LL)/(HH − LL); %D = SMA(%K, 3).
- The book's formula is the "fast" stochastic. A close-only proxy (rolling min/max of C) is possible, but it is a different indicator.
- Zones: overbought above 80, oversold below 20.

R2. Stochastic crossover in zone (p95).
- buy_t = (%K_t > %D_t) and (%K_{t−1} ≤ %D_{t−1}) and (min(%D_{t−1}, %K_{t−1}) < 20).
- sell_t = mirror, with max above 80.

R3. Williams %R (p97). Needs H, L.
- %R = %K − 100 (14-day). It is an exact linear transform of R1, so it adds zero information. Do not add both.

R4. Zone exit ("re-cross") rule for RSI and oscillators (p99).
- long_t = RSI_{t−1} < 30 and RSI_t ≥ 30; short_t = RSI_{t−1} > 70 and RSI_t ≤ 70.
- Close only. Uses the existing Wilder `_rsi`.

R5. RSI range/regime levels (p99-102). Close only.
- Over a trailing window W (the book gives none; the charts imply about 3-6 months; propose W = 63 or 126 days, fixed a priori): rsi_min_W = rolling_min(RSI14, W); rsi_max_W = rolling_max(RSI14, W).
- Bull range: rsi_min_W ≥ 40 (support at 40) and rsi_max_W ≥ 70.
- Bear range: rsi_max_W ≤ 60 and rsi_min_W ≤ 30.
- Zone shift up (bear to bull): the previous W-window max was ≤ about 60-65 and RSI_t now exceeds 60 and reaches 70; or the trailing troughs moved from 20-30 to ≥ 40.
- Zone shift down: RSI_t < 40 after a W-window in which the min was ≥ 40; or the trailing peaks capped at 60 after previously reaching 70.
- Continuous version: rsi_floor_W = rolling_min and rsi_ceiling_W = rolling_max as two features, plus the fraction of days RSI > 50 over W.

R6. Trend-conditioned RSI pullback (p102, p112).
- In an uptrend (C > SMA200, or ADX > 30 and rising with +DI > −DI), "a dip to 40" is a buy: flag = uptrend_t and RSI14_t ≤ 40 (or the R4 re-cross of 40).
- Rallies to 70 in an uptrend are not sells. Mirror in a downtrend: sell rallies to 60, ignore oversold.

R7. ADX strong-trend filter (p102).
- Rule: ADX > 30 and ADX_t > ADX_{t−k}. Needs H, L, C.
- The formula is not in my pages (it may be in pages 51-90). Standard Wilder 14: TR = max(H−L, |H−C_{−1}|, |L−C_{−1}|); +DM/−DM; Wilder smoothing; DX = 100·|+DI − −DI|/(+DI + −DI); ADX = Wilder mean of DX.

R8. MACD (p103). Close only.
- macd = EMA(C, 12) − EMA(C, 26); signal = EMA(macd, 9); hist = macd − signal.
- Use pandas `ewm(span=n, adjust=False)`. Fix the min_periods/seed convention.
- For cross-stock comparability, normalise: macd_pct = macd / C (equivalently EMA12/EMA26 − 1, the PPO) or macd / ATR. The book uses raw points (p103 chart), which is not comparable across stocks.

R9. MACD signal-line crossover with distance filter (p104).
- cross_up_t = hist_t > 0 and hist_{t−1} ≤ 0. "Best when they occur some distance above or below the reference line": weight by |macd_pct_t| or require |macd_pct| above a trailing quantile.
- Ignore when max(|macd_pct|) over the last N days is below a small threshold (sideways filter).

R10. MACD centerline crossover (p105).
- macd_t > 0 and macd_{t−1} ≤ 0. This is identical to the EMA12 crossing EMA26.

R11. Causal divergence detector (p91-93, 95-96, 98, 105-106, 108-109, 116). Generic for indicator I in {RSI14, %K or %D, MACD, hist, MFI}.
- Pivot confirmation: day p is a confirmed swing low at time t = p + k if L_p (or C_p for close-only) = min over [p−k, p+k]. With k = 5 the pivot is only known at p + 5. The feature must be timestamped at the confirmation date t, never at p.
- Alternative: a zigzag with an x% (or m × ATR) reversal threshold, confirmed when price has reversed x% from the extreme.
- Bullish (strong): take the two most recent confirmed swing lows p1 < p2 with min_sep ≤ p2 − p1 ≤ max_sep (the book's charts show about 10 to about 60 trading days; fix 10-60 a priori). Condition: price_{p2} < price_{p1} and I_{p2} > I_{p1}.
- Moderate (p92): |price_{p2}/price_{p1} − 1| ≤ ε (e.g. 1% or 0.25 ATR) and I_{p2} > I_{p1}.
- Bearish: mirror on swing highs, with indicator "fails to make at least an equal high" (I_{p2} < I_{p1}).
- Optional qualifier seen in the chart examples: the first indicator extreme sits in the extreme zone (RSI ≤ 30 or ≥ 70).
- A simpler pivot-free version that is fully causal with zero confirmation lag: C_t = rolling_min(C, 20) (new 20-day low today) and I_t > min of I over days [t−20, t−5] (taken at the prior price-low region).
- Continuous cross-sectional version: (rank of price within its 60-day range) minus (rank of the indicator within its 60-day range).
- Needs H/L only if pivots are on H/L or I is stochastic/MFI. RSI and MACD divergences on closes need no new data.

R12. Money Flow Index (p107). Needs H, L, V.
- TP = (H + L + C)/3 (standard definition; the book says "day's average price"); MF = TP·V.
- PMF = sum over 14 days of MF where TP_t > TP_{t−1}; NMF = sum where TP_t < TP_{t−1}; MFI = 100 − 100/(1 + PMF/NMF). The period is unstated in the book; 14 is the standard.
- Zones 80/20. A close-only variant (TP = C) is feasible with current data.

R13. Bollinger Bands (p109-110). Close only.
- mid = SMA(C, 20); sd = rolling_std(C, 20) (population std in Bollinger's original; fix ddof); upper/lower = mid ± 2·sd.
- %b = (C − lower)/(upper − lower). bandwidth = (upper − lower)/mid = 4·sd/mid.
- Squeeze (interpretation 1): bandwidth_t at or below its q-quantile over the trailing 126 or 252 days (e.g. q = 10%).
- Breakout (interpretation 3): C_t > upper_t (continuation up) or C_t < lower_t.
- Reversal (interpretation 4, causal): a confirmed swing high p1 with H_{p1} > upper_{p1} (or C_{p1}), followed by a confirmed swing high p2 with price below upper_{p2}; flag at confirmation of p2. Mirror for bottoms. H/L optional.

R14. Oscillator signal-count imbalance (p113-115). Close only.
- Over a trailing window W (propose 126 days): n_ob = count of days (or distinct entries) with RSI > 70; n_os = count with RSI < 30; imbalance = (n_ob − n_os)/(n_ob + n_os + 1).
- The book's claims: strongly positive is a bull trend, strongly negative a bear trend, near zero with both counts above zero a range market. A change in the imbalance signals a regime transition.
- Can also be computed as breadth: the share of universe stocks with RSI > 70 minus the share with RSI < 30 on date t.

R15. Elder Impulse (p124). Close only.
- ema = EMA(C, 13) (period is Elder's; the book states none); hist from R8.
- impulse_t = +1 if ema_t > ema_{t−1} and hist_t > hist_{t−1}; −1 if both are falling; 0 otherwise.
- Entry when it turns +1; exit "the very moment either indicator turns down".

R16. Dow primary trend by swing structure (p128-129).
- Using confirmed pivots from R11 with a large threshold (e.g. zigzag 8-10%, so swings are "secondary" moves of 3 weeks to 3 months): uptrend_t = last confirmed swing high > previous swing high and last confirmed swing low > previous swing low; downtrend = mirror; otherwise undefined/range.
- H/L optional.

R17. Correction flag (p116). Close only.
- Drawdown from the trailing 252-day high ≤ −10% while C > SMA200 (a "correction... interrupting an uptrend").

R18. Volume-confirmed move (p117, p123, p115). Close and volume only.
- rel_vol_t = V_t / SMA(V, 20 or 50); signed version = sign(ret_t)·rel_vol_t.
- Up/down volume ratio over 21 or 63 days = sum(V on up days)/sum(V on down days).
- Breakdown = C_t < rolling_min(C_{t−1}, N) and rel_vol_t > 1.5.

R19. OBV (p111-113). Formula not printed in range.
- Standard: OBV_t = OBV_{t−1} + sign(C_t − C_{t−1})·V_t. Feature form: the slope of OBV over 21 or 63 days divided by the average V, or OBV making a new N-day high before price does (claimed "advance warning... off the bottom").

Which need Open/High/Low:
- Need H, L (plus V where relevant): R1, R2, R3, R7, R12.
- Open: not needed anywhere in pages 91-130.
- H/L optional: R11, R13 interpretation 4, R16.
- Close/Volume only: R4, R5, R6 (with SMA200), R8, R9, R10, R13, R14, R15, R17, R18, R19.

============================================================
3. FEATURE / SIGNAL PROPOSALS
============================================================
General caution on fit: the model's label is 21-day cross-sectional relative return, with one sample per month-end. Most rules in this range are (i) time-series, single-asset timing rules and (ii) short-horizon (stochastic about days to 2 weeks; MACD crosses about 4-6 weeks in the charts; day-trading material is intraday). Expect most to carry little cross-sectional IC and to be highly correlated with existing `ret_1m`, `rsi_14`, `trend_200`, `sma_50_200`, `mom_3_1` and `vol_63`. With 50-70 names, each added feature also costs degrees of freedom. I recommend adding at most 4-6 candidates after tests, not all of them.

A. Cross-sectional features (ranked per date like the existing ones)
1. `macd_pct` = EMA12/EMA26 − 1 (R8), and `macd_hist_pct` = hist/C.
 - Horizon implied: about 1-2 months per swing; a reasonable match to 21 days.
 - Overlap: high with `ret_1m`, `mom_3_1`, `sma_50_200` (macd_pct is roughly a 2-5 week smoothed return). hist_pct is a momentum-acceleration term, which is less redundant.
 - Priority: medium. Likely absorbed by trees already.
2. `bb_pctb_20` (R13 %b) and `bb_width_pctile` (bandwidth percentile versus the stock's own 252-day history).
 - %b is essentially a 20-day z-score, with high overlap with `ret_1m` and `rsi_14`.
 - The bandwidth percentile is a volatility-compression term, different from the `vol_63` level because it is self-normalised. The book says the squeeze predicts a big move in either direction, so it is a magnitude predictor. It suits the q10/q90 quantile models and interaction with breakout direction, not `ml_score` directly.
 - Priority: bandwidth percentile medium; %b low.
3. `stoch_k_14` / `stoch_d_3` (R1), needs H/L.
 - Horizon: days. Over 21 days expect decay to near nothing; it overlaps `dist_52w_high`-style range position but on a 14-day window, and `rsi_14` (correlation typically above 0.8).
 - Priority: low. Only worth adding if H/L are downloaded for other reasons. Never add %R as well (R3).
4. `mfi_14` (R12), needs H/L/V (or the close-only variant).
 - The only oscillator here that uses volume. Partial overlap with `rsi_14`. More novel as `mfi_14 − rsi_14` (volume-weighted versus unweighted pressure).
 - Priority: medium-low.
5. `rsi_floor_126`, `rsi_ceiling_126` (R5).
 - Encodes the bull/bear range claim continuously. Overlap with `mom_6_1` and `trend_200` is likely high.
 - Horizon: the book's zone-shift example is weekly, a multi-month regime, which suits 21 days.
 - Priority: medium, cheap, close only.
6. `rsi_imbalance_126` (R14), per stock.
 - Same family as item 5; choose one of the two.
7. `updown_vol_ratio_63`, `obv_slope_63` (R18, R19).
 - Volume-direction information that none of the 17 features has (`dollar_vol_63` and `amihud_63` are level/liquidity only).
 - The book itself rates OBV weak ("useless as forecasting", "late on tops"), except at the trading-to-bull transition.
 - Priority: medium, because it is orthogonal data, not because of the book's claims.
8. Interaction features for the fixed-weight book score. Trees can find interactions; the linear book score cannot. So the book's conditional RSI rule could go into the book score as `rsi_pullback_in_uptrend` = 1[trend_200 > 0]·(40 − RSI14)+, per p102 "dip to 40... opportunity to buy". This also suggests testing whether the current `rsi_14` weight sign in `BOOK_WEIGHTS` should be conditional on trend.

B. Event flags with decay (value = exp(−age/τ) since the last event, τ about 10 trading days, sampled at month-end; or "days since event" capped at 21)
1. Bullish/bearish divergence for RSI and MACD (R11), close-only pivots, timestamped at pivot confirmation.
 - The book's highest-reliability claim ("most reliable and lead to the biggest moves").
 - Event counts will be small (a 60-stock universe with a few events per stock per year gives hundreds of events over 10+ years), so test as an event study first, not in the GBM.
2. RSI zone re-cross (R4) and stochastic in-zone crossover (R2).
 - Horizon of days. At monthly sampling, most events will be stale. Expect nothing at 21 days; test at 5 and 10 days to show the decay honestly.
3. MACD signal-line crossover with distance weighting (R9), and Elder impulse state (R15, a 3-state variable).
 - The impulse system is explicitly a short-term momentum entry/exit device; daily bars are allowed by the book.
4. Bollinger band breakout (R13 interpretation 3) and outside-then-inside reversal (interpretation 4); squeeze followed by breakout direction as a combined flag.
5. RSI zone-shift up/down (R5).

C. Regime inputs for the index (NIFTY BeES / Nifty), feeding `regime.py`
The book's own examples in this range are overwhelmingly on Nifty, so index-level use is the most faithful application.
1. Index RSI range regime (R5: bull 40-70+, bear 30-60) and zone shift as an early-warning complement to the existing "index below 200-day" dial. The claim is that it leads the MA signal ("one of the first indications").
2. Index MACD negative divergence (p106 Nifty Jan 2008) and centerline state.
3. Breadth versions computed from the universe (causal, cross-sectional aggregates):
 - share of stocks with RSI > 70 minus share with RSI < 30 (R14);
 - share with MACD > 0;
 - share above the upper or below the lower Bollinger band;
 - share in a Dow uptrend (R16).
4. Regime classifier {bull, bear, trading}, e.g. from ADX > 30 plus sign(price − SMA200), or from R14. Use it as a gating variable for which oscillator rules are "on" (p112 tool kits). In the ML layer this is simply one date-level feature repeated across stocks (trees can interact it); in the book score it switches the sign or weight of `ret_1m` / `rsi_14`.
5. Index Bollinger bandwidth percentile as a volatility-compression input, complementing India VIX.
Note: index MFI requires volume. Use NIFTYBEES.NS ETF volume or futures volume, not the spot index (p109 caveat). ETF volume reflects ETF flows, not market turnover, so I recommend against index MFI.
Design constraint: the regime dial can currently only cut exposure (floor 40%). The book's signals are symmetric; keep them as cut-only, or report-only until tested.

D. Report-only checklist items (per stock in the live report; no model weight)
- "RSI above 70 but stock in uptrend: not a sell per p100/102" and "RSI below 30 in downtrend: not a buy".
- Recent bearish/bullish divergence (RSI/MACD) with the date of confirmation.
- Price outside the Bollinger band; squeeze active.
- Dow structure: higher highs and higher lows intact or broken (R16).
- In a ≥10% correction within an uptrend (R17).
- Volume confirmation of the latest breakout or breakdown (R18).
- Indicator agreement count, capped at five indicators (p118 "5 or less than 5").

Horizon mapping (book versus 21 days):
- Intraday to 4 days, not applicable: Ch.5 day trading, scalping, pivots, time-of-day, swing trading "one to four days".
- About 1-3 weeks, decays before 21 days: stochastic, %R, MFI zone signals, RSI re-cross, Elder impulse.
- About 3 weeks to 3 months, the best match: MACD crossovers, divergences (spans of 3-12 weeks in the charts), Bollinger squeeze, Dow "secondary trend".
- Multi-month to over a year, already covered by `mom_12_1`, `trend_200`, `sma_50_200`: RSI range regime (weekly example), Dow primary trend "more than a year".

============================================================
4. TESTABLE CLAIMS AND HONEST TESTS
============================================================
Common protocol for all tests:
- Use the existing walk-forward panel. Compute signals with data ≤ t; enter at the next day's close (or next open if Open is added) to avoid same-bar execution.
- Report forward 5, 10, 21 and 63-day returns relative to the universe mean (`fwd_excess`) and absolute.
- Baseline is not the unconditional mean. It is a matched sample: same date (date fixed effects), and matched on `ret_1m` and `vol_63` terciles (and trend state). Most oscillator events are mechanically "stock just fell or rose a lot", which `ret_1m` already captures.
- Cluster standard errors by date (events cluster in sell-offs); use block bootstrap by month.
- For features: monthly rank IC, IC t-stat, and marginal IC after orthogonalising against the 17 existing features (residual rank regression); plus the change in walk-forward out-of-sample IC of the GBM with and without the feature.
- Multiple testing: this range yields about 25 claims × 2 directions × 4 horizons × parameter variants. Pre-register one parameterisation per claim (the book's: 14, 3, 80/20, 70/30, 12/26/9, 20/2σ). Apply Benjamini-Hochberg or Bonferroni (a t-stat above about 3 as the practical bar; Harvey-Liu-Zhu). Hold out the last 3 years untouched. Survivorship bias in the universe inflates "buy oversold" results (delisted losers are missing); state this alongside any positive mean-reversion finding.
- The existing `test_no_edge_on_pure_noise` idea should be reused: run every event detector on synthetic random-walk prices. The measured edge must be about zero, and the lookahead test (perturb future prices, past flags unchanged) must pass, especially for pivots.

Claims:
C1 (p95, 97, 108). "In most of the cases prices have corrected from overbought zone and... rallied from oversold zone" (Stochastic 80/20, %R −20/−80, MFI 80/20).
- Test: P(fwd k-day return < 0 | enter overbought) versus the matched baseline, for the Nifty proxy and the stock panel; k = 5, 10, 21. Also the mean forward excess return.
- Sub-test: condition on trend state (C > SMA200), since the book's own p97 chart and p99-100 text predict failure in trends.

C2 (p99). The zone re-cross signal beats the zone-level signal (enter when RSI crosses back through 30/70 versus when it first enters).
- Test: paired comparison of forward returns for the two event definitions.

C3 (p99-102). RSI ranges: in uptrends RSI holds 40 and reaches 70+; in downtrends it is capped near 60 and reaches 30.
- Descriptive test: distribution of 126-day rolling RSI min/max conditional on trend state defined independently (sign of the 200-day slope).
- Predictive test: do `rsi_floor_126` / `rsi_ceiling_126` have IC beyond `mom_6_1` and `trend_200`?

C4 (p101-102). Zone shift is "one of the first indications that a change in trend is taking place".
- Test on the index and on stocks: after a zone-shift-up event, forward 21/63/126-day returns versus matched; and lead time versus the price/SMA200 cross (how many days earlier, and what fraction are false positives).

C5 (p102, p112). In an uptrend "a dip to 40" is a buy and "a rally to 70 is NOT an opportunity to short"; the mirror in bear markets.
- Test: 2×2 table (trend up/down × RSI ≤ 40 / ≥ 70) of forward 21-day excess returns. The claim implies (up, ≤ 40) > baseline and (up, ≥ 70) ≥ baseline; the mirror for down.
- This is the cleanest, lowest-degrees-of-freedom test in the range and directly informs how `rsi_14` should enter the book score.

C6 (p102). ADX > 30 and rising marks a strong trend, in which oscillator counter-trend signals fail.
- Test: C1 results split by ADX state; also whether ADX state predicts the sign of the `ret_1m` (reversal) IC, i.e. reversal IC lower or negative when ADX is high.

C7 (p104, 107). MACD signal-line crossovers are profitable: "go long when the fast line crosses above the slow line".
- Test: event study at 5/10/21/42 days. Cross-sectional test: IC of `macd_hist_pct`.

C8 (p104). Crossovers "some distance above or below the reference line" are better; those near zero in sideways markets "should be ignored".
- Test: split C7 events by |macd_pct| tercile (terciles computed from trailing data only); monotonicity test.

C9 (p105). Centerline crossover marks a momentum change (confirmation value).
- Test: event study. Also test "confirmed sequences" (divergence, then signal cross, then centerline cross within N days) versus single signals. Expect few events; report the count.

C10 (p105-106). Divergences are "the least common of the three signals, but are usually the most reliable and lead to the biggest moves".
- Two sub-claims: (a) frequency: count events for each of the three MACD signals; (b) reliability and magnitude: hit rate and mean/median forward 21/63-day return for divergence events versus crossover events versus matched baseline.
- Run the same for RSI (p91-93), stochastic (p95-96), %R (p98) and MFI (p108-109) divergences.
- Sensitivity to pivot half-width k in {3, 5, 10} and the separation window must be reported, not optimised.
- Check whether strong divergences beat moderate ones (p92).
- Critical: compare against a "new 20-day low" baseline without the divergence condition, since a new low alone carries the reversal effect.

C11 (p107 versus p104). MACD "should be avoided in trading markets" versus "most effective in wide-swinging trading markets".
- Test: C7 performance split by regime (ADX terciles or Bollinger bandwidth percentile). This resolves the book's contradiction empirically.

C12 (p110, 1). Bollinger squeeze precedes a "big move... on either side".
- Test: forward 21-day absolute return or realised volatility versus bandwidth percentile, controlling for `vol_63` (volatility mean-reversion will produce this mechanically; the question is the incremental effect). Useful for the q10/q90 models; evaluate via quantile (pinball) loss improvement.

C13 (p110, 3 versus 2). A close outside the band means continuation, versus bands acting as support/resistance (reversion).
- Test: forward 5/10/21-day excess return after C > upper (and C < lower) versus matched on `ret_1m`. The sign of the result decides between the two contradictory interpretations; split by trend/ADX state.

C14 (p110, 4). An extreme outside the band followed by a retest inside the band means reversal.
- Test: event study with confirmed pivots; compare to any double-top/bottom without the band condition.

C15 (p112, tool kits). Regime-conditional rule set: in bull markets buy oversold and ignore overbought; in bear markets sell overbought and ignore oversold; in range markets do both.
- Test: 3 regimes × 2 signals table of forward returns, with the regime defined causally from the index (not per stock) so that it is a genuine conditioning variable. Equivalent ML test: does adding the index regime as a feature improve out-of-sample IC through interaction with `rsi_14` / `ret_1m`?

C16 (p113-115). The overbought/oversold count imbalance diagnoses and anticipates regime change ("growing number of oversold... diminishing number of overbought... signals an impending change").
- Test on index and breadth: does a change in imbalance (R14) over the last 63 days predict the next 21/63-day index return or a regime-dial trigger (index below SMA200) earlier than existing dials? Evaluate by whether adding it to `regime.py` improves the walk-forward Sharpe or max drawdown of the exposure-scaled portfolio versus the current dial. One pre-specified threshold.

C17 (p113). "Crossovers from the overbought side to the downside are more valid than crossovers to the upside from the oversold level" at a trading-to-bear transition; and in bull trends "crossovers from overbought were more often than not false signals" (p114).
- Test: hit rate of stochastic sell-crosses versus buy-crosses by regime.

C18 (p112-115). OBV: "good advance warning of when the market will move off the bottom, but is late on tops"; "accumulation... upside price breakouts can be forecasted with high accuracy" (p113); useless for forecasting breakdowns.
- Test: asymmetric. Does rising OBV slope while price is flat (in the bottom tercile of the 126-day range) predict forward 21/63-day excess return? Does falling OBV near highs predict nothing? Cross-sectional IC of `obv_slope_63` and `updown_vol_ratio_63` conditional on range position.

C19 (p117, 115). "The higher the volume during that price move the more significant the move"; breakdowns "usually followed by heavy volumes and a sharp decline".
- Test: continuation after N-day breakouts/breakdowns split by rel_vol tercile (R18).

C20 (p124). Elder impulse: entries when the EMA and MACD histogram both rise; exit when either turns.
- Test: average next-day to next-5-day return in state +1 versus 0 versus −1 on daily bars (it is a daily-holding rule). Also monthly: the fraction of the last 10 days in state +1 as a feature IC. Charge turnover costs of 20 bps (India), since the rule flips often.

C21 (p128). Dow primary trend defined by higher highs and higher lows persists ("trade in direction of this trend").
- Test: R16 state versus forward 21/63-day return; incremental to `trend_200` and `mom_12_1` (expect near-total overlap; the test is whether the swing-structure definition adds anything).

C22 (p129-130). Duration claims: secondary trends last "three weeks to three months", minor "one day to three weeks", primary "more than a year".
- Descriptive test only: distribution of zigzag swing durations at fixed thresholds on Nifty. Not a forecasting claim.

C23 (p116). Corrections (≥10% declines in an uptrend) are "generally temporary".
- Test: forward 63/126-day returns after R17 events versus matched; the fraction that make a new high before falling a further 10%. Survivorship caveat applies strongly.

C24 (p94-95 versus p108). Signal frequency: stochastic gives many signals a month, MFI a handful a year. Count events to size the statistical power before any return test; drop tests with fewer than about 100 independent date-clusters.

============================================================
5. WHAT CANNOT OR SHOULD NOT BE MODELLED
============================================================
- Chapter 5 day-trading content (p120-123): scalping, fading intraday spikes, daily pivots (buy the low of day, sell the high of day), the time-of-day rule (avoid 12-2pm, trade first/last hour), "stocks in the news", leverage advantages. These need intraday and news data and have a horizon of minutes to hours, which is irrelevant to a monthly 21-day ranker. The psychological and operational risk lists (stress, overtrading, technology) are not signals.
- "Step down to a lower time frame... 60-minute chart" (p102): intraday data are not available, so skip.
- Tic volume (p111-113): needs trade-level data.
- Open interest (p116): needs futures/options data that Yahoo does not provide. It could be a future data project from NSE bhavcopy, but it is out of scope and is only defined here, with no rule.
- Elliott Wave tool-kit items (p111-115): wave counting, flat versus zigzag "alternation", the "one-in-two chance" statement. These are subjective labelling with no causal algorithm in the text; the book itself says traders "cannot tell until they approach the forecasted event". Not testable as stated. (The mechanical parts, "buy breakouts of previous highs" and "sell breakdowns of previous lows", are plain N-day breakout rules that overlap `dist_52w_high`.)
- Point-and-Figure / kagi, "Basic charting", "Swing charting" (p111-112): named but with no rules in this range.
- Dow principle 1, "discounts all information... except natural calamities" (p127), and the three phases, accumulation/participation/distribution (p130): defined by sentiment and investor psychology ("nobody at this time believes..."), not by price. A volume/price proxy would be invented, not the book's.
- "Tailor MACD parameters to each security" (p103-104) and "adjust the overbought parameter" per regime (p115): this is per-stock, in-sample parameter fitting, the textbook overfitting route. If parameter sensitivity is studied, do it globally with pre-specified grids and report all results. Do not fit per ticker.
- Trading-market transition narratives based on trader P&L ("one trade will finally go against them for a greater than normal loss", p113): they describe hindsight experience, not an observable. Only the count-imbalance part (R14) is codable.
- Williams %R as a separate feature: an exact affine transform of stochastic %K (p97). It would only add collinearity.
- Raw (point-valued) MACD across stocks: not comparable cross-sectionally, so it must be normalised. The book's chart levels (±250 on Nifty, ±80 on Infosys) are not thresholds.
- Index MFI on spot Nifty: no true volume (p109 uses futures); ETF volume is a poor substitute.
- Any divergence or pivot feature timestamped at the pivot instead of at its confirmation: this is the single biggest lookahead risk in this range. All of the book's charts mark divergences in hindsight; a centred-window pivot is unknown until k bars later, and "the low" of a divergence is only known after the reversal has begun. This inflates apparent reliability. Implement only the confirmed or pivot-free versions (R11) and add a lookahead unit test like the existing `test_features_do_not_look_ahead`.
- Book reliability statements are all qualitative ("in most of the cases", "usually the most reliable", "high accuracy", "will not be wrong for very long"), with no sample sizes or statistics. The examples are hand-picked Nifty/Infosys/Wipro/Reliance/gold/silver/natural-gas charts, mostly from 2007-2012. Treat them as hypotheses only. The book's own caveats (p99-100) concede that overbought/oversold levels and divergences "may not always" work.
- Internal contradictions that prevent a single literal encoding (regime conditioning must be chosen and tested):
 - MACD "most effective in wide-swinging trading markets" (p104) versus "should be avoided in trading markets" (p107).
 - Bollinger bands as support/resistance versus breakout continuation (p110).
 - RSI 70/30 as sell/buy (p91 chart, p99) versus that conclusion being "erroneous" (p100).
- Minor textual errors to avoid copying: the %K worked example transposes high and low (p93); "50- and 200-day EMAs" appears under the SMA entry (p116); Relative Strength is described as comparing the "number of up and down days" (p110), whereas RSI uses average gains and losses (the existing Wilder implementation is correct); and Momentum is defined as "rate of acceleration" (p116).

Suggested minimal implementation order (plan only, no edits made):
1. Close-only additions in `quantmodel/features.py`: `macd_hist_pct`, `bb_width_pctile`, `rsi_floor_126` / `rsi_ceiling_126` (or `rsi_imbalance_126`), `updown_vol_ratio_63`. All follow the existing rolling/ewm pattern in `compute_features`; add them to `FEATURE_INFO` only after tests C5, C7, C12, C3 and C18.
2. An event-study utility (new module or in `quantmodel/analyze.py`) implementing the matched-baseline, date-clustered protocol; run C1, C5, C10, C13, C15 first.
3. Only if those justify it: extend `PriceData` and `download_prices` in `quantmodel/data.py` with `high` / `low` (the cache key and `clean_prices` must be extended consistently) to enable stochastic, MFI and ADX.
4. Index and breadth regime inputs (R5, R14 on NIFTY BeES and universe breadth) in `quantmodel/regime.py`, as report-only until C4 and C16 pass.
5. Tests in `tests/test_quantmodel.py`: a lookahead test for every new feature and pivot detector, and a no-edge-on-noise test for the event detectors.

### Critical Files for Implementation
- /home/user/MASCOM/quant/quantmodel/features.py
- /home/user/MASCOM/quant/quantmodel/data.py
- /home/user/MASCOM/quant/quantmodel/regime.py
- /home/user/MASCOM/quant/quantmodel/model.py
- /home/user/MASCOM/quant/tests/test_quantmodel.py