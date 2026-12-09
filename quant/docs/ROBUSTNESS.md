# Institutional checks: new models, portfolio construction, factor attribution, overfitting

A review proposed pushing the model toward institutional practice. The proposal covered:
* ranking losses and model ensembles;
* formulaic alphas;
* turnover-aware optimisation with a no-trade buffer;
* attribution against the IIM Ahmedabad India factors;
* defences against backtest overfitting (CSCV / PBO and the deflated Sharpe ratio).

All of it was built and tested here, on the same data and walk-forward as
before.

    python -m quantmodel upgrade-run --horizon 3m --variants v6,v7,v8,v9
    python -m quantmodel construct-backtest --variant v3   # -> output/upgrades/construct_v3_3m.md
    python -m quantmodel robustness --variant v3           # -> output/upgrades/robustness_v3_3m.md
    python -m quantmodel plan                              # today's basket, now from the optimiser

## Summary

| Question | Answer |
|---|---|
| Do LightGBM (Huber or LambdaRank) or a Ridge+LightGBM blend beat Ridge? | **No**, on the honest (size-neutral) measure. The trees rank slightly better on raw IC, but they quietly re-learn a small-cap tilt. |
| Do the formulaic alphas help? | A little at 1 month (+0.08% a month, in every window), nothing that matters at 3 months. |
| Does turnover-aware construction help? | **Yes**: about +2 points a year over the current rule after costs, and +2.8 after tax, with less than half the trading. **Adopted** for `plan`. |
| Is there alpha after the India market, size, value and momentum factors? | **Not significantly**: about +1.6% a year, t 0.7. Most of the model's edge is momentum exposure. |
| How much does survivorship inflate the backtests? | About **+7% a year**: today's 100 most liquid stocks, held equally, show +6.8% "alpha" (t 4.5) against the survivorship-adjusted factors. |
| Does the result survive the number of things tried? | **Not at the 95% bar.** Deflated Sharpe is 60-74% for the model and 55-70% for the optimiser. |

## 1. Model families (variants v6-v9)

Columns: top fifth of stocks by score minus the average stock, per horizon,
after the score's correlation with size is removed (t-statistic in brackets).
The other columns are in `output/upgrades/report.md`.

| Variant | 3 months, all dates | 3m, 2014-2019 | 3m, 2023+ | 1 month, all dates | 1m, 2023+ | Raw IC, 3m |
|---|---|---|---|---|---|---|
| v3 Ridge (current) | +2.20% (5.4) | +1.69% (3.5) | +2.87% (3.3) | +0.58% (5.2) | +0.69% (2.9) | 0.058 |
| v6 v3 + 12 formulaic alphas | +2.29% (5.8) | +1.92% (4.5) | +2.83% (3.3) | +0.66% (5.8) | +0.74% (3.0) | 0.060 |
| v7 LightGBM, Huber loss | +1.94% (6.0) | +1.86% (4.4) | +1.87% (3.5) | +0.56% (5.0) | +0.44% (2.5) | 0.071 |
| v8 LightGBM LambdaRank | +1.98% (5.7) | +1.90% (4.3) | +1.80% (3.0) | +0.48% (4.7) | +0.56% (2.9) | 0.069 |
| v9 rank blend of Ridge and LightGBM | +2.07% (5.6) | +1.74% (3.9) | +2.18% (3.3) | +0.58% (5.2) | +0.51% (2.4) | 0.071 |

* **LightGBM** has the highest raw IC, but its size exposure comes back
  (-0.05 to -0.11, against 0.00 for Ridge on neutralised features). The trees
  rebuild size from interactions between features. Once that tilt is removed,
  it is no better than Ridge, and it is weaker since 2023.
* **The blend gains little** because the two families are not as different
  here as the proposal assumed. Their within-date score correlation is 0.63
  (Ridge vs Huber trees) and 0.60 (Ridge vs LambdaRank), not about 0.2. They
  are trained on the same features, and most of the signal is shared.
* **The formulaic alphas (v6)** add a small, consistent improvement at
  1 month: +0.66% vs +0.58%, better in every window. At 3 months the gain is
  within noise.
  * This is one of 46 trials. The PBO test below shows that picking a variant
    by its backtest is barely better than picking at random, so v6 is
    **not adopted** on this evidence alone.
  * It is a candidate to watch: re-test it once a year of new data arrives.

## 2. Portfolio construction with costs and tax (v3 3-month scores, 2013-2026)

Every row:
* chooses among the 100 most traded stocks on each date;
* rebalances every 20 trading days;
* pays 0.20% per rupee traded, each way.

Tax is simulated by financial year on realised gains: short-term 15%, then 20%
from 23 July 2024; long-term 10% from April 2018, then 12.5%; losses offset
gains and carry forward (`construct.py`).

| Construction | CAGR before tax | CAGR after tax | vs equal-weight top 100 (before tax) | Sharpe | Max drawdown | Turnover a year (one way) | Stocks |
|---|---|---|---|---|---|---|---|
| S1L (previous plan): top 15, inverse-ATR, caps | +20.2% | +17.0% | +1.5% | 0.94 | -42.5% | 5.8x | 15 |
| H: S1L + hold while in the top 30 | +21.5% | +18.7% | +2.8% | 0.99 | -40.3% | 3.3x | 15 |
| **OPT: convex optimiser** | **+22.3%** | **+19.8%** | **+3.6%** | **1.08** | -40.6% | 2.4x | 42 |
| H, hold while in top 20 | +19.3% | +16.4% | +0.6% | 0.91 | -42.6% | 4.6x | 15 |
| H, hold while in top 45 | +20.0% | +17.7% | +1.3% | 0.92 | -41.1% | 2.7x | 15 |
| OPT, risk aversion 3 | +22.7% | +19.8% | +4.0% | 1.01 | -41.5% | 3.0x | 20 |
| OPT, risk aversion 30 | +20.9% | +19.0% | +2.2% | 1.08 | -39.0% | 1.8x | 73 |
| OPT, no turnover penalty | +22.0% | +18.8% | +3.3% | 1.07 | -42.0% | 5.2x | 39 |
| OPT, 3x turnover penalty | +19.8% | +18.4% | +1.1% | 0.98 | -40.0% | 0.9x | 50 |
| Equal-weight top 100 then (no costs, no tax) | +18.7% | | | 1.02 | -38.4% | | 100 |
| NIFTYBEES | +12.6% | | | 0.88 | -36.3% | | |

