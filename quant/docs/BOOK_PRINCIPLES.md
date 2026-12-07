# From the book to the model

Source: Livewire Markets, *The Outlook Series: Ultimate Investing Guide 2026*
(45 pages, sponsored by CommSec). Every page was read; this file records what
each section says that can be turned into a rule, and where that rule lives in
the code. Pages with no investable content (cover, disclaimer, contents,
section title pages, sponsor panels, partner logos) are listed at the end.

The guide is a set of outlooks from fund managers, not a trading system. It
gives *principles* (valuation discipline, earnings quality, diversification,
risk-adjusted thinking) and *views* (bonds attractive, commodities cheap vs
equities, small caps favoured). The model encodes the principles as rules it
can test. It treats the views as context for the regime and tilt indicators;
it does not hard-code any manager's stock pick as a "buy".

## Introduction (p2)

| Statement | Rule | Code |
|---|---|---|
| "Hot trades can cool quickly" (Bitcoin, Broadcom, Oracle, DroneShield) | Penalise lottery-like skew and idiosyncratic volatility; fade the latest month | `BOOK_WEIGHTS` `skew_63`, `idio_vol_252`, `ret_1m` in `model.py` |
| "Valuations mattered again ... momentum without fundamentals rarely ends well" | Momentum is one input, never the only one; final live score blends price model with value/quality | `FINAL_WEIGHTS` in `analyze.py` |
| "Income came back into focus" | Dividend yield, payout and cut-risk metrics | `fundamentals.py` |
| "Diversification proved essential" | Minimum 12 holdings, 12% stock cap, 30% sector cap | `Config`, `portfolio.py` |

## Disclaimer (p3)

"Past performance is not an indicator of future performance." The backtest
reports out-of-sample statistics only, flags survivorship bias, and every
report ends with a not-advice line.

## Foreword: CommSec, Steven Daghlian (p6-8)

| Statement | Rule | Code |
|---|---|---|
| Record highs in Feb 2025, bear market by April, rebound into Q4; "how rewarding it can be to hold your nerve" | Do not go to zero equity on a drawdown; regime only trims exposure, floor 40% | `regime.py` `min_exposure` |
| "Just be patient, don't get too caught up in the headlines" | Short-term reversal: last month's move counts against a stock; monthly (not daily) rebalancing | `ret_1m` weight -0.10; `month_end_dates` |
| "Take any outlook with a gigantic grain of salt"; predictions "always come with margin for error" | Every forecast ships with a probability and an 80% quantile band, never a point target | `GBMForecaster` `p_up`, `q10/q50/q90` |
| "Volatility isn't a bug in the system" | Volatility is measured and sized, not avoided | `vol_target_scale`, inverse-vol weights |
| Theme 1: rates and earnings; "valuations are already quite stretched ... earnings growth is going to be critical" | EPS and revenue growth in the growth composite; checklist test "earnings growing" | `FUNDAMENTAL_SCORES["growth"]`, `stock_report` |
| Theme 2: Big Tech concentration, top 10 = 35-40% of S&P 500 | Stock and sector caps stop mega-caps dominating | `_cap_weights`, `_cap_sectors` |
| Theme 3: geopolitics, "recognising noise without ignoring genuine risks" | Credit spreads and trend, not headlines, drive the risk dial | `regime_frame` |
| Theme 4: banks + miners ~55% of ASX; gold doubled, copper records | Sector cap is essential for the ASX universe; ASX universe includes miners and banks | `universes.py` `_ASX` |
| CommSec watchlists (DroneShield, Pilbara, CSL) vs holdings (banks, BHP, Woodside, Wesfarmers, Telstra, CSL; VAS/IVV/NDQ) | "Anchor portfolios around scale, liquidity and diversification" | `dollar_vol_63` weight +0.06; `book` universe |
| S&P 500 ~10-11% p.a., ASX 200 ~8-9% p.a. over 20-30 years | Used as the sanity check for backtest results: a strategy far above these over a long period is suspicious | `RESULTS.md` |

