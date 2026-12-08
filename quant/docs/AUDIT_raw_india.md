# Model audit (india): results

## Baselines

| Horizon | Model | Rank IC (t) | Top fifth vs index, after cost (t) | Top fifth vs average stock (t) |
|---|---|---|---|---|
| 1 week | GBDT (current) | +0.034 (7.0) | -0.08% (-1.9) | +0.17% (5.3) |
| 1 week | Ridge / logistic | +0.027 (5.5) | -0.15% (-3.6) | +0.10% (3.2) |
| 1 week | 50/50 blend | +0.034 (6.8) | -0.10% (-2.4) | +0.15% (4.9) |
| 1 month | GBDT (current) | +0.042 (3.7) | +0.70% (3.8) | +0.43% (2.9) |
| 1 month | Ridge / logistic | +0.035 (3.1) | +0.63% (3.9) | +0.36% (2.6) |
| 1 month | 50/50 blend | +0.044 (3.9) | +0.72% (4.1) | +0.45% (3.0) |
| 3 months | GBDT (current) | +0.051 (2.9) | +3.00% (5.8) | +1.31% (3.1) |
| 3 months | Ridge / logistic | +0.069 (3.1) | +3.60% (6.2) | +1.90% (3.9) |
| 3 months | 50/50 blend | +0.066 (3.2) | +3.33% (6.4) | +1.64% (3.7) |
| 3 months | GBDT, max depth 3 | +0.057 (3.1) | +2.94% (5.4) | +1.25% (2.8) |
| 1 year | GBDT (current) | +0.112 (4.2) | +19.70% (4.7) | +10.44% (4.6) |
| 1 year | Ridge / logistic | +0.147 (4.0) | +18.42% (5.1) | +9.15% (4.2) |
| 1 year | 50/50 blend | +0.141 (4.2) | +19.93% (5.2) | +10.67% (5.0) |
| 1 year | GBDT, max depth 3 | +0.117 (3.7) | +20.57% (4.8) | +11.30% (4.6) |

* 1 week: GBDT IC +0.034, Ridge +0.027, blend +0.034; best: GBDT (current).
* 1 month: GBDT IC +0.042, Ridge +0.035, blend +0.044; best: 50/50 blend.
* 3 months: GBDT IC +0.051, Ridge +0.069, blend +0.066; best: Ridge / logistic.
* 1 year: GBDT IC +0.112, Ridge +0.147, blend +0.141; best: Ridge / logistic.

## Purged vs unpurged

| Horizon | Rank IC, purged (current) | Rank IC, no purge | Change | Top fifth vs average, purged | No purge |
|---|---|---|---|---|---|
| 1 month | +0.042 | +0.054 | +27% | +0.43% | +0.53% |
| 1 year | +0.112 | +0.178 | +59% | +10.44% | +12.56% |

## Regimes