The optimiser maximises

    alpha'w - gamma (w-b)' S (w-b) - lambda |w - w_prev|_1

where:
* alpha = IC 0.05 x volatility x the score's normal z-value (Grinold's rule);
* S = Ledoit-Wolf shrunk covariance over 252 days;
* b = equal weight across the eligible stocks;
* lambda = the trading cost.

It is long only, fully invested, with at most 10% per stock and 35% per sector.

* **The optimiser beats the 15-stock rule in every setting tried**: +1.1 to
  +4.0 points over equal weight, against +1.5 for S1L. It turns over less than
  half as much and pays less tax. Its gain comes from three things:
  * holding more stocks, which cuts the noise of a 15-name basket;
  * using the covariance, so correlated banks or metals are not a double bet;
  * not trading small changes in rank.
* **The no-trade buffer (H)** works too: +1.3 points before tax, +1.7 after,
  with 40% less trading. But its result depends on the buffer width: top 20
  or top 45 is no better than S1L.
* **The tax effect is real.** S1L loses 3.2 points a year to tax and the
  optimiser 2.5. A 3x turnover penalty cuts the drag to 1.3 points but gives
  up more return than it saves.

`plan` now uses OPT. It saves its weights (`output/upgrades/plan_weights_OPT.json`),
so the next run charges turnover against what is actually held. Positions under
0.5% are dropped from the live list.

## 3. Factor attribution: IIM Ahmedabad survivorship-adjusted India factors

