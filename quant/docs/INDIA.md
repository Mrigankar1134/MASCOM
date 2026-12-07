# The model in the Indian market

`--universe india` runs the whole pipeline on NSE large caps. The model works
the same way as in the US and Australia. What changes for India is the data,
the costs, the taxes, the regime signals and the weight given to quality. This
page covers each of them. The backtest results and today's ranking are in
[RESULTS.md](RESULTS.md#india).

```bash
python -m quantmodel ablation --universe india      # walk-forward backtest, every variant
python -m quantmodel rank --universe india          # today's ranking with fundamentals
python -m quantmodel analyze RELIANCE.NS --universe india
python -m quantmodel regime --market india
```

Any NSE stock can be analysed against the universe: use the Yahoo symbol,
which is the NSE symbol plus `.NS` (for example `TATAELXSI.NS`). Use `.BO`
for BSE.

## Universe and benchmark

* **74 stocks**: the NIFTY 50 (members as published in late 2025) plus liquid
  NIFTY Next 50 names (`quantmodel/universes.py`, `_INDIA`). Refresh the list
  from niftyindices.com after each semi-annual reconstitution.
* **Benchmark: Nippon India NIFTY BeES (`NIFTYBEES.NS`)**, an investable NIFTY 50
  ETF. Its adjusted price includes dividends. The `^NSEI` index does not, so
  it understates the market by about 0.9% a year (NIFTY BeES returned 10.7% a
  year from 2010 against 9.9% for `^NSEI`). Using `^NSEI` would flatter the
  strategy.
* **Sector cap matters more here.** Financials are well over a third of the
  NIFTY 50, and the 30% sector cap binds often. That is deliberate: the guide
  asks for diversification (p8), and a bank-heavy book is a single bet on
  credit growth.

## Data repairs (`data.clean_prices`)

Yahoo adjusts Indian prices for splits and bonuses but often not for demergers,
and has occasional bad ticks. Left in, these show up as crashes that never
happened and corrupt the momentum, drawdown and volatility features. Checking
the 74-stock universe since 2006 found these, and nothing else above the thresholds:

| Ticker | Date | Move in raw data | What it was |
|---|---|---|---|
| NIFTYBEES.NS | 2019-12-19 | −90%, then +897% | Bad tick around the unit split |
| TMPV.NS | 2025-10-14 | −40% | Tata Motors demerger (commercial vehicles) |
| VEDL.NS | 2026-04-30 | −65% | Vedanta demerger |
| ADANIENT.NS | 2015-06-03 | −39% | Adani Enterprises scheme of arrangement |
| BAJAJ-AUTO.NS, BAJAJFINSV.NS | 2008-03 to 2008-05 | −42%; −64% then −93% | Bajaj Auto's three-way demerger (Bajaj Auto, Bajaj Finserv, Bajaj Holdings) |
| DABUR.NS, LT.NS | 2006-07 | −53%, −51%, reversed | Bad ticks |
| NESTLEIND.NS | 2010-01-08 | −76% | Not reversed and not a real crash; cause unconfirmed |

Two rules are applied, and every repair is printed and recorded in the
backtest caveats:

1. **Bad ticks.** A jump of more than 30% that reverses within three days is
   removed.
2. **Demergers.** A one-day fall of more than 35% that does not reverse is
   treated as a demerger. The earlier history is scaled down, which is the
   standard adjustment and equivalent to reinvesting the spun-off shares.

The 35% threshold is above the worst genuine one-day falls in the universe:
Adani Enterprises fell 28% on 2023-02-01 after the Hindenburg report, and that
fall is kept.

## Costs (`cost_bps = 20`)

For a delivery (non-intraday) trade at a discount broker:

| Charge | Rate |
|---|---|
| Securities Transaction Tax | 0.1% on buy and on sell |
| Stamp duty | 0.015% on buy |
| NSE transaction charge, SEBI fee, GST on charges | about 0.004% |
| Brokerage | zero at most discount brokers for delivery |
| Spread and market impact, large caps | about 5-10 bps |

This works out to about 11 bps per unit of one-way turnover in statutory
charges plus the spread. The model charges **20 bps**, double the 10 bps used
for the US and ASX. Override it with `--cost-bps`.

## Taxes: the biggest Indian-specific cost

Rates after the July 2024 Budget, which Budget 2026 left in place:

* **Short-term capital gains** (held 12 months or less): **20%**.
* **Long-term capital gains** (held more than 12 months): **12.5%** above
  ₹1.25 lakh a year.

The model rebalances monthly with high turnover, so almost every gain is
short-term. A buy-and-hold NIFTY ETF pays 12.5% once, at the end. The
backtest report therefore has an **"Indian tax drag"** table
(`metrics.india_after_tax`) that compares:

* the strategy, with each financial year's (April-March) net gain taxed at
  20% and losses carried forward;
* the NIFTY ETF, held and taxed at 12.5% on sale.

The model has to beat the ETF **after tax**, not before. For a taxable
individual that is the comparison that matters. The ablation table reports
an `AfterTaxCAGR` column for every variant. It is an approximation, not tax
advice.

## Regime signals (`regime.regime_frame`, `extras`)

These signals are added to, or changed from, the US and ASX setup:

| Signal | Source | Rule | Why |
|---|---|---|---|
| NIFTY trend | NIFTY BeES | Below 200-day average: −0.30 | Same as other markets |
| Volatility stress | Realised vol **or India VIX** | 1-month vol > 1.5× its 1-year level, or India VIX > 1.4× its 1-year median: −0.20 | Implied vol reacts faster than realised vol |
| **Rupee stress** | USD/INR (`INR=X`) | Rupee down more than 4% in 3 months: −0.10 | Foreign investors sell Indian equities when the rupee slides, as in 2008, the 2013 taper tantrum, 2018 and 2022 |
| Global credit | US high-yield spread (FRED) | 1 point above its 1-year average: −0.15 | Global risk appetite drives foreign flows into India |
| ~~US yield curve~~ | Not used | | It says little about the Indian cycle |

`regime --market india` also reports the size tilt, NIFTY Midcap 50 against
NIFTY 50 (Yarra's small-cap thesis, p13). It also reports the
equity/resources ratio, NIFTY against NIFTY Metal in INR (Janus Henderson's
commodity thesis, p29).

## Fundamentals in India

* Statements come from Yahoo in INR. Fiscal years end in March.
* **Infosys (`INFY.NS`) is carried in USD** by Yahoo (its SEC filings), so it
  is converted like BHP and CSL are in Australia (`REPORTING_CCY`).
* Banks, NBFCs and insurers (sector "Financials") are scored only on the
  metrics that apply to lenders.
* **The guide's two hard exclusions apply directly to India:**
  * **Dividend traps.** High-yield PSU stocks (coal, oil, power, PSU banks)
    can show 6-8% yields that depend on government payout policy. The trap
    flag needs both a high yield and a red flag: payout above earnings,
    falling EPS or high cut risk.
  * **Concept stocks.** Loss-making new-age listings, the "story without
    cash" the guide warns about (p15). The flag is earnings below zero and
    free cash flow below zero.

### More weight on quality

The live ranking blends 45% price model, **30% quality**, 15% value and 10%
growth. Elsewhere the blend is 55/20/15/10. The Indian evidence supports
giving quality more weight:

* **Quality** is the strongest documented factor in India. Jacob, Pradeep &
  Varma (IIM Ahmedabad WP 2022-11-01) find a four-factor alpha of 0.92% a
  month, and 0.69% a month long-only. It is concentrated in profitability and
  payout, consistent with the "tunnelling" hypothesis: in promoter-controlled
  firms, cash returned to minorities signals governance.
* **Low volatility, payout and momentum** together (the "Conservative
  Formula") beat the BSE 100 by 12.6% a year compound in Raju & Teli (2022).
* **Momentum and dividend yield** have strong residual pricing power in
  Shanbhag & Quddus (IIM Ranchi, 2025).
* NSE runs factor indices on the same ideas: NIFTY200 Quality 30, NIFTY100
  Low Volatility 30, NIFTY200 Momentum 30 and NIFTY50 Value 20.

The 30% quality weight is a prior from this literature, **not a fitted
number**. Without point-in-time Indian fundamentals it cannot be backtested.

## How the guide's rules translate to India

| Guide | Indian application |
|---|---|
| "Momentum without fundamentals rarely ends well" (p2) | Price model plus a 55% fundamental weight in the final score; the concept-stock exclusion |
| Dividend traps (Plato, p23-24) | PSU high yielders checked for payout cover and falling EPS before they count as income |
| "Think in risk-adjusted terms", "be honest about drawdowns" (p43) | Inverse-volatility weights, a 15% volatility target, India VIX and rupee stress |
| Diversification, scale, liquidity (p8) | 30% sector cap against the NIFTY's financials concentration; dollar-volume and Amihud features |
| "Take any outlook with a gigantic grain of salt" (p6) | 80% forecast bands; after-tax comparison against a plain ETF |

## Limitations specific to India

* **Survivorship bias is worse than in the US.** NIFTY membership churns
  heavily: Yes Bank, DHFL, Zee, Vodafone Idea and others left after large
  losses. Today's members are the winners, so the backtest is optimistic.
* **Promoter pledging and holding changes** are among the most useful Indian
  red flags. They are not in Yahoo's data. Check pledges on NSE or BSE
  shareholding filings before acting on any name.
* **Price bands and ban lists.** F&O stocks have no fixed circuit limit, but
  F&O ban periods and surveillance measures (ASM/GSM) can restrict trading.
  The model does not know about them.
* **Recent listings** (Jio Financial 2023, Eternal as Zomato 2021) have short
  histories. They enter the model only after a year of prices.
* The tax model ignores surcharge, cess, the ₹1.25 lakh exemption and the
  ability to hold winners past 12 months. A slower, tax-aware rebalance is
  the obvious next improvement for an Indian investor.

## Sources

* Securities Transaction Tax and other levies:
  [NSE](https://www.nseindia.com/static/invest/first-time-investor-sebi-turnover-fees-stt-other-levies),
  [Zerodha](https://support.zerodha.com/category/account-opening/resident-individual/ri-charges/articles/how-is-the-securities-transaction-tax-stt-calculated)
* Capital gains rates:
  [Bajaj Broking 2026 tax guide](https://www.bajajbroking.in/share-market-news/stt-ltcg-and-stcg-on-stocks-in-india-2026-tax-guide),
  [ClearTax](https://cleartax.in/s/capital-gains-income/)
* Jacob, J., Pradeep K.P., Varma, J.R. (2022). [Performance of quality factor in Indian equity market](https://www.iima.ac.in/publication/performance-quality-factor-indian-equity-market). IIMA WP 2022-11-01 ([RePEc](https://ideas.repec.org/p/iim/iimawp/14687.html)).
* Raju, R., Teli, S. (2022). [The Conservative Formula: evidence from India](https://papers.ssrn.com/abstract=4163613). SSRN.
* Shanbhag and Quddus (2025), IIM Ranchi, factor analysis of cross-sectional predictability in Indian stocks (abstract only seen).
* NIFTY 50 membership: [Wikipedia](https://en.wikipedia.org/wiki/NIFTY_50) and niftyindices.com.
