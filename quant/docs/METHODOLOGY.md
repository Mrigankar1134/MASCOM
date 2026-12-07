# Methodology

## What the model predicts

For every stock in a universe, at each month end, the model predicts its
**return over the next 21 trading days relative to the other stocks in the
universe**. It does not predict the market's direction. That is a deliberate
choice:

* Cross-sectional ranking is where the academic evidence is strongest
  (momentum, value, quality and low-risk premia are all relative effects).
* The guide's managers agree that 2026 will see "a larger dispersion of returns
  between winners and losers" (Franklin Templeton, p32). Dispersion rewards
  ranking.
* Market timing is handled separately, conservatively, by the regime module,
  which can only reduce exposure to a floor of 40%.

Outputs per stock:

| Output | Meaning |
|---|---|
| `score` | Blended rank (0-1) of the ML forecast and the book-rules score |
| `p_up` | Probability the stock beats the universe average next month |
| `q10`, `q50`, `q90` | 10th / 50th / 90th percentile of next-month excess return |
| `final_score` | Live ranking: 55% price model, 20% quality, 15% value, 10% growth |
| `flags` | `dividend-trap` / `concept-stock` hard exclusions |
| `suggested_weight` | Inverse-volatility weight in a capped, diversified portfolio |

## Layer 1: price features (`features.py`)

All features use trailing windows only; a test (`test_features_do_not_look_ahead`)
changes future prices and checks no past feature moves. Each feature is ranked
across stocks at each date into [-0.5, 0.5], as in Gu, Kelly and Xiu (2020).

| Feature | Literature | Book |
|---|---|---|
| 12-1, 6-1, 3-1 month momentum | Jegadeesh & Titman (1993); Asness, Moskowitz & Pedersen (2013) | Trends persist, but "momentum without fundamentals rarely ends well" (p2) |
| 1-month return (reversal) | Short-term reversal, the reason for skipping a month | "Don't get too caught up in the headlines" (p6) |
| Distance to 52-week high | George & Hwang (2004) | |
| Price vs 200-day average; 50/200 | Time-series trend; Faber (2007) | |
| 3m / 12m / downside volatility, max drawdown | Low-volatility anomaly; Frazzini & Pedersen (2014) | "Think in risk-adjusted terms", "be honest about drawdowns" (p43) |
| Beta, idiosyncratic volatility | Betting against beta; Ang et al. (2006) | |
| Skewness | Lottery-stock preference | Concept stocks (p15) |
| Dollar volume, Amihud illiquidity | Amihud (2002); Gu-Kelly-Xiu find liquidity among top predictors | "Scale, liquidity and diversification" (p8) |

## Layer 2: two forecasters (`model.py`)

**Book score.** A fixed weighted sum of ranked features (`BOOK_WEIGHTS`).
Nothing is fitted, so it cannot overfit. Weights: momentum and 52-week-high
proximity positive; last-month return, volatility, beta, skew and
idiosyncratic volatility negative; drawdown resilience and liquidity positive.

**Gradient-boosted trees.** scikit-learn `HistGradientBoosting*`, the model
family Gu, Kelly and Xiu (2020) found among the best for return prediction.
It captures interactions the linear book score cannot (for example, momentum
that only works in low-volatility names). Five models share the features:

* regressor on the cross-sectional rank of forward return → `ml_score`
* classifier on "beats the average" → `p_up`
* three quantile regressors on forward excess return → `q10`, `q50`, `q90`

Hyperparameters are deliberately conservative (15 leaves, 300 samples per
leaf, L2 penalty, learning rate 0.04): stock returns are mostly noise, and the
usual failure mode is memorising it.

The two forecasts are blended 50/50 by rank. Blending a fitted and an
unfitted model is a cheap hedge against the fitted model's overconfidence.

## Validation: walk-forward with purging (`model.py`, `backtest.py`)

The model is never tested on data it has seen, following López de Prado
(2018), *Advances in Financial Machine Learning*, ch. 7:

* **Walk-forward.** At each month end the model uses only the previous 8
  years. It is refitted every 3 months.
* **Purging.** Labels are 21-day forward returns, so a training row dated
  `d` is only usable once `d + 21` days have passed. Rows whose label window
  overlaps the prediction date are dropped (`training_rows`; tested in
  `test_training_rows_are_purged`).
* **Embargo.** A further 5-day gap after the purge.
* **Leakage check.** On a simulated market with no signal, the ML model's
  out-of-sample IC must be near zero (`test_no_edge_on_pure_noise`). On a
  simulated market with momentum it must be positive
  (`test_model_finds_planted_signal`).

The headline diagnostic is the **information coefficient (IC)**: the monthly
rank correlation between forecast and realised return. A mean IC of
0.02-0.05 with a t-stat above 2 is a useful signal in practice. Much higher
usually means a bug.

## Layer 3: fundamentals (`fundamentals.py`)

Computed from annual income statement, balance sheet and cash flow, with
currency conversion when a company reports in a different currency from its
listing (for example BHP and CSL report in USD but trade in AUD).

* **Value**: earnings yield, FCF yield, book-to-market, EBITDA/EV.
* **Quality**: ROE, gross profitability (Novy-Marx 2013), accruals (Sloan
  1996), leverage, FCF margin, and the **Piotroski (2000) F-score**, the
  nine-signal test of profitability, funding and efficiency. Profitability,
  growth, safety and payout follow the definition in Asness, Frazzini &
  Pedersen, *Quality Minus Junk* (2019).
* **Growth**: revenue growth, EPS growth, and an **improver score** (rising
  gross margin, net margin and FCF), the ClearBridge idea from p18.
* **Dividend cut risk**: a logistic score from payout above earnings or FCF,
  falling EPS, high leverage, an outsized yield and a price collapse.
  Morningstar's 20-year review found payout ratio the strongest single
  warning sign of a cut. This is a heuristic ranking, not Plato's model.
* **Hard exclusions**: dividend traps (yield > 7% plus a red flag) and
  concept stocks (negative earnings and negative free cash flow).

Banks are scored only on the metrics that apply to them (no gross margin,
FCF or current ratio).

**Limitation:** Yahoo provides about four years of annual statements, not
point-in-time history, so the fundamental layer **cannot be backtested
honestly**. It is used for live ranking and screening only. Its weights (20%
quality, 15% value, 10% growth) are priors from the literature and the guide,
not fitted numbers.

## Layer 4: portfolio and risk (`portfolio.py`, `regime.py`)

1. Take the top 12 names by score, excluding flagged stocks.
2. Weight by inverse 3-month volatility.
3. Cap each stock at 12% and each sector at 30%.
4. Scale the whole book so forecast volatility ≤ 15% a year (Moreira & Muir
   2017; later studies dispute how much this adds, so it is easy to switch off
   with `--no-vol-target`).
5. Multiply by the regime dial: −30% when the index is below its 200-day
   average, −20% when 1-month volatility is 1.5× its 1-year level, −15% when
   high-yield spreads are 1 point above their 1-year average, −10% on a
   post-inversion curve re-steepening. Floor 40%.
   Market-specific signals are added where they exist: India VIX above 1.4×
   its one-year median counts as volatility stress, and a rupee fall of more
   than 4% in three months cuts a further 10% (see [INDIA.md](INDIA.md)).
6. Charge 10 bps per unit of turnover (20 bps in India, where STT and stamp
   duty apply); let weights drift between rebalances.

## Regime dashboard (`quantmodel regime`)

Trend, volatility, drawdown, 10y-2y curve and high-yield spread (FRED), small
vs large-cap relative trend (the Yarra rate-cut thesis, p13), and the percentile of the
equity/commodity ratio (the Janus Henderson thesis, p29).

## Technical analysis layer (`technical.py`, `ta_study.py`)

Built from the NSE NCFM *Technical Analysis Module*. See `TA_BOOK.md` for the
concept-by-concept map.