The daily returns of each stream are regressed on four factors (Agarwalla,
Jacob and Varma's data library, 1993-2025):
* market (MF);
* size (SMB);
* value (HML);
* momentum (WML).

Newey-West t-statistics (10 lags) are shown in brackets. Long-only rows are
measured over the risk-free rate.

| Return stream | Alpha a year (t) | Market | Size | Value | Momentum | R² |
|---|---|---|---|---|---|---|
| v3 top fifth minus liquid top 100 (no costs) | +1.6% (0.7) | +0.13 | +0.08 | +0.05 | **+0.23 (t 11.8)** | 0.21 |
| v3 top fifth minus bottom fifth (no costs) | +2.1% (0.6) | +0.21 | +0.13 | +0.09 | **+0.48 (t 15.9)** | 0.27 |
| Plain 12-1 momentum, top fifth minus liquid top 100 | -1.7% (-0.8) | | +0.10 | +0.03 | +0.41 | 0.33 |
| v3 minus plain momentum | +3.3% (1.4) | | -0.01 | +0.02 | -0.18 | 0.09 |
| OPT portfolio minus equal-weight top 100 | +1.1% (0.8) | +0.06 | +0.04 | +0.02 | +0.15 (t 13.0) | 0.15 |
| OPT portfolio, after costs | +3.3% (1.6) | +1.18 | +0.07 | +0.16 | +0.10 | 0.86 |
| S1L portfolio (previous plan) | +0.4% (0.1) | +1.22 | +0.13 | +0.16 | +0.19 | 0.79 |
| **Equal-weight top 100 then (the universe itself)** | **+6.8% (4.5)** | +1.02 | +0.07 | +0.14 | -0.04 | 0.91 |
| NIFTYBEES | +1.8% (1.1) | +0.90 | -0.17 | -0.09 | -0.08 | 0.69 |

* **Momentum drives most of the active return.** Once the four factors are
  removed, the model's stock selection leaves about +1.6% a year, which is
  not significant.
* **The model is a better momentum strategy than momentum itself.** Its
  active Sharpe is 0.63, against 0.33 for a plain 12-1 momentum ranking on the
  same stocks; their monthly correlation is 0.53. What it adds beyond momentum
  (+3.3% a year, t 1.4) is suggestive but unproven.
* **Survivorship, measured.** Holding today's 100 most liquid stocks equally
  shows +6.8% a year of "alpha" (t 4.5) against factors built without
  survivorship bias. That is about how much any backtest on a list of
  present-day stocks is flattered. It is why every comparison in these docs
  is made against the same universe, not against NIFTY.

## 4. Overfitting: CSCV / probability of backtest overfitting

The monthly returns of every strategy tried are cut into 16 blocks. For each
of the 12,870 ways to call 8 blocks "in sample", the method:
* picks the best in-sample strategy;
* records where that strategy ranks out of sample.

| Strategies compared | Count | PBO | P(best in-sample loses out of sample) | Sharpe slope, in to out of sample |
|---|---|---|---|---|
| Model variants v0-v9, 1m and 3m (top fifth minus liquid top 100) | 20 | 62% | 3% | -0.69 |
| Portfolio constructions (minus equal-weight top 100) | 9 | 26% | 5% | -0.92 |

* **Model variants.** Nearly all of them make money out of sample: the
  in-sample winner lost in only 3% of splits. But choosing between them by
  backtest is no better than chance (PBO 62%). The differences between
  variants are noise, and this is why v6 and the LightGBM models are not
  adopted on their backtests.
* **Constructions.** Picking by backtest is somewhat informative (PBO 26%),
  although in-sample winners still shrink out of sample.

## 5. Deflated Sharpe ratio

The trials counted are the 46 configurations on the 1-month and 3-month path
(`robustness.TRIALS`), and, more harshly, 200 for everything else tried in
the project.

| Strategy (monthly, active) | Sharpe | Trials | Sharpe that luck alone would reach | Probabilistic Sharpe (vs 0) | Deflated Sharpe |
|---|---|---|---|---|---|
| v3 3m top fifth minus liquid top 100 | 0.63 | 46 | 0.46 | 99% | 74% |
| same | 0.63 | 200 | 0.57 | 99% | 60% |
| OPT minus equal-weight top 100 | 0.60 | 46 | 0.46 | 99% | 70% |
| same | 0.60 | 200 | 0.57 | 99% | 55% |
| S1L minus equal-weight top 100 | 0.21 | 46 | 0.46 | 79% | 18% |

On its own, the edge is clearly positive: 99% probability that the active
Sharpe is above zero. After allowing for how many things were tried, it falls
short of the usual 95% bar. The previous 15-stock rule (S1L) does not come
close.

## What was not done, and why

* **Quality (QMJ) factors** need point-in-time accounting data: ROE, cash
  flow, accruals and promoter pledges as they were known on each date. No
  free source provides this for Indian stocks over ten-plus years. Yahoo
  gives about four years of restated annual statements, which would leak the
  future. This is the most promising missing piece, and it needs a paid
  fundamentals feed (for example CMIE Prowess or Capitaline).
* **Quarterly FII/DII shareholding shifts** have the same problem: the
  history is not available point in time for free.
* **Qlib, DoubleEnsemble, TRA, MASTER, FactorVAE.** These were not ported:
  * with 100-183 stocks and about 13 years, the deep models would overfit
    (as the proposal itself notes);
  * the PBO result says that even the simpler variants cannot be told apart
    by backtest.
  More model capacity is not the bottleneck; better data (quality,
  point-in-time membership) is.
* **Implementation shortfall and drift monitoring** need live fills. The
  system places no orders, so there are none to measure yet.

## What this means in practice

The 3-month model is a disciplined momentum-plus tilt within liquid Indian
stocks. Built into a turnover-aware portfolio, it has beaten its own universe
by about 2-4 points a year before tax, in a backtest that is still flattered
by survivorship. It is not proven to be more than momentum, and it is not
proven against the number of variants tried. The honest expectation is a
small edge over an equal-weight liquid basket, with long stretches of
underperformance.

Research output, not investment advice.

---

# Fine-tuning round: after tax, real accounts, real benchmarks

    python -m quantmodel construct-finetune      # -> output/upgrades/fine_tune_v3_3m.md

## Apples-to-apples, after tax

**How every row is treated:**
* It pays 0.20% per rupee traded each way, a 0.40% round trip.
* It is taxed on realised gains by financial year.
* It is **sold at the end**, so unrealised gains are taxed too.

**Funds** bought once pay 12.5% long-term gains tax on the whole gain at the sale and nothing on
their internal rebalancing. The momentum fund also pays a 0.40% yearly expense ratio.

| Strategy, 2013-2026 | Before tax | After tax | vs equal-weight top 100 | vs Momentum 30 fund | Sharpe | Max drawdown | Turnover |
|---|---|---|---|---|---|---|---|
| S1L: top 15 (old plan) | 19.7% | 16.5% | +0.1% | −5.5% | 0.94 | −42.5% | 5.8x |
| OPT: optimiser | 21.8% | 19.1% | +2.8% | −2.8% | 1.08 | −40.6% | 2.4x |
| **OPT, tax-aware selling** | 21.4% | **20.1%** | +3.7% | −1.9% | 1.06 | −39.6% | **1.3x** |
| OPT, crash guard: risk aversion 30 | 21.8% | 19.2% | +2.8% | −2.8% | 1.10 | −39.2% | 2.5x |
| **OPT, crash guard: half in NIFTYBEES** | 21.7% | 19.3% | +3.0% | −2.6% | 1.11 | **−38.4%** | 2.6x |
| Equal-weight top 100 (same costs and tax) | 17.8% | 16.4% | 0 | −5.6% | 1.00 | −39.3% | 0.9x |
| NIFTY 200 Momentum 30 fund (replica on the same stocks) | 23.1% | **22.0%** | +5.6% | 0 | 1.14 | −37.4% | |
| NIFTYBEES | 12.3% | 11.5% | −4.9% | −10.5% | 0.88 | −36.3% | |

**What the comparison shows:**
* **Tax-aware selling** turns into a full point a year after tax and halves turnover. Selling a
  winner costs its trading cost plus a quarter of the tax it brings forward. Within 270-365 days
  of purchase it also costs the 20%→12.5% rate difference. **Adopted.**
* **The crash guard** fires on 10% of days (NIFTY below its 200-day average *and* 20-day
  volatility above its 3-year 80th percentile). Putting half the sleeve in NIFTYBEES then improves
  the drawdown and Sharpe slightly and costs nothing. **Adopted** as the sheet's HALF-SIZE state.
* **A momentum index fund beat the plan over the full period.** A replica of the NIFTY 200
  Momentum 30 method on the same stocks returned 22.0% a year after tax, against 20.1% for the
  best version of the plan. The replica approximates the published method: 6- and 12-month
  returns over volatility, the top 30, score-tilted weights capped at 5%, rebalanced every June
  and December. It inherits the same survivorship, so the comparison is fair. The plan's edge
  over an equal-weight basket is real in this backtest, but a simple momentum index did better.

The two adopted rules together (what `plan` now runs): 21.4% before tax, **20.0% after tax**,
Sharpe 1.09, maximum drawdown −37.1%, turnover 1.8x a year.

## Since a real Momentum 30 ETF has traded (September 2022 onward)

| | Before tax | After tax |
|---|---|---|
| OPT (empty account on 1 Sep 2022) | 23.1% | 19.7% |
| Equal-weight top 100 | 19.0% | 16.5% |
| **Momentum 30 ETF (MOMENTUM.NS, actual)** | 11.5% | 10.3% |
| Momentum 30 replica | 16.9% | 15.2% |
| NIFTYBEES | 10.6% | 9.4% |

The actual ETF made 5.4 points a year less than the replica. That gap is mostly the survivorship
our universe adds, which flatters every row here except the ETF and NIFTYBEES. Over these four
years the plan beat both momentum rows, but the plan's own figure carries that same flattery.
**Verdict:**
* Neither the backtest nor the short live ETF history shows the plan clearly beating a low-cost
  momentum index fund after tax and survivorship.
* Until the live scorecard says otherwise, a NIFTY 200 Momentum 30 fund is the sensible default
  for a momentum sleeve; the plan is tracked against it.

## Real account sizes

Each account buys whole shares only, pays a ₹15.93 depository charge per stock sold, and only
holds stocks priced under 5% of the account.

| Account | Construction | Before tax | After tax |
|---|---|---|---|
| Unlimited | OPT (about 42 stocks) | 21.8% | 19.1% |
| ₹1 lakh | OPT | 20.6% | 17.9% |
| ₹1 lakh | OPT, 15 stocks | 19.9% | 16.2% |
| ₹3 lakh | OPT | 21.3% | 18.7% |
| ₹3 lakh | OPT, 15 stocks | 21.7% | 18.7% |
| ₹10 lakh | OPT | 21.6% | 19.0% |
| ₹10 lakh | OPT, 15 stocks | 22.1% | 19.0% |

* From about ₹3 lakh the plan works almost as well as with unlimited money.
* At ₹1 lakh, rounding and DP charges cost 1-3 points a year.
* A 15-stock version is as good as the full one from ₹3 lakh, at higher turnover.

Old share prices here are split-adjusted, so they are lower than the real ones were; rounding
costs are, if anything, understated.

## Checks on the mechanics

* **Units.** Everything in the optimiser is per 20-trading-day rebalance:
  * the covariance is the daily Ledoit-Wolf estimate × 20;
  * alpha = IC × 20-day volatility × z;
  * the turnover penalty charges the 0.20% cost on each buy and each sell (a 0.40% round trip),
    once per trade.

  The IC of 0.05 comes from the 3-month horizon, so the per-period alpha is about 1.8× a
  pro-rata share. If anything, that leans toward trading. But tripling the penalty lowered the
  after-tax return, so the penalty is not too small.
* **Costs.** 0.20% a side covers:
  * STT 0.1%;
  * stamp duty 0.015% on buys;
  * exchange, SEBI and GST charges;
  * about 0.07% of spread and impact for liquid stocks.

  That is conservative against the usual 0.25-0.35% statutory round trip. DP charges are modelled
  in the account-size test.
* **`w_prev`.** The sheet reads current holdings from `holdings.json` (shares, average price,
  purchase date), not from the last plan. It rebalances only when 20 trading days have passed
  since the last real rebalance; it acts in between only on a news veto.

## Intraday changes

* **Live snapshots read Upstox only.** One fetch takes seconds, so a 09:46 prediction is not
  delayed by Fyers' four-minute pacing. Fyers is used live only if Upstox fails or misses more
  than 10% of stocks. The full Upstox-vs-Fyers cross-check runs after the close
  (`track-report --source combined`).
* **Corporate actions.** Broker bars are not adjusted for splits, bonuses or demergers. Each
  session's last bar is compared with Yahoo's adjusted close. Wherever that ratio steps by more
  than 4% (a 1:5 bonus is −16.7%), the earlier bars are rescaled. This catches the actions the
  20%-gap guard missed.
* **The live setup scan was removed from the schedule**, since 5 years of tests showed no edge.
  The tracker keeps running.

---

# Round 3: closing the gaps (deals, filings, macro, quality, intraday)

## Stock-specific macro tailwinds (v10): tested, not adopted

* **How the feature was built:** a 63-session beta of each stock to each macro series' previous-session
  move (copper, Brent, gold, USD/INR, the US 10-year yield), winsorised and shrunk halfway toward the
  sector median. Implied tailwind = Σ beta × the series' move over 5 and 21 sessions.
* **Size and beta:** neutralised like the other v3 features.

| | 3 months, size-neutral top fifth vs average (t) | 1 month (t) |
|---|---|---|
| v3 | +2.20% (5.4) | +0.58% (5.2) |
| v10 = v3 + macro tailwinds | +2.18% (5.3) | +0.59% (5.2) |

On their own the tailwinds have rank IC +0.001 to +0.012 (t ≤ 1.0, 2012-2026). Indian stocks
already price these macro moves within the session, so there is no lead to capture.
(`python -m quantmodel upgrade-run --variants v10`; `macro.py`.)

## Intraday tracker training window: adopted

| 250 sessions, Dec 2025 - Dec 2026 | IC (t) | Top fifth minus bottom fifth (t) |
|---|---|---|
| 120 sessions (old default) | +0.037 (6.9) | t 4.2 |
| **500 sessions, half-life 120 (new default)** | **+0.041 (6.9)** | **t 4.8** |

The longer window spans both trending and reverting stretches. Weighting recent sessions keeps it
current.

## Execution and tax mechanics (round 3b)

| Change | Test | Result | Status |
|---|---|---|---|
| Tax lots, first in first out, each with its own holding period; ₹1.25 lakh long-term exemption; 4% cess; loss set-off; harvesting ideas | Unit tests (`tests/test_taxlots.py`) | The sheet's tax estimates and cliff flags are per lot and marginal to the year so far | **Adopted** |
| Trim to half size the day the crash-risk state starts | 2013-2026, the plan as run | 19.3% after tax vs 20.0%; max drawdown −37.9% vs −37.1%; turnover 2.0x vs 1.8x | Rejected: the state flickers, so trimming at once sells dips |
| 63-day + 126-day target blend | 682 dates; selection and the after-tax plan | Size-neutral +2.27% vs +2.20% a quarter; plan 19.8% vs 20.0% after tax | Rejected: the two targets rank almost identically |
| Completed bars only | Unit test | A 09:46 run never stores or uses the half-formed 09:45 bar | **Adopted** |
| Gap-up buy timing | Unit test | A stock that opens more than 1.5 ATR up gets a capped limit (previous close + 0.5 ATR); waiting is reserved for intraday rallies | **Adopted** |

**Optimiser units.** The covariance is estimated from the last 252 days of daily returns and
multiplied by 20. The expected return uses the 20-day volatility from that same matrix. Risk,
return and the per-trade cost are therefore all in 20-day (one rebalance) units. The 252 days is
the estimation window, not the horizon.

## Next data steps under way

* **ROE and cash backing.** The September and March results files contain equity (at the
  reporting date) and year-to-date operating cash flow and profit; 466 of the first 1,424 cached
  files have them. The parser now reads them. ROE (trailing profit / equity) and CFO / profit
  (not for financials) join the quality-value score after a re-parse of the cached files.
* **Point-in-time universe.** `pit-collect` downloads NSE's daily bhavcopy since 2013, keeping:
  * series EQ with company ISINs (INE...) only, which drops ETFs that also trade as EQ;
  * rows keyed on ISIN across the legacy and UDiFF formats;
  * NSE's delisted list.

  Returns use NSE's previous close, which is already adjusted for splits and bonuses on the
  ex-date. `pit-universe` reports how much of each year's top 100 is missing from today's list.

## Intraday tracker features: adopted

| 250 sessions, Dec 2025 - Dec 2026 | IC (t) | Top fifth minus bottom fifth (t) | Days with IC > 0 |
|---|---|---|---|
| 500 sessions, half-life 120, original 15 features | +0.041 (6.9) | t 4.8 | 67% |
| **+ sector-relative moves (since the open and over 30 minutes), (close − VWAP)/ATR14 × log relative volume, no NIFTY-level inputs** | **+0.048 (9.0)** | **t 5.9** | **72%** |
| NIFTY-level inputs simply dropped (120 sessions) | +0.035 (6.9) | t 4.0 | 68% |

The gain comes from the new features, not from dropping NIFTY's. The spread is still
+0.06-0.11% per snapshot, below the ~0.15% round trip, so the tracker remains a tracking and
buy-timing tool.

## Quality-value score from NSE filings: tested, not adopted

Inputs, ranked within sector (financials: no margin, growth or cash-flow inputs):
* earnings yield;
* change in trailing net margin;
* profit growth;
* promoter holding change;
* ROE;
* operating cash flow / profit.

Each filing is used from the session after NSE published it. Coverage is enough from August 2019
(363 dates).

| 2019-2026 | 3 months: IC (t) | 3m size-neutral top fifth (t) | 1 month: IC (t) | 1m size-neutral top fifth (t) |
|---|---|---|---|---|
| v3 alone | +0.061 (2.7) | +3.04% (5.0) | +0.041 (3.5) | +0.67% (4.0) |
| quality-value alone | +0.009 (0.6) | +0.34% (0.7) | +0.004 (0.6) | −0.00% (0.0) |
| 0.75 v3 + 0.25 quality-value | +0.061 (2.7) | +2.86% (4.7) | +0.041 (3.3) | +0.67% (3.9) |

* **No sector tilt:** the within-sector ranking works. In the top fifth, no sector's share moves by
  more than 0.6 points.
* **No help in crashes:** in the 39 crash-risk dates, quality's IC is −0.023, no better than v3's
  −0.022.
* **Weakly opposite to v3** (rank correlation −0.06), but with no signal of its own, so blending
  only dilutes.

**Verdict.** Not adopted. The collector and score stay, to re-test as more half-year and
annual history accumulates (ROE and cash flow start mid-2019 here).

## Survivorship gap, measured from NSE's bhavcopy

The bhavcopy archive covers 3,424 sessions since 2013 (equities only, keyed on ISIN, delisted
stocks included). For each year, the share of stocks that were ever in the top 100 by 63-day
traded value but are not in today's 183-stock list:

| 2013 | 2014 | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 37% | 38% | 38% | 38% | 34% | 35% | 25% | 18% | 19% | 22% | 22% | 28% | 37% | 43% |

* **Before 2020:** the gaps are merged, delisted or faded companies (HDFC, Ranbaxy, Reliance
  Capital, Mindtree, Essar Oil). This is the survivorship bias in every backtest here.
* **2025-26:** the gaps are mostly recent listings and risers that the hand-made list lacks
  (Swiggy, Tejas Networks, Hero Motors). The live universe should be built from this ranking too.

## v3 and the plan on the point-in-time universe (`pit-backtest`): the edge does not survive

The panel is rebuilt from the bhavcopy: on each date the 200 stocks with the highest 63-session
traded value (EQ series, company ISINs), 1,038 companies in all, 148 of which stopped trading
before the end. Construction details, each checked against Yahoo for the 182 current stocks:

* **Split re-issues.** A split changes the ISIN in India. 429 ISINs that start within three
  sessions of another with the same symbol are chained into one company (without this, every
  split looked like a delisting plus a new stock with no history).
* **Bonuses.** Where NSE's previous close was not adjusted, the day opens at a standard ratio
  (-50%, -33.3%, -66.7% ...); 650 such days are corrected. Drops of 5-20% are never treated as
  bonuses (they are circuit limits and real falls).
* **Delistings.** After the last trade the price is held flat: a holding exits at its last traded
  price, and a label that crosses the delisting is the return up to that day, never missing.
* **Sectors.** The hand map for current stocks, else NSE's industry (from filings) mapped to the
  same 11 sectors, else `Unclassified` (about 20% of members on a typical date).
* **Price only.** NSE's previous close is not adjusted for dividends, so every point-in-time
  strategy here is understated by about 1% a year (median gap to Yahoo's total return, 2018-2026:
  0.9%). NIFTYBEES (Yahoo) includes dividends.

Out-of-sample predictions start in March 2018 (five years of history needed after 2013).

| 3-month selection, out of sample | IC (t) | Top fifth vs average (t) |
|---|---|---|
| Point-in-time universe, 2018-2026 | +0.033 (1.8) | +0.70% (1.5) |
| Point-in-time universe, 2020 onward | +0.012 (0.7) | +0.32% (0.7) |
| Same predictions, only stocks in today's list | +0.029 (1.5) | +1.11% (2.3) |
| Today's list, trained from 2013 too (control) | +0.067 (3.3) | +2.97% (5.7) |
| Today's list, trained from 2006 (the published v3) | +0.069 (3.4) | +2.97% (5.5) |

| Plan, 2018-03 to 2026-12, 0.20% a side | Before tax | After tax | Sharpe | Max drawdown |
|---|---|---|---|---|
| The plan, point-in-time universe | +11.9% | +10.7% | 0.64 | -46.0% |
| Equal-weight 100 most traded, point-in-time | +10.2% | +9.1% | 0.59 | -49.4% |
| Momentum 30 replica, point-in-time universe | +21.9% | +20.4% | 0.98 | -37.5% |
| NIFTYBEES | +12.4% | +11.3% | 0.86 | -36.3% |
| The plan on today's list (same window) | +21.2% | +19.3% | 1.03 | -38.6% |

What this says:

* **Most of v3's edge was survivorship.** The control rules out the shorter history: trained
  from 2013 on today's list, v3 still shows IC 0.067. Trained on the stocks that really were
  liquid at the time, the IC falls to 0.033 and to 0.012 (t 0.7) since 2020. Even scored only on
  today's survivors, the point-in-time model is much weaker: what v3 learned from today's list
  ("stocks that fell tend to come back") is true of survivors and false of the market.
* **The plan does not beat NIFTYBEES** on this universe (10.7% vs 11.3% after tax; about even
  after adding back dividends), and it trails a plain momentum index built the same way by
  ~10 points a year.
* **Momentum itself survives.** The Momentum 30 replica earns the same on both universes (21.9%
  vs 21.0%, after fund costs, before tax), so the factor is real; v3's extra layer is not.
* The equal-weight 100 most traded earns -5.8% a year of factor alpha (t -2.7) here, against
  +6.8% on today's list: liquid names that later collapse (Yes Bank, DHFL, Jet Airways, Reliance
  Capital) are exactly what today's list leaves out.