| Horizon | Period | Dates | Rank IC | BUY band vs index | BUY band vs average stock |
|---|---|---|---|---|---|
| 1 month | Bull | 325 | +0.027 | +1.12% | +0.37% |
| 1 month | Sideways | 212 | +0.051 | +1.56% | +0.89% |
| 1 month | Drawdown | 97 | +0.063 | +2.10% | +1.42% |
| 1 month | 2020 crash (Feb-Jun 2020) | 18 | +0.073 | +1.20% | +0.52% |
| 1 month | 2022 chop (2022) | 49 | +0.027 | +1.00% | +0.37% |
| 1 month | 2023-24 rally (Apr 2023-Sep 2024) | 73 | +0.011 | +1.50% | +0.23% |
| 3 months | Bull | 325 | +0.052 | +4.47% | +1.95% |
| 3 months | Sideways | 210 | +0.029 | +2.44% | +0.97% |
| 3 months | Drawdown | 90 | +0.079 | +4.78% | +2.35% |
| 3 months | 2020 crash (Feb-Jun 2020) | 18 | +0.070 | +5.81% | +3.07% |
| 3 months | 2022 chop (2022) | 49 | +0.077 | +7.25% | +5.72% |
| 3 months | 2023-24 rally (Apr 2023-Sep 2024) | 73 | +0.055 | +6.78% | +3.25% |
| 1 year | Bull | 267 | +0.105 | +18.74% | +10.52% |
| 1 year | Sideways | 153 | +0.091 | +16.70% | +9.34% |
| 1 year | Drawdown | 69 | +0.038 | +26.36% | +9.60% |
| 1 year | 2020 crash (Feb-Jun 2020) | 18 | +0.036 | +54.22% | +22.40% |
| 1 year | 2022 chop (2022) | 49 | +0.206 | +25.14% | +16.08% |
| 1 year | 2023-24 rally (Apr 2023-Sep 2024) | 73 | +0.145 | +30.61% | +19.43% |
| 1 week | Bull | 1620 | +0.027 | +0.30% | +0.13% |
| 1 week | Sideways | 1062 | +0.024 | +0.26% | +0.13% |
| 1 week | Drawdown | 501 | +0.069 | +0.64% | +0.46% |
| 1 week | 2020 crash (Feb-Jun 2020) | 89 | +0.032 | +0.53% | +0.31% |
| 1 week | 2022 chop (2022) | 248 | +0.018 | +0.21% | +0.07% |
| 1 week | 2023-24 rally (Apr 2023-Sep 2024) | 367 | +0.045 | +0.29% | -0.11% |

## Cost stress

| Horizon | Calls tested | Gross vs index | Net at 0.15% | Net at 0.25% | Net at 0.35% | Net at 0.50% | Gross vs average stock |
|---|---|---|---|---|---|---|---|
| Next day | 9,908 BUY-band | +0.11% | -0.04% (t -0.9) | -0.14% (t -3.1) | -0.24% (t -5.3) | -0.39% (t -8.7) | +0.08% |
| 1 week | 19,132 BUY-band | +0.35% | +0.20% (t 2.3) | +0.10% (t 1.1) | +0.00% (t 0.0) | -0.15% (t -1.7) | +0.19% |
| 1 month | 8,521 BUY-band | +1.40% | +1.25% (t 5.6) | +1.15% (t 5.1) | +1.05% (t 4.7) | +0.90% (t 4.0) | +0.69% |
| 3 months | 6,202 BUY-band | +3.85% | +3.70% (t 5.5) | +3.60% (t 5.4) | +3.50% (t 5.2) | +3.35% (t 5.0) | +1.68% |
| 1 year | 5,474 BUY-band | +19.17% | +19.02% (t 4.2) | +18.92% (t 4.2) | +18.82% (t 4.2) | +18.67% (t 4.2) | +10.02% |

| Horizon | Calls tested | Gross vs index | Net at 0.08% | Net at 0.10% | Net at 0.15% | AVOID calls vs index (no cost to avoid) |
|---|---|---|---|---|---|---|
| Next session (open to close) | 40,091 BUY-band | +0.087% | +0.01% (t 0.5) | -0.01% (t -0.9) | -0.06% (t -4.4) | -0.091% (t -6.0) |
| Rest of today (from the latest hourly bar) | 63,857 BUY-band | +0.002% | -0.08% (t -6.6) | -0.10% (t -8.3) | -0.15% (t -12.5) | -0.042% (t -4.5) |

## Next-open entry

| Horizon | Selection alpha, close entry | Selection alpha, next-open entry | Retained | BUY band vs NIFTY, close entry | BUY band vs NIFTY, next-open entry |
|---|---|---|---|---|---|
| Next day | +0.041% (t 4.2) | +0.023% (t 2.5) | 56% | +0.10% | +0.01% |
| 1 week | +0.153% (t 4.8) | +0.133% (t 4.3) | 87% | +0.36% | +0.29% |
| 1 month | +0.447% (t 2.9) | +0.438% (t 2.8) | 98% | +1.46% | +1.42% |
| 3 months | +1.383% (t 3.2) | +1.375% (t 3.2) | 99% | +4.11% | +4.08% |
| 1 year | +8.824% (t 4.2) | +8.813% (t 4.2) | 100% | +20.37% | +20.28% |

