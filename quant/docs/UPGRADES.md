# Model upgrades: what was built, what was tested, what was adopted

Five changes were proposed for the 1-month and 3-month models. Each was built,
then tested one at a time, out of sample, with the same walk-forward (purged,
yearly refits) as the rest of the project.

    python -m quantmodel upgrade-run --horizon 3m      # variants v0-v5 (slow; checkpointed)
    python -m quantmodel upgrade-run --horizon 1m
    python -m quantmodel upgrade-report                # tables below -> output/upgrades/report.md
    python -m quantmodel plan-backtest --variant v3    # decision layer -> output/upgrades/plan_backtest_v3_3m.md
    python -m quantmodel plan                          # today's basket (layer S1L)

| Variant | What changes |
|---|---|
| v0 | 74 large caps, Ridge, target = beat NIFTY (the current 3-month engine) |
| v1 | 183 liquid stocks (`india_wide`), otherwise v0 |
| v2 | + target = sector-neutral, volatility-scaled return (`sector_resid_target`, `ResidualRidgeModel`) |
| v3 | + every feature ranked and residualised on size (traded value) and beta, which are then dropped (`neutralize`) |
| v4 | v3 with one feature group pruned (3m: momentum and trend; 1m: volatility and risk) |
| v5 | v3 + NSE delivery % and stock-futures positioning (`nsedata.py`, from 2016) |

How to read the columns:

* **Top fifth vs avg** is the return of the stocks the model ranks in its top
  fifth, minus the average stock, over the horizon. The t-statistic is beside it.
* **Size exposure** is the rank correlation of the score with traded value. A
  negative number means the model leans toward smaller stocks.
* **Size-neutral** removes that lean first. It is the honest column: the
  earlier audit found that the old 3-month edge was mostly a small-cap tilt,
  which survivorship flatters.

## Results, 3 months (all out-of-sample dates, 2013-2026)

| Variant | IC (t) | Top fifth vs avg (t) | Net of 0.40% | Size exposure | Size-neutral (t) |
|---|---|---|---|---|---|
| v0 | +0.069 (3.1) | +1.90% (3.9) | +1.50% | -0.51 | +0.44% (1.0) |
| v1 | +0.091 (5.1) | +3.23% (7.3) | +2.83% | -0.63 | +0.92% (1.9) |
| v2 | +0.101 (6.1) | +3.91% (8.4) | +3.51% | -0.67 | +1.33% (2.6) |
| **v3** | +0.058 (3.9) | +2.20% (5.3) | +1.80% | **0.00** | **+2.20% (5.4)** |
| v4 | +0.051 (4.0) | +1.78% (4.8) | +1.38% | 0.00 | +1.72% (4.7) |

In 2014-2019, v3's size-neutral result is +1.69% (t 3.5) and v4's is +1.09% (t 2.6).
From 2020 they are +3.04% (t 4.7) and +2.61% (t 4.7).

## Results, 1 month

| Variant | IC (t) | Top fifth vs avg (t) | Net of 0.40% | Size exposure | Size-neutral (t) |
|---|---|---|---|---|---|
| v0 | +0.035 (3.1) | +0.36% (2.6) | -0.04% | -0.31 | +0.21% (1.5) |
| v1 | +0.048 (4.2) | +0.69% (4.8) | +0.29% | -0.38 | +0.28% (1.8) |
| v2 | +0.057 (6.1) | +1.02% (8.4) | +0.62% | -0.55 | +0.37% (2.7) |
| **v3** | +0.043 (5.6) | +0.58% (5.2) | +0.18% | **0.00** | **+0.58% (5.2)** |
| v4 | +0.047 (5.9) | +0.60% (5.1) | +0.20% | 0.00 | +0.60% (5.1) |

In 2014-2019, v3 and v4 tie on size-neutral: +0.62% (t 4.4) and +0.61% (t 4.1).
From 2023, v3 makes +0.69% (t 2.9).

## What each upgrade did

1. **Breadth (v1)** and the **sector-neutral, volatility-scaled target (v2)**
   raise every raw number. Most of the gain is more small-cap tilt: size
   exposure rises from -0.51 to -0.67. Raw numbers like v2's +3.9% a quarter
   overstate the edge.
2. **Size and beta neutralisation (v3)** removes the tilt completely. What is
   left is real cross-sectional skill, about +2.2% a quarter (t 5.4) for
   3 months and +0.6% a month (t 5.2) for 1 month, positive in every window
   tested. This is the first version of the 3-month model whose edge survives
   the size check: under v0 it was +0.44% with t 1.0. **Adopted (v3).**
3. **Pruning (v4).** It was judged on 2014-2019, before the period whose
   evidence suggested it.
   * Removing momentum from the 3-month model hurts (+1.09% vs +1.69%), so it
     is **rejected**.
   * Removing volatility from the 1-month model changes nothing (tie), so it is
     **not adopted**: a change with no measured benefit is not worth making.
4. **NSE delivery and futures data (v5)**: slightly worse; **not adopted**
   (section below).
5. **Decision layer**: see the next section.

## Survivorship: how much of the edge is real

The 183-stock list is today's liquid stocks. Some of them were small ten years
ago and are on the list *because* they rose. Neutralising size removes the
model's tilt toward small stocks, but not this effect.

As a check, the same v3 scores were tested only among stocks that were among
the 100 most traded **on that date**:

| v3, 3 months, top-100 by liquidity at the time | IC (t) | Top fifth vs avg (t) |
|---|---|---|
| All dates | +0.029 (1.7) | +1.46% (3.3) |
| 2014-2019 | +0.048 (2.4) | +1.38% (2.7) |
| 2020 onward | +0.016 (0.6) | +1.70% (2.3) |
| Top-60 only, all dates | +0.010 (0.6) | +0.65% (1.3) |

The edge shrinks by about a third, but holds among the 100 most liquid stocks
in both halves. Among the 60 largest it is not distinguishable from zero. In
short, the model adds value in large and mid caps, not in the mega caps.

## Decision layer (upgrade 5): backtest on v3 3-month scores

The basket is rebalanced every 20 trading days, with 0.20% cost per unit of
one-way turnover. Money not in the basket is in NIFTYBEES.

| Layer | CAGR | Volatility | Sharpe | Max DD |
|---|---|---|---|---|
| S0: top 15, equal weight | +33.3% | 21.6% | 1.44 | -42.3% |
| S1: + inverse-ATR weights, 25% name / 35% sector caps | +32.6% | 21.0% | 1.45 | -42.2% |
| S2: + entry timing (weakest last week from the top 30) | +26.4% | 20.7% | 1.24 | -44.3% |
| S3: + half exposure in narrow rallies | +26.1% | 20.6% | 1.23 | -44.3% |
| S4: S1 + the breadth rule only | +32.4% | 20.9% | 1.45 | -42.2% |
| **S1L: S1, among the 100 most traded stocks then** | **+20.2%** | 22.2% | 0.94 | -42.5% |
| Equal-weight universe (183) | +23.8% | 17.4% | 1.32 | -37.7% |
| Equal-weight top 100 then | +18.7% | 18.6% | 1.02 | -38.4% |
| NIFTYBEES | +12.6% | 14.8% | 0.88 | -36.3% |

What this shows:

* **Do not read +33% a year as expected.** The same rules restricted to stocks
  that were liquid at the time (S1L) make +20.2%, only about +1.5% a year over
  their own equal-weight yardstick. They have a lower Sharpe ratio, and the
  margin swings from -17% (2020) to +27% (2023). A 15-stock basket is noisy;
  the per-quarter statistics above are the stronger evidence.
* **Inverse-ATR sizing with caps (S1)** costs almost nothing in return and
  trims volatility slightly. **Adopted**, because it limits single-name and
  sector risk.
* **Entry timing (buying the pullback, S2)** costs about 6 points a year.
  **Rejected.** Strong 3-month names keep running, and waiting for a dip
  replaces them with weaker ones.
* **Breadth exposure scaling (S3/S4)** rarely triggers and changed little
  (S4 ≈ S1). It is kept as an option and **not adopted** as a rule.

The live `plan` command used **v3 + S1L** (top 15 among today's 100 most
traded stocks, inverse-ATR weights, 25% name and 35% sector caps). It now uses
a turnover-aware optimiser that does better after costs and tax: see
docs/ROBUSTNESS.md.

## NSE delivery and futures data (v5): tested, not adopted

* **Source.** The data comes from NSE's own end-of-day archives: the MTO
  delivery file and the F&O bhavcopy, in the legacy format up to July 2024 and
  UDiFF after. It covers 2016-2026 (2,693 sessions) and was downloaded on the
  server with `nse-collect`.
* **Coverage.** Delivery data covers 167 of the 183 stocks. Futures data
  covers the 130 that trade in F&O; the others get neutral values.
* **Features.**
  * Delivery: 20-day delivery %, its 60-day z-score and its trend.
  * Futures: 5-day change in open interest, signed OI-price build-up, and
    near-month basis.
  * Every feature is lagged one day, because the files appear after the close.

Same dates (2017 onward), size-neutral top fifth vs average:

| | 3 months | 1 month |
|---|---|---|
| v3 | +2.87% (t 5.9) | +0.72% (t 5.4) |
| v5 = v3 + NSE data | +2.59% (t 5.2) | +0.63% (t 4.8) |

v5 is slightly worse in every window. Each feature on its own, since 2017
(rank IC with the excess return, t corrected for overlapping horizons):

| Feature | IC, 1 month | IC, 3 months |
|---|---|---|
| deliv_pct_20 | +0.030 (t 1.9) | +0.041 (t 1.5) |
| deliv_z_60 | +0.008 (t 0.9) | +0.005 (t 0.4) |
| deliv_trend | +0.010 (t 1.1) | +0.007 (t 0.5) |
| oi_chg_5 | +0.008 (t 0.9) | +0.008 (t 0.5) |
| oi_price_5 | +0.003 (t 0.3) | +0.001 (t 0.1) |
| basis | +0.007 (t 0.6) | +0.011 (t 0.6) |

None is significant. High delivery % leans the right way, but adds nothing
that the price and volume features do not already carry. The collector and
features stay in the code (`nse-collect`, `nsedata.py`) for re-testing as
more history accumulates.

## What could not be done with free data

* **Point-in-time NIFTY 200 membership.** NSE does not publish historical
  index constituents in a free, machine-readable form. As the nearest
  substitute, liquidity ranking at each date (top 100 by 63-day traded value)
  is used. It removes much of the survivorship but cannot add back stocks
  that were delisted.
* **Point-in-time earnings dates and results.** These are not free in
  historical form. The earlier earnings-date audit used Yahoo's recent
  calendar only.
* **Sectors** for the 109 stocks outside the original 74 were assigned by hand
  from current classifications (`universes.py`).

Research output, not investment advice. No orders are ever placed.