Consequences, applied: the rebalance sheet stays available as a research tool, but the guide and
website now present a low-cost NIFTY 200 Momentum 30 fund as the default, with the plan's numbers
shown next to the point-in-time result. Any future model must be developed and judged on this
panel (`python -m quantmodel pit-backtest`), not on today's list.

## Institutional block-sale overhang: tested, flag only

**Data.** NSE bulk and block deals since 2016 come from the history endpoint's CSV form; the JSON
form stops at 70 rows per request, and the first download was truncated. After dropping same-day
round trips there are 58,775 rows: institutions 12,962, promoters 1,579, prop or HFT desks 2,828,
others 41,406. Sizes are in traded units, against market cap from the share count reported at
the time.

**Measurement.** Returns are counted from the first trade a 20:15 plan run could make.

| Net institutional or promoter sale in 10 sessions, ≥ 1% below the previous close | Events | 5 days after (t) | 15 days after (t) | Share falling > 5% in 5 days (other stocks) |
|---|---|---|---|---|
| ≥ 0.25% of market cap | 42 | −0.5% (−0.5) | +0.3% (0.1) | 19.0% (8.4%), p 0.02 |
| **≥ 0.5% (the rule tested)** | 38 | +0.5% (0.5) | +1.9% (0.6) | 15.8% (8.3%), p 0.09 |
| ≥ 1% | 21 | +1.1% (0.6) | +6.3% (1.4) | 14.3% (8.6%) |