## Australian large caps / income: Plato, Dr Don Hamson (p10-11)

| Statement | Rule | Code |
|---|---|---|
| Plato's proprietary dividend-cut probability model | Heuristic dividend-cut risk score from payout > earnings/FCF, falling EPS, leverage, outsized yield, price collapse | `dividend_cut_risk` |
| ASX 200 gross yield ~4.4% expected; big-bank gross yields 5.7-5.9% | Yield is a feature, but only alongside cut risk | `dividend_yield` |
| Energy has the greatest dividend-cut risk (weak oil) | Cut-risk score reacts to falling earnings, which is how weak commodity prices show up | `dividend_cut_risk` |
| "Relying heavily on big-name ASX dividend stocks ... carries significant risk especially when valuations become stretched" (CBA) | Value composite penalises stretched valuations even for quality names | `value_score` |
| "If a stock's historical yield looks unusually generous, it almost certainly reflects a company with impaired growth prospects" | **Dividend trap = hard exclusion**: yield > 7% plus cut risk > 50%, falling EPS, or payout > 100% | `risk_flags`, `select_and_weight(exclude=...)` |
| "Diversification is the only free lunch"; index-like yield strategies carry concentration risk | Sector cap 30% | `Config.sector_cap` |
| Commodity price falls threaten miners' payouts; trying to predict shocks is futile | Diversify rather than forecast shocks; regime cuts exposure when volatility spikes | `portfolio.py`, `regime.py` |

## Australian small caps: Yarra, Michael Steele (p13-15)

| Statement | Rule | Code |
|---|---|---|
| Small Ords +21% vs ASX 100 +8% in CY25, driven by earnings momentum | Earnings growth in the growth composite | `growth_score` |
| Small caps outperform when interest rates fall | Size tilt indicator: small vs large relative trend | `regime_summary` `size_tilt` |
| Small caps at a 10% P/E discount to large caps (Chart 2) | Value composite compares across size bands | `value_score` |
| Domestic cyclicals: market share, margin expansion, capital deployment | "Improver" score: rising gross margin, net margin, FCF | `improver_score` |
| Named ideas: CNI, BBN, CSC, IMD, AIA, CNU | Included in the ASX universe and the `book` universe for analysis | `universes.py` |
| **Concept stocks**: strong short-term gains but "failing to generate sustainable free cash flow, with share prices collapsing back to reality" | **Concept stock = hard exclusion** (negative earnings and negative FCF); price-side penalties on skew and idiosyncratic volatility | `risk_flags`, `BOOK_WEIGHTS` |

## Global equities: ClearBridge, Grace Su & Jean Yu (p17-18)

| Statement | Rule | Code |
|---|---|---|
| 2025 gains "largely multiple-driven"; keep "valuation discipline, rather than chasing transient factor trends" | Momentum weight capped; book score spreads weight over trend, risk and quality | `BOOK_WEIGHTS` |
| Leadership broadening beyond mega-cap AI | Equal-weight universe benchmark reported next to the cap-weighted index | `backtest.py` |
| **Improvers**: "durable margin expansion, strengthening governance or accelerating cash-flow generation" | Improver score; Piotroski change-signals (margin, turnover, ROA) | `improver_score`, `piotroski_fscore` |
| Risks: softer labour market, uneven AI returns, fiscal concerns | Credit spread and curve inputs to the regime | `regime_frame` |

## Fixed income: PIMCO, Adam Bowe (p20-22)

| Statement | Rule | Code |
|---|---|---|
| "Starting yields are one of the strongest predictors of future bond returns" | Starting valuation matters for equities too: earnings and FCF yield in the value composite | `value_score` |
| Rich equity valuations (high CAPE) and tight credit spreads are key risks | High-yield spread widening cuts exposure | `hy_widening` in `regime_frame` |
| Steep curves; neutral cash rate ~3% | 10y-2y slope tracked; inversion-then-steepening flagged | `curve_warning` |
| "Sacrificing too much liquidity, or sacrificing it too cheaply" | Liquidity is rewarded, illiquidity is not | `dollar_vol_63` (+), `amihud_63` available to ML |

