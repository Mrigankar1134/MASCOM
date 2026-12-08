# Results

Run on 2026-12-07 with free Yahoo and FRED data. Every number below is
**out of sample**: at each month end the model used only data available that
day, was trained on rows whose labels had closed (purged, plus a 5-day
embargo), and paid trading costs. Rerun with
`python -m quantmodel ablation --universe <name>`.

> **Read this first.** Every universe is *today's* index members, so the
> backtests carry survivorship bias: companies that crashed out of the index
> are missing. The bias is largest in India, where NIFTY membership churns
> heavily. Treat the returns as optimistic, and judge the model mainly on the
> information coefficient (IC) and its t-statistic, which are less inflated.

## How to read the tables

* **IC**: the monthly rank correlation between forecast and realised
  next-month return. 0.02-0.05 with a t-stat above 2 is a useful signal in
  practice. Above 0.10 usually means a bug.
* **blend / ml / book**: which score picks the stocks. `ml` is the
  gradient-boosted model, `book` the fixed rules from the Livewire guide, and
  `blend` an equal mix of the two (the default).
* **risk overlay**: the volatility target plus the regime dial. **Fully
  invested** switches both off.
* **equal_weight**: every stock in the universe, rebalanced monthly. It is the
  fairest yardstick, because it shares the survivorship bias.

## India

NSE large caps (74 names), benchmark NIFTY BeES (NIFTY 50 ETF, dividends
included), 20 bps costs, February 2010 to December 2026.

| | CAGR | Vol | Sharpe | Max DD | Exposure | IC | IC t | After-tax CAGR |
|---|---|---|---|---|---|---|---|---|
| blend / risk overlay | 15.5% | 12.9% | 1.18 | −32.3% | 86% | 0.029 | 1.97 | 12.2% |
| blend / fully invested | 19.9% | 15.0% | 1.29 | −32.3% | 100% | 0.029 | 1.97 | 15.7% |
| **ml / risk overlay** | 20.5% | 13.4% | **1.46** | −33.9% | 83% | **0.040** | **3.94** | 16.2% |
| **ml / fully invested** | **28.3%** | 16.7% | **1.58** | −38.1% | 100% | 0.040 | 3.94 | **22.3%** |
| book / risk overlay | 13.0% | 12.4% | 1.05 | −29.4% | 86% | −0.003 | −0.17 | 10.2% |
| book / fully invested | 17.1% | 14.4% | 1.17 | −27.8% | 100% | −0.003 | −0.17 | 13.5% |
| equal weight | 20.5% | 16.3% | 1.23 | −37.2% | | | | 16.2% |
| NIFTY 50 ETF | 11.4% | 16.7% | 0.73 | −36.3% | | | | 10.4% (held, LTCG) |