**Verdict.** There is no supply overhang on average: prices do not lag after these sales. The
tails are wider in both directions, which is higher volatility, not a predictable fall. The
optimiser's risk model already penalises volatility. By the pre-agreed rule (mean t ≤ −2, or a
clearly worse tail with N ≥ 30), the overhang is a flag in the sheet, not a cap.

# Round 5: why v3 failed on the point-in-time panel, and what to build instead

`python -m quantmodel pit-experiments`, `pit-momentum`, `pit-quality` (all on the bhavcopy panel,
top 200 by traded value, 2018-2026 out of sample unless stated).

## Diagnosis: which signals survive without survivorship

Rank IC of each raw feature with the 3-month return in excess of NIFTY, 2014-2026 (t adjusted for
overlapping windows):

| Feature | Point-in-time universe | Today's 183-stock list |
|---|---|---|
| 12-1 momentum | +0.047 (t 1.7) | +0.056 (t 2.2) |
| 6-1 momentum | +0.039 (t 1.8) | +0.047 (t 2.2) |
| 52-week-high proximity | +0.061 (t 2.2) | +0.030 (t 1.2) |
| 1-month return | +0.013 (t 0.6) | +0.008 (t 0.4) |
| 5-day return | +0.008 (t 0.4) | -0.001 (t 0.0) |
| RSI(14) | +0.018 (t 0.9) | +0.010 (t 0.5) |
| Distance from 20-day low | -0.010 (t -0.5) | +0.017 (t 0.9) |
| Idiosyncratic volatility | -0.066 (t -2.2) | +0.030 (t 1.1) |
| Max drawdown, 1 year (higher = shallower) | +0.071 (t 2.1) | +0.025 (t 0.8) |
| Size (traded value) | -0.010 (t -0.7) | -0.097 (t -5.9) |