## Sector concentration

| Horizon | Dates with 3+ BUY calls | Dates where one sector > 35% of calls | Average largest sector share | Most frequent sectors among BUY calls |
|---|---|---|---|---|
| 1 month | 480 | 22% | 30% | Financials 17%, ConsDisc 17%, Staples 14% |
| 3 months | 557 | 31% | 32% | Financials 19%, ConsDisc 16%, Staples 16% |
| 1 year | 540 | 15% | 29% | Staples 19%, Financials 17%, ConsDisc 14% |

Today's BUY calls by sector:

* 1 month (2 calls): ConsDisc 50%, Materials 50%
* 1 year (26 calls): Financials 31%, Materials 19%, Industrials 15%, ConsDisc 12%, Tech 12%, Energy 4%, Staples 4%, Health 4%
* 3 months (4 calls): Materials 25%, Tech 25%, Industrials 25%, ConsDisc 25%

## Calibration

| Horizon | Normal odds | Calls at P(beat) 57-63% | They beat the index | Brier skill vs normal odds | Largest calibration gap (deciles) |
|---|---|---|---|---|---|
| Rest of today (from the latest hourly bar) | 47% | 338 | 51% | +0.0041 | 6.4% |
| Next session (open to close) | 48% | 1,031 | 54% | +0.0012 | 1.7% |
| Next day | 48% | 314 | 49% | -0.0001 | 0.6% |
| 1 week | 50% | 29 | 72% | +0.0001 | 2.5% |
| 1 month | 51% | 689 | 55% | -0.0001 | 3.4% |
| 3 months | 53% | 3,999 | 58% | -0.0017 | 11.9% |
| 1 year | 55% | 4,466 | 53% | +0.0027 | 10.9% |

## Corporate actions and data

* One-day moves beyond ±25% left in the cleaned closes: 20: HINDALCO.NS 2008-10-29 +32%, JSWSTEEL.NS 2008-10-31 +34%, TVSMOTOR.NS 2009-04-23 +28%, HAVELLS.NS 2009-05-06 +36%, BHARTIARTL.NS 2009-05-18 +25%, DLF.NS 2009-05-18 +25%, TECHM.NS 2009-06-09 +26%, DLF.NS 2014-10-14 -29%.
* Bars filled for holidays or repaired: 100.
* Opens outside the day's high-low range (or zero), masked in open-based labels: 0.
* Benchmark ETF NIFTYBEES.NS: 1 zero opens and 147 sessions with an open-to-close move beyond 5% (the index itself had a handful): its opens are not used.

## Earnings dates

Results dates from Yahoo: 5,190 results dates for 74 stocks.

| Horizon | Calls | Issued within 3 sessions before results | Beat index (near / other) | Average vs index (near / other) | High-confidence near results: calls, beat index |
|---|---|---|---|---|---|
| 1 month | 8,521 | 6% | 53% / 54% | +1.45% / +1.30% | 11, 45% |
| 3 months | 6,202 | 6% | 58% / 58% | +4.27% / +4.13% | 14, 50% |
| 1 year | 5,474 | 6% | 57% / 62% | +16.51% / +19.28% | 125, 58% |

## Grouped permutation importance (drop in rank IC, 2020-07 onward)

| Feature group | Next day | 1 week | 1 month | 3 months | 1 year |
|---|---|---|---|---|---|
| Out-of-sample rank IC, all features | +0.031 | +0.017 | +0.020 | +0.029 | +0.060 |
| Momentum and trend | +0.001 | +0.006 | +0.003 | -0.013 | +0.021 |
| Recent moves (reversal) | +0.023 | +0.008 | +0.009 | -0.001 | +0.001 |
| Volatility and risk | +0.008 | -0.004 | -0.007 | +0.015 | -0.024 |
| Liquidity and size | +0.000 | -0.001 | +0.008 | +0.025 | +0.072 |
| Today's bar | +0.003 | +0.005 | -0.001 | -0.000 | -0.001 |
| Market backdrop | +0.010 | +0.004 | -0.001 | +0.012 | +0.010 |