## Real assets: Resolution Capital, Andrew Parsons (p24-26)

| Statement | Rule | Code |
|---|---|---|
| Infrastructure delivers equity-like returns with lower volatility; downside capture 61% | Risk-adjusted ranking favours low-volatility, low-drawdown names | `vol_252` (-), `max_dd_252` (+) |
| Avoid utilities with affordability risk and execution risk; back strong management | Quality composite (ROE, F-score, accruals, leverage) | `quality_score` |
| SSE at 11.7x earnings with high-single-digit growth = attractive | Value plus growth together, not either alone | `FINAL_WEIGHTS` |

## Commodities: Janus Henderson, Daniel Sullivan (p28-30)

| Statement | Rule | Code |
|---|---|---|
| S&P 500 / commodity index ratio at a record high in Aug 2025 | Equity/commodity ratio percentile; above 90th percentile flags resources as historically cheap | `ratio_percentile`, `resources_tilt` |
| Prefer miners with "strong management and clear growth projects" | Growth and improver composites | `growth_score`, `improver_score` |
| Avoid "overly defensive plays" with no growth and energy-intensive smelters | No dividend-only selection; growth is part of the score | `FINAL_WEIGHTS` |

## Alternatives: Franklin Templeton, Tony Davidow (p32-33)

Private markets cannot be modelled from listed prices. Usable principles:
"broadening, steepening, weakening" (curve slope tracked in the regime) and
"a larger dispersion of returns between winners and losers", which is the
reason a cross-sectional ranking model is the right tool rather than market
timing.

## Asia / emerging markets: Fidelity, Gary Monaghan (p35-36)

| Statement | Rule | Code |
|---|---|---|
| Wary of AI enablers after the semiconductor rally; valuations "pricing in a very smooth path" | Volatility and drawdown penalties; short-term reversal | `BOOK_WEIGHTS` |
| "Selective and valuation-aware, focusing on high-quality businesses with durable competitive advantages rather than chasing momentum" | Live score = price model + quality + value + growth | `FINAL_WEIGHTS` |
| Fuyao: healthy balance sheet, consistent cash flow, stable dividends | Quality composite; F-score | `quality_score` |

## Digital assets: AMP, Stuart Eliot & Jonas Benner (p38-40)

| Statement | Rule | Code |
|---|---|---|
| Bitcoin as "a small, deliberate strategic allocation ... sized with its volatility in mind" | Position size inversely proportional to volatility; portfolio volatility target | `select_and_weight`, `vol_target_scale` |
| Avoid illiquid tokens, excess leverage, opaque yield | Liquidity preference, concept-stock exclusion | as above |

## Asset allocation: James Marlay with Ben Clark and Charlie Viola (p42-44)

| Statement | Rule | Code |
|---|---|---|
| S&P 500 ~22.8% p.a. over 3 years, "roughly double the average annual return for the past century" | Backtests report the full period and calendar years so one hot stretch does not dominate | `backtest_report` |
| 4 tips: start with outcomes; think risk-adjusted; be honest about drawdowns; aim for consistency | Reports lead with Sharpe, Sortino, max drawdown, Calmar, monthly hit rate, worst month | `perf_stats` |
| "Returns only matter if you can stick with the portfolio through the cycle" | Volatility target 15% and regime floor of 40% keep drawdowns tolerable without abandoning equities | `Config` |
| Both advisers trimmed Australian equities and favoured global equities | Separate US and ASX universes, so the model can be run on both and compared | `universes.py` |

## Pages with no rule content

p1 cover; p4 contents; p5, 9, 12, 16, 19, 23, 27, 31, 34, 37, 41 section title
pages (their pull quotes repeat article text covered above); sponsor panels at
the end of each article; p45 partner logos.