The short-term reversal features are near zero on both universes, so they were not what failed.
What flips is risk and size: on today's list small, volatile, beaten-down stocks look good (they
are the ones that came back); on the real universe low idiosyncratic volatility, shallow drawdowns
and nearness to the 52-week high win. Momentum is similar on both.

## Model variants (walk-forward, same purge, refits and window)

| Variant | IC (t), all | IC (t), 2020 on | Top fifth vs average (t) | Plan, after tax |
|---|---|---|---|---|
| v3 as published | +0.033 (1.8) | +0.012 (0.7) | +0.70% (1.5) | +10.1% |
| v3 without the reversal group | +0.033 (1.8) | +0.012 (0.7) | +0.73% (1.5) | +10.1% |
| v3, market-relative target (no sector median) | +0.034 (1.9) | +0.013 (0.8) | +0.52% (1.2) | +10.8% |
| Trend + low-vol Ridge (not neutralised) | +0.041 (1.5) | +0.013 (0.5) | +0.20% (0.3) | +10.7% |
| Trend + low-vol score, no model | +0.069 (2.7) | +0.032 (1.4) | +1.59% (2.6) | +12.8% |
| Momentum 30 replica (fund) | | | | **+20.4%** |
| NIFTYBEES | | | | +11.3% |

(Plan = tax-aware optimiser, crash guard half, alpha horizon fixed; see below.) Neither removing the
reversal group nor the sector median changes anything. A plain rank score of momentum, 52-week-high
proximity and low idiosyncratic volatility doubles the IC of every Ridge variant, but the optimiser
still turns it into 12.8%: it holds close to the equal-weight 100 most traded (9.1%), while the
Momentum 30 construction holds 30 names tilted to large, liquid stocks.

## The same signals inside the Momentum 30 construction

| Variant | Fund, after tax | Sharpe | Max drawdown | Self-run, after tax |
|---|---|---|---|---|
| Momentum 30 replica | +20.4% | 0.98 | -37.5% | +19.7% |
| + 52-week-high proximity (0.5) | +20.6% | 1.02 | -37.5% | +19.8% |
| + low idiosyncratic volatility (0.5) | +20.3% | 1.07 | -38.1% | +19.3% |
| + both (0.5 each) | +19.9% | 1.08 | -37.5% | +19.1% |
| + both (1.0 each) | +13.9% | 0.90 | -34.6% | +13.5% |

The tilts raise the Sharpe ratio a little and the return not at all; none passes the gate by more
than noise. Running the same holdings yourself (0.20% a side, tax by financial year) costs about
0.7 points a year against the fund. **Verdict: nothing beats a low-cost NIFTY 200 Momentum 30 fund
on the point-in-time panel; it stays the default.**

## Optimiser alpha horizon (fixed)

The covariance is per 20-day rebalance, and so is the volatility in alpha = IC x vol x z, but the IC
is for a 63-day forecast. Earned evenly, a 63-day forecast is worth IC x vol20 x z x sqrt(20/63) over
20 days, so alpha was 1.78x too large for its risk (the same as gamma 5.6 instead of 10; the 3.15x
first suggested would apply only if the volatility were 63-day). Fixed (`construct.H_SCALE`). On the
point-in-time panel: 10.1% after tax and 1.3x turnover, against 10.7% and 1.8x before: within noise,
same conclusion.

## Delisting haircut