After-tax figures assume monthly-rebalanced portfolios pay 20% short-term
gains tax each financial year, with losses carried forward. The ETF is held
and pays 12.5% long-term gains tax once, at the end. See
[INDIA.md](INDIA.md#taxes-the-biggest-indian-specific-cost).

**What it shows**

* **The ML forecast has a real, statistically significant edge in India**:
  IC 0.040 with a t-stat of 3.9 over 202 months. It is the only signal in
  this project with a t-stat above 2. The fixed book rules have none
  (IC −0.003).
* **The edge is fading.** ML IC by sub-period:

  | Period | Mean IC | t-stat | Months |
  |---|---|---|---|
  | 2010-2014 | 0.054 | 2.41 | 59 |
  | 2015-2019 | 0.051 | 2.93 | 60 |
  | 2020-2026 | 0.021 | 1.54 | 82 |

  Two explanations fit, and neither can be ruled out with this data:
  * The market may have become more efficient as domestic flows and
    systematic funds grew.
  * Survivorship bias inflates the early years most. A 2010 universe made of
    today's members is full of future winners, and momentum-style signals
    profit from knowing which past winners survived.

  **Expect the recent figure, about 0.02, not the full-period 0.04.**
* **The ML score beats equal weight once risk is counted.** Fully invested,
  the ML model returned 28.3% against equal weight's 20.5%, with a Sharpe of
  1.58 against 1.23. With the overlay it matched equal weight's return
  (20.5%) at lower volatility.
* **After tax the gap to the ETF narrows but stays large.** Monthly turnover
  turns every gain into a short-term gain: 28.3% becomes about 22.3%. That
  is still about twice the ETF's 10.4%. Most of the gap over the ETF is
  survivorship bias plus the equal-weight effect: equal weight alone returned
  16.2% after tax.
* **The risk overlay did not cut India's worst drawdown.** Max drawdown was
  −33.9% with the overlay against −38.1% without. The March 2020 crash was
  faster than a month-end regime check can react to. It did lower volatility
  (13.4% against 16.7%). In India it cost more return than it saved.

## United States

70 large caps, benchmark SPY, 10 bps costs, February 2010 to December 2026.

| | CAGR | Vol | Sharpe | Max DD | Exposure | IC | IC t |
|---|---|---|---|---|---|---|---|
| blend / risk overlay | 12.9% | 12.6% | 1.03 | −21.2% | 88% | 0.002 | 0.17 |
| blend / fully invested | 16.1% | 16.2% | 1.00 | −30.1% | 100% | 0.002 | 0.17 |
| ml / risk overlay | 16.3% | 13.7% | 1.17 | −19.9% | 83% | 0.021 | 1.90 |
| ml / fully invested | 21.1% | 19.4% | 1.09 | −33.2% | 100% | 0.021 | 1.90 |
| book / risk overlay | 10.7% | 11.8% | 0.92 | −22.6% | 90% | −0.025 | −1.33 |
| book / fully invested | 12.6% | 14.5% | 0.89 | −32.4% | 100% | −0.025 | −1.33 |
| equal weight | 18.5% | 16.4% | 1.11 | −32.5% | | | |
| SPY | 14.0% | 17.1% | 0.85 | −33.7% | | | |

* The stock-selection signal is weak. ML IC was 0.021 (t 1.9, just short of
  significance). The book rules were negative: their low-volatility and
  anti-beta tilts lost to US mega-cap growth in this period. The blend
  cancels out to about zero, and the forecast quintiles are flat.
* **The risk overlay is what works in the US.** It cut the worst drawdown
  from about −33% to −20% for the ML model, at a cost in return (part of
  which is because cash earns 0% in the simulation).

## Australia (ASX)

51 large and mid caps, benchmark STW, 10 bps costs, February 2010 to December 2026.

| | CAGR | Vol | Sharpe | Max DD | Exposure | IC | IC t |
|---|---|---|---|---|---|---|---|
| blend / risk overlay | 10.3% | 12.1% | 0.87 | −29.7% | 90% | 0.016 | 1.10 |
| blend / fully invested | 13.3% | 13.7% | 0.98 | −29.7% | 100% | 0.016 | 1.10 |
| ml / risk overlay | 11.4% | 13.4% | 0.87 | −29.5% | 87% | 0.017 | 1.37 |
| ml / fully invested | 15.6% | 16.1% | 0.98 | −31.3% | 100% | 0.017 | 1.37 |
| book / risk overlay | 9.0% | 11.9% | 0.78 | −34.8% | 90% | 0.010 | 0.57 |
| book / fully invested | 11.6% | 13.2% | 0.89 | −34.8% | 100% | 0.010 | 0.57 |
| equal weight | 16.2% | 15.3% | 1.06 | −38.5% | | | |
| STW | 7.6% | 14.6% | 0.57 | −34.3% | | | |

* No signal is significant. The pooled quintiles are slightly inverted, with
  the lowest-ranked names returning the most. That is likely lottery-like
  rallies in high-volatility resource stocks the model ranks low.
* Every variant beats the index on Sharpe but trails equal weight. The edge
  over STW comes from diversification and survivorship, not stock selection.

## Simulated market (pipeline check)

A synthetic market with a planted, persistent momentum signal, used to check
that the pipeline finds a signal that is there and none that is not:

| | CAGR | Sharpe | IC | IC t |
|---|---|---|---|---|
| book / fully invested | 12.6% | 0.70 | 0.057 | 3.27 |
| blend / fully invested | 8.6% | 0.51 | 0.040 | 2.23 |
| ml / fully invested | 7.7% | 0.46 | 0.011 | 0.62 |
| equal weight | 7.0% | 0.46 | | |

The book score finds the planted momentum because it encodes momentum
directly. ML needs more data to learn it from scratch. On pure noise the ML IC
stays near zero (`test_no_edge_on_pure_noise`), so the India result is not an
artefact of the pipeline.

## What to conclude

1. **Use the ML score, not the blend, for Indian stocks.** It is the only
   signal with a significant out-of-sample edge. Run it with
   `--ml-weight 1.0`. The default stays at 0.5 because choosing it from these
   same backtests would be fitting to the test period. That is your call.
2. **Size expectations to the recent past**: an IC of about 0.02, which is a
   small edge per stock-month. The 80% forecast bands in every report (roughly
   ±7% a month) are the honest picture.
3. **Mind the tax in India.** At 20% short-term gains tax, a monthly
   strategy has to beat an ETF by a wide margin before tax just to keep pace
   after tax. A slower rebalance is the obvious next improvement.
4. **The fundamental layer is unvalidated.** Yahoo has no point-in-time
   history, so the quality, value and growth weights in the live ranking are
   priors from the literature, not tested numbers.

## Technical analysis (NSE workbook)

Every pattern and indicator rule in the NSE NCFM *Technical Analysis Module*
that could be coded was tested on the Indian universe. The protocol was fixed
in advance and the 2023-26 hold-out stayed sealed until the decisions were
made. Full results are in [TA_RESULTS.md](TA_RESULTS.md).

- Of 27 testable event claims, one (Money Flow Index divergence) held up, and
  it is too small to trade after costs. One (climax volume stops a move) was
  contradicted in both samples.
- Adding 12 TA features to the model did not improve it (paired IC gain
  −0.003, t −0.46, 2010-22), so the model's features are unchanged.
- The `analyze` report keeps a technical checklist for describing a chart and
  sizing a trade (stop, 2% risk, reward/risk). Each signal it lists carries
  the tested verdict.

## Market regime today

Snapshot from `python -m quantmodel regime --universe <name>` on 2026-12-07.

| Market | State | Exposure multiplier | Notes |
|---|---|---|---|
| India | risk-on | 1.0 | India VIX 15.1 (1.11x its one-year median); rupee 3% weaker against the dollar over 3 months, under the 4% stress line; large caps leading mid caps; metals vs equity at the 16th percentile |
| US | risk-off | 0.5 | See `regime` output for the triggers |
| ASX | risk-on | 1.0 | |

The regime dial only scales exposure (floor 40%); it never picks stocks.

## Rankings today

### India (NSE, as of 2026-12-04)

| Ticker | Sector | Final | Price | P(up) | q10 / q50 / q90 (21d) | Yield | Flags | Weight |
|---|---|---|---|---|---|---|---|---|
| JSWSTEEL.NS | Materials | 0.73 | 0.86 | 50.4% | -7.1% / 0.4% / 7.2% | 0.5% |  | 8.6% |
| HEROMOTOCO.NS | ConsDisc | 0.71 | 0.64 | 47.8% | -8.6% / -0.4% / 8.8% | 3.4% |  | 7.8% |
| VEDL.NS | Materials | 0.70 | 0.63 | 61.1% | -8.4% / 1.8% / 11.1% | 6.7% |  | 5.8% |
| PIDILITIND.NS | Materials | 0.69 | 0.78 | 42.9% | -6.9% / -0.6% / 8.1% | 0.7% |  | 9.0% |
| ONGC.NS | Energy | 0.67 | 0.68 | 52.8% | -7.8% / -0.1% / 8.1% | 6.9% |  | 9.0% |
| COALINDIA.NS | Energy | 0.67 | 0.66 | 45.9% | -7.1% / -0.2% / 5.6% | 6.8% |  | 9.0% |
| ULTRACEMCO.NS | Materials | 0.67 | 0.77 | 49.6% | -5.7% / -0.2% / 7.0% | 2.0% |  | 0.0% |
| BHARTIARTL.NS | Comms | 0.62 | 0.62 | 44.2% | -6.6% / -0.6% / 6.3% | 1.2% |  | 9.9% |
| TITAN.NS | ConsDisc | 0.61 | 0.78 | 46.0% | -8.0% / -0.5% / 7.8% | 0.3% |  | 8.7% |
| BRITANNIA.NS | Staples | 0.61 | 0.61 | 46.3% | -6.4% / -0.3% / 6.9% | 1.8% |  | 9.9% |
| GRASIM.NS | Materials | 0.61 | 0.91 | 48.8% | -6.4% / -0.4% / 7.2% | 0.3% |  | 0.0% |
| TECHM.NS | Tech | 0.61 | 0.50 | 47.3% | -11.8% / -0.7% / 9.8% | 2.8% |  | 7.1% |

### US large caps

| Ticker | Sector | Final | Price | P(up) | q10 / q50 / q90 (21d) | Yield | Flags | Weight |
|---|---|---|---|---|---|---|---|---|
| VZ | Comms | 0.71 | 0.83 | 53.0% | -7.2% / 0.7% / 11.8% | 5.8% |  | 8.8% |
| COP | Energy | 0.70 | 0.81 | 54.2% | -7.5% / 1.0% / 10.9% | 2.5% |  | 7.5% |
| AAPL | Tech | 0.69 | 0.76 | 45.4% | -7.4% / -0.8% / 8.6% | 0.3% |  | 9.5% |
| BAC | Financials | 0.67 | 0.71 | 61.8% | -5.2% / 0.8% / 6.9% | 2.6% |  | 10.5% |
| NEM | Materials | 0.66 | 0.54 | 48.9% | -8.2% / 0.8% / 11.3% | 0.9% |  | 4.8% |
| AMGN | Health | 0.65 | 0.74 | 50.3% | -7.4% / -0.3% / 8.0% | 2.1% |  | 8.0% |
| GS | Financials | 0.63 | 0.64 | 58.9% | -6.2% / 1.1% / 9.6% | 2.4% |  | 7.0% |
| ABBV | Health | 0.62 | 0.73 | 51.4% | -8.8% / -0.6% / 7.8% | 2.4% |  | 9.4% |
| CVX | Energy | 0.61 | 0.74 | 48.2% | -7.9% / -0.4% / 7.9% | 3.4% |  | 9.5% |
| JPM | Financials | 0.61 | 0.69 | 44.8% | -5.9% / -0.1% / 5.7% | 2.0% |  | 10.3% |
| MRK | Health | 0.60 | 0.70 | 49.1% | -7.7% / 0.1% / 8.6% | 2.4% |  | 8.1% |
| UNH | Health | 0.60 | 0.71 | 49.5% | -9.2% / -0.5% / 9.3% | 2.5% |  | 0.0% |

### ASX

| Ticker | Sector | Final | Price | P(up) | q10 / q50 / q90 (21d) | Yield | Flags | Weight |
|---|---|---|---|---|---|---|---|---|
| MQG.AX | Financials | 0.69 | 0.84 | 54.3% | -6.9% / 0.7% / 6.6% | 3.1% |  | 9.6% |
| MIN.AX | Materials | 0.67 | 0.61 | 60.6% | -10.0% / 1.5% / 15.0% | 2.0% |  | 4.9% |
| BHP.AX | Materials | 0.66 | 0.62 | 53.8% | -9.0% / 0.1% / 7.3% | 4.2% |  | 7.1% |
| STO.AX | Energy | 0.65 | 0.84 | 61.7% | -8.9% / 1.5% / 10.8% | 3.0% |  | 7.3% |
| WDS.AX | Energy | 0.64 | 0.81 | 62.5% | -9.1% / 1.7% / 10.8% | 4.8% |  | 7.3% |
| WOW.AX | Staples | 0.63 | 0.75 | 56.5% | -7.6% / 0.9% / 8.1% | 2.3% |  | 9.9% |
| WBC.AX | Financials | 0.63 | 0.75 | 53.2% | -6.1% / 0.5% / 6.1% | 4.2% |  | 10.7% |
| SUN.AX | Financials | 0.62 | 0.71 | 53.0% | -7.2% / 0.1% / 7.6% | 3.7% |  | 9.0% |
| COL.AX | Staples | 0.61 | 0.72 | 53.3% | -6.5% / 0.2% / 7.2% | 3.5% |  | 10.0% |
| TLS.AX | Comms | 0.61 | 0.65 | 48.6% | -5.5% / -0.1% / 5.7% | 4.0% |  | 12.0% |
| ALL.AX | ConsDisc | 0.60 | 0.62 | 46.2% | -9.7% / -0.6% / 7.6% | 1.5% |  | 8.3% |
| ANZ.AX | Financials | 0.60 | 0.64 | 45.6% | -7.3% / -0.5% / 5.4% | 4.1% |  | 0.0% |

### The guide's own picks (`book` universe)

| Ticker | Sector | Final | Price | P(up) | q10 / q50 / q90 (21d) | Yield | Flags | Weight |
|---|---|---|---|---|---|---|---|---|
| WBC.AX | Financials | 0.74 | 0.88 | 49.3% | -6.7% / 0.6% / 6.9% | 4.2% |  | 10.5% |
| BHP.AX | Materials | 0.71 | 0.70 | 47.3% | -11.0% / -1.2% / 9.3% | 4.2% |  | 7.0% |
| CBA.AX | Financials | 0.67 | 0.82 | 60.1% | -6.4% / 1.1% / 9.1% | 2.9% |  | 9.4% |
| WDS.AX | Energy | 0.65 | 0.77 | 46.9% | -9.6% / -0.3% / 10.5% | 4.8% |  | 7.1% |
| SSE.L | Utilities | 0.58 | 0.72 | 41.5% | -8.5% / -1.2% / 8.3% | 2.5% |  | 8.6% |
| 0700.HK | Comms | 0.57 | 0.45 | 44.7% | -11.2% / -1.8% / 8.4% | 1.6% |  | 6.4% |
| TLS.AX | Comms | 0.56 | 0.55 | 33.3% | -8.9% / -2.2% / 6.2% | 4.0% |  | 12.0% |
| BBN.AX | ConsDisc | 0.56 | 0.45 | 38.0% | -15.6% / 1.0% / 20.2% | 7.1% |  | 3.9% |
| CNI.AX | Financials | 0.54 | 0.62 | 54.6% | -9.4% / 1.8% / 13.9% | 9.1% | dividend-trap | 0.0% |
| WES.AX | ConsDisc | 0.54 | 0.62 | 47.1% | -8.0% / 0.4% / 8.1% | 2.9% |  | 10.2% |
| CNU.AX | Comms | 0.51 | 0.47 | 36.4% | -9.3% / -0.7% / 6.0% | 6.2% |  | 11.3% |
| CSL.AX | Health | 0.51 | 0.68 | 56.6% | -10.3% / 0.2% / 12.4% | 2.0% |  | 5.8% |
| 3606.HK | ConsDisc | 0.49 | 0.33 | 35.1% | -8.1% / -1.8% / 6.9% | 5.0% |  | 7.8% |
| DVP.AX | Materials | 0.48 | 0.50 | 53.9% | -14.8% / -0.1% / 35.5% | 0.0% |  | 0.0% |
| PLS.AX | Materials | 0.48 | 0.23 | 61.9% | -14.0% / 1.4% / 9.7% | 1.9% |  | 0.0% |
| CSC.AX | Materials | 0.45 | 0.25 | 50.9% | -13.5% / -1.4% / 12.0% | 0.0% |  | 0.0% |
| AIA.AX | Industrials | 0.45 | 0.55 | 43.8% | -6.5% / -0.9% / 5.5% | 1.6% |  | 0.0% |
| DRO.AX | Industrials | 0.40 | 0.35 | 51.7% | -19.3% / 0.0% / 31.6% | 0.0% |  | 0.0% |
| IMD.AX | Industrials | 0.38 | 0.20 | 40.3% | -9.8% / -1.8% / 4.2% | 1.0% |  | 0.0% |
| BEPC | Utilities | 0.27 | 0.35 | 40.3% | -10.1% / -1.7% / 10.7% | 4.5% | concept-stock | 0.0% |

Notes:

- A weight of 0.0% means the name ranked but the portfolio caps (12 names, 30% per sector) left it out.
- CNI.AX is flagged as a dividend trap (payout 163% of earnings) even though the guide recommends it; BEPC is flagged as a concept stock. Both flags come from rules in the guide itself.
- NESTLEIND.NS has no fundamentals on Yahoo, so it ranks on price alone.
- These are forecasts of *relative* 21-day return with wide bands. They are not advice.