* **Causality.** Swing pivots come from a zigzag (2×ATR or 5%; 4×ATR or 10%
  for major swings) and are dated on the bar that *confirms* them, not on the
  extreme. Every detector and feature passes a truncation test: computing on
  data cut at day *t* gives the same value at *t* as computing on the full
  history.
* **Events.** Each detector emits dated events with the book's predicted
  direction. Entry is at the next open. The abnormal return is the stock's
  excess over the leave-one-out universe mean, minus the mean of stocks in the
  same cell (21-day return tercile × trend). Statistics are month-clustered t
  and a month-block bootstrap; the larger p-value is used. One
  Benjamini-Hochberg family at q = 0.10 covers all confirmatory detectors.
  There are two placebos: 200 sets of random dates in the same stocks, and a 63-day lag.
* **Features.** The event states are decayed and the indicators are normalised.
  The decayed event states enter the model raw, and the rest are ranked.
  Each one gets a residual IC (orthogonal to the 17 base features) with a
  Newey-West t.
* **Model test.** The baseline (R1) is compared with the baseline plus a
  12-feature TA block (R2) and with that block permuted across stocks (R4).
  The test is the paired monthly IC difference. Adoption needs t ≥ 2.24, a
  gain of at least 0.005, a positive gain in all three sub-periods, a
  non-negative gain in the sealed 2023-26 hold-out, and no clear Sharpe loss.

## Data repairs

Free data has bad ticks and, in India especially, demergers that were never
adjusted. For universes marked `clean_prices` (India), a jump of more than
30% that reverses within three days is removed. A one-day fall of more than
35% that does not reverse is back-adjusted as a corporate action. Every
repair is printed and listed in the backtest caveats (`data.clean_prices`).

## Known limitations

* **Survivorship bias.** Universes are today's constituents; failed
  companies are missing. Backtest returns are therefore optimistic.
* **Cash earns 0%** in the simulation, which understates returns when the
  model holds cash.
* **Small universes.** 50-70 stocks is small for cross-sectional models;
  ICs are noisy, so look at t-stats, not single years.
* **No point-in-time fundamentals** (see above).
* **Yahoo data** is free and occasionally wrong (splits, missing days).
* **NSE closes** are a 30-minute volume-weighted average, not the last trade,
  so candle bodies and shadows are distorted. TA events therefore enter at
  the next open.
* Forecasts are relative. A stock ranked first in a falling market can still
  lose money.

## References

* Amihud, Y. (2002). Illiquidity and stock returns. *Journal of Financial Markets*.
* Asness, C., Frazzini, A., Pedersen, L. (2019). Quality minus junk. *Review of Accounting Studies* 24(1).
* Asness, C., Moskowitz, T., Pedersen, L. (2013). Value and momentum everywhere. *Journal of Finance*.
* Faber, M. (2007). A quantitative approach to tactical asset allocation. *Journal of Wealth Management*.
* Frazzini, A., Pedersen, L. (2014). Betting against beta. *Journal of Financial Economics*.
* George, T., Hwang, C. (2004). The 52-week high and momentum investing. *Journal of Finance*.
* Gu, S., Kelly, B., Xiu, D. (2020). Empirical asset pricing via machine learning. *Review of Financial Studies* 33(5).
* Jegadeesh, N., Titman, S. (1993). Returns to buying winners and selling losers. *Journal of Finance*.
* López de Prado, M. (2018). *Advances in Financial Machine Learning*. Wiley.
* Moreira, A., Muir, T. (2017). Volatility-managed portfolios. *Journal of Finance* 72(4).
* Novy-Marx, R. (2013). The other side of value: the gross profitability premium. *Journal of Financial Economics*.
* Piotroski, J. (2000). Value investing: the use of historical financial statement information. *Journal of Accounting Research*.
* Sloan, R. (1996). Do stock prices fully reflect information in accruals and cash flows? *The Accounting Review*.