23 members stopped trading in distress (NSE compulsory or liquidation delisting, or a 60% fall in the
last six months, or 30% with a last price under ₹50; share-swap mergers such as the 2020 PSU bank
amalgamations excluded): ABGSHIP, ARVINDREM, COREEDUTEC, COX&KINGS, DHFL, DOLPHINOFF, ELDERPHARM,
ESSDEE, FEL, FRETAIL, GITANJALI, GVKPIL, HDIL, JBFIND, JETAIRWAYS, JPASSOCIAT, KFA, KWALITY,
LAKSHVILAS, LITL, OPTOCIRCUI, SUNILHITEC, VIDEOIND. Valuing them 30% or 50% below their last trade
changes nothing for v3, the trend score or the Momentum 30 replica: none held a distress name when
it stopped trading (the liquidity and momentum filters had dropped them).

## Constructions (`pit-construction`)

| Signal | Construction | After tax | Sharpe | Max drawdown | Turnover | Names |
|---|---|---|---|---|---|---|
| Trend + low-vol score | Optimiser, risk vs equal weight (as run) | +12.8% | 0.76 | -44.5% | 1.1x | 66 |
| Trend + low-vol score | Optimiser, total risk (no anchor) | +10.3% | 0.81 | -30.7% | 1.2x | 27 |
| Trend + low-vol score | Rank buffer: top 20, keep while top 35, sectors <= 35% | +13.9% | 0.85 | -36.6% | 2.4x | 20 |
| Trend + low-vol score | Rank buffer, every 60 sessions | +12.7% | 0.80 | -34.3% | 1.6x | 20 |
| v3 | Optimiser (as run) | +10.1% | 0.62 | -45.8% | 1.3x | 65 |
| v3 | Optimiser, total risk | +10.1% | 0.80 | -30.7% | 1.2x | 30 |
| v3 | Rank buffer | +9.7% | 0.59 | -50.9% | 3.1x | 20 |
| Momentum 30 replica (fund) | semi-annual, 30 names | +20.4% | 0.98 | -37.5% | | 30 |

The optimiser does dilute the signal (65 names near equal weight), but no construction of these
signals gets near the replica. Removing the equal-weight anchor cuts the drawdown by a third and
tilts to low volatility, which costs return. What the replica has that these lack: 6- and 12-month
returns including the latest month, weights tilted to large, liquid stocks (score x traded value),
and only two rebalances a year.

## Quality as a junk gate

Members without NSE filings (often older or delisted companies whose archive is incomplete) are
kept eligible, never treated as junk: dropping them would quietly exclude the companies that later
disappeared, which is survivorship again. `pit-quality` reports coverage by year and shows the
biased version (missing = junk) only as a contrast row.

Results for the 500 point-in-time members missing from the cache were collected (`fund-collect
--half-yearly --symbols-file`; 84 had no XBRL on NSE at all). Momentum 30 replica, fund costs, tax at
the end:

| Gate | From 2019-06: after tax | Sharpe | Max drawdown | From 2021-06: after tax | Sharpe | Max drawdown |
|---|---|---|---|---|---|---|
| none | +23.5% | 1.07 | -37.5% | +16.5% | 0.84 | -35.3% |
| drop bottom 15% (missing stay eligible) | +24.5% | 1.13 | -37.5% | +17.8% | 0.91 | -32.2% |
| drop bottom 20% (missing stay eligible) | +24.2% | 1.13 | -37.5% | +17.4% | 0.91 | -32.3% |
| drop bottom 20% and missing (biased) | +14.0% | 0.72 | -55.7% | +14.2% | 0.79 | -31.8% |

Coverage of members at rebalance dates: 12-17% in 2019-20 (cash-flow tags start in the 2019 filings),
56% in 2021, 84-87% from 2022. The gate helps a little in both windows (about +1 point, higher Sharpe,
shallower drawdown since 2021) but on 11-15 rebalances it is not proven, and it cannot be applied to an
ETF: running the holdings yourself costs about 0.7 points a year. On watch, not adopted. The biased
row shows why missing filings must stay neutral: treating them as junk removes most of the early
universe and halves the return.

# Round 6: constructions, the replica's anatomy, total returns, intraday slices

## Constructions on the trend + low-vol score (`pitexp.construction_tests2`, price-only)

| Construction | After tax | Sharpe | Max drawdown | Turnover |
|---|---|---|---|---|
| Rank buffer: enter top 20, exit below 40, monthly | +12.7% | 0.79 | -38.0% | 2.2x |
| Same, every 125 sessions | +11.6% | 0.74 | -35.0% | 0.9x |
| Optimiser on total risk, 25 largest weights | +10.6% | 0.84 | -30.4% | 1.2x |
| Momentum 30 replica (fund) | +20.4% | 0.98 | -37.5% | |
| 70% fund / 30% best sleeve (bought once) | +18.5% | 0.95 | -37.5% | |
| 50% / 50% | +17.0% | 0.92 | -37.6% | |

The sleeve lowers the return of the mix without lowering its drawdown: low volatility did not cushion
the momentum crashes on this universe.

## Where the replica's return comes from (`pitexp.replica_anatomy`)

| Variant | After tax | Sharpe | Max drawdown |
|---|---|---|---|
| As built (score x traded value, 6m + 12m / vol, June + December, 30 names) | +20.4% | 0.98 | -37.5% |
| Equal weight | +19.9% | 0.98 | -37.8% |
| Weight by score only | +21.8% | 1.05 | -37.8% |
| Skip the latest month (6-1, 12-1) | +19.5% | 0.97 | -37.0% |
| No volatility scaling | +20.0% | 0.92 | -42.6% |
| Quarterly | +20.6% | 1.01 | -37.5% |
| 20 names | +23.2% | 1.08 | -39.3% |
| 50 names | +15.8% | 0.84 | -38.3% |

The return is robust to the weighting, the skip month, the volatility scaling and the rebalance
frequency; it comes from concentrated, plain 6- and 12-month momentum. Concentration matters most
(20 names better, 50 worse), but that is one setting among eight tried and you hold the real fund.
The trend + low-vol score dilutes exactly this: the skip month and the low-volatility tilt pull it
away from the strongest winners.

## Intraday tracker: 250 sessions of stock-level predictions

| Snapshot | Top tiers vs average (t) | Bottom tiers vs average (t) | Top minus bottom (t) |
|---|---|---|---|
| 09:45 | +0.035% (2.2) | -0.074% (-4.6) | +0.110% (3.9) |
| 11:15 | +0.040% (3.5) | -0.052% (-4.0) | +0.092% (4.3) |
| 13:15 | +0.036% (4.7) | -0.041% (-4.9) | +0.077% (5.9) |
| 14:45 | +0.025% (4.9) | -0.034% (-6.3) | +0.060% (6.7) |

* **Time of day:** the 9 December pattern (bearish calls sharper in the afternoon) does not hold over
  250 sessions: the bottom tier lags most from the morning and the edge fades through the day. The
  existing rule (weak intraday rank: sell this morning) is the one the data supports; it stays.
* **Relative volume:** stocks at 2x their usual volume or more: top minus bottom +0.146% (t 3.2), at
  1.5x +0.140% (t 4.9), against +0.080% for all. A long-short spread needs two round trips (~0.30%),
  so still below cost; the tracker report already shows this bucket.
* **Fresh filings:** +0.041% (t 2.1): weaker, not stronger.
* **Overnight:** from 14:45, holding to the next close lifts the spread to +0.09% (13:45: +0.12%), all
  from the next day's session (overnight alone -0.015%, t -1.0). Delivery trades cost about 0.25% a
  round trip against ~0.15% intraday, so it does not pay.

## Operations

* **Gemini facts at 20:05:** order value (dropped unless the number appears in the filing), its share
  of market cap, guidance direction and one-off flags, logged to `output/news/llm_facts.csv` for the
  forward news-features test; never a gate.
* **Live execution:** `sync-trades` compares every fill with the reference price on the archived sheet
  it followed (`output/upgrades/plans/`), in bps, with charges; the website's System page shows slippage,
  charges and the total against the 20 bps the backtests assume.
* **Fyers:** optional. Snapshots use Upstox; if there is no Fyers login that day, the 15:50 report runs
  on Upstox alone and says the cross-check was skipped. Fyers access tokens last one day; its refresh
  token (15 days) needs your PIN stored as a secret, so it is not automated.

# Round 7: regime allocation and concentrated momentum with a quality gate

`pitexp.regime_allocation`, `pitexp.concentrated_quality`, `pitexp.robustness_grid` (point-in-time,
total return, taxed accounts).

## Switching the Momentum 30 fund to a defensive sleeve

A taxed account holds the Momentum 30 fund and moves to a defensive fund while a regime signal is on,
paying 0.10% a side and Indian tax on each switch's realised gains; 2018-03 to 2026-12. Holding the fund:
+21.0% after tax, Sharpe 1.01, max drawdown -37.7%.

| Signal (checked at month-end unless stated) | To | Time defensive | After tax | Sharpe | Max drawdown |
|---|---|---|---|---|---|
| Crash state (below 200-day and 20-day vol > 80th pct) | arbitrage / liquid | 12% | +17.5% | 1.00 | -35.0% |
| Crash state | NIFTYBEES | 12% | +18.3% | 0.96 | -35.2% |
| Crash state | low-vol 30 | 12% | +19.3% | 1.02 | -35.0% |
| Crash state, daily | low-vol 30 | 11% | +17.3% | 0.95 | -35.0% |
| NIFTY below its 200-day average | arbitrage / liquid | 25% | +18.0% | 1.14 | -25.1% |
| NIFTY below its 200-day average | NIFTYBEES | 25% | +19.6% | 1.08 | -35.2% |
| NIFTY below its 200-day average | low-vol 30 | 25% | +21.2% | 1.17 | -29.7% |

Robustness of the trend switch (moving-average length):

| N-day average | To low-vol 30: after tax / Sharpe / max drawdown | To arbitrage: after tax / Sharpe / max drawdown |
|---|---|---|
| 100 | +21.2% / 1.21 / -29.7% | +18.3% / 1.24 / -17.2% |
| 150 | +21.7% / 1.21 / -29.7% | +15.8% / 1.03 / -25.1% |
| 200 | +21.2% / 1.17 / -29.7% | +18.0% / 1.14 / -25.1% |
| 250 | +19.9% / 1.06 / -32.0% | +16.3% / 0.96 / -28.4% |

The crash-state switch loses: it fires after the fall and switches back into the rebound. The plain
trend switch to a low-volatility fund keeps the fund's return and raises the Sharpe ratio, with the
worst drawdown 8 points shallower, across 100-200 days. Caveats: the low-volatility sleeve is a replica
on this universe (the real one would be a NIFTY100 Low Volatility 30 fund), one of nine combinations was
best, and 2018-2026 holds only about eight switches each way. **Adopted as a paper record only:** the
20:15 sheet logs the month-end signal to `output/upgrades/regime_paper.csv` and the website is unchanged.

## Concentrated momentum + quality gate, run yourself

| From 2019-06 (gate mostly inactive until 2021) | After tax | Sharpe | Max drawdown |
|---|---|---|---|
| Momentum 30 fund, held | +24.2% | 1.10 | -37.7% |
| Self-run, 30 names | +22.7% | 1.10 | -37.8% |
| Self-run, 20 names | +26.3% | 1.21 | -39.3% |
| Self-run, 20 names + bottom 15% quality out | +29.3% | 1.34 | -39.3% |
| Same + keep while in the top 30 | +28.2% | 1.29 | -38.1% |

Neighbourhood, self-run after tax from 2021-06 (fund held +17.2%):

| Names | No gate | Bottom 10% out | Bottom 15% out | Bottom 20% out |
|---|---|---|---|---|
| 15 | +12.3% | +13.0% | +13.7% | +13.8% |
| 20 | +16.8% | +18.8% | +20.7% | +21.0% |
| 25 | +16.8% | +17.6% | +16.9% | +17.4% |
| 30 | +15.8% | +17.2% | +17.6% | +17.9% |

The quality gate helps in every row (0.7 to 4 points), so it looks real. The 20-name result does not: 15
names is far worse and 25 no better than 30, so 20 is a lucky spike. The robust version (30 names, gate)
beats holding the fund by under a point after tax, on five years and ten rebalances: not worth running
yourself yet. Revisit when the filings history is longer.

## Production is frozen until June 2027

No change to v3, the sheet's orders, the tracker or the news gate: the live implementation-shortfall
log, the intraday tracker record and the Gemini facts (order size / market cap, guidance direction)
accumulate untouched for the June 2027 test. The only additions are logs (the regime paper record).
