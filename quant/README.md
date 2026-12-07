# quantmodel: stock analysis and prediction

A research-grade model for analysing stocks, ranking them, and forecasting
next-month relative returns with honest error bands. It is built from:

* **the Livewire *Ultimate Investing Guide 2026***: every page was read, and
  each usable principle is mapped to code in [docs/BOOK_PRINCIPLES.md](docs/BOOK_PRINCIPLES.md);
* **the published factor and financial-ML literature** (momentum, quality,
  low-risk, Piotroski, gradient boosting, purged walk-forward validation),
  documented in [docs/METHODOLOGY.md](docs/METHODOLOGY.md).

It covers US large caps, the ASX and the **Indian market (NSE)**. India has
its own costs, taxes, regime signals and data repairs; see
[docs/INDIA.md](docs/INDIA.md).

Backtest results and today's rankings are in [docs/RESULTS.md](docs/RESULTS.md).

> **Not financial advice.** It is a research tool. The forecasts are
> probabilities with wide error bands, the backtests carry survivorship
> bias, and past performance does not predict future returns.

## How it works

```
prices (Yahoo) ──► 17 price features ──► ranked per date ──┬─► book-rules score ─┐
                                                           └─► gradient-boosted ─┴─► blended score
                                                               trees (walk-forward,      │
                                                               purged, embargoed)        │
statements (Yahoo) ──► value / quality / growth, F-score,                                │
                       dividend-cut risk, trap + concept flags ──────────────────────────┤
                                                                                         ▼
FRED + index ──► regime dial (trend, vol, credit, curve) ──► top-N, inverse-vol, stock + sector caps,
                                                             volatility target ──► portfolio
```

## Install

```bash
cd quant
pip install -r requirements.txt
```

Needs network access to `query1.finance.yahoo.com`, `query2.finance.yahoo.com`,
`fc.yahoo.com` and `fred.stlouisfed.org`. Downloads are cached in `quant/.cache/`.

## Use

```bash
# Walk-forward backtest (Indian, US or ASX large caps, or a simulated market)
python -m quantmodel backtest --universe india
python -m quantmodel backtest --universe us_large
python -m quantmodel backtest --universe asx
python -m quantmodel backtest --synthetic

# Every signal with and without the risk overlay (India adds after-tax CAGR)
python -m quantmodel ablation --universe india

# Rank a universe today (price model + fundamentals + book exclusions)
python -m quantmodel rank --universe india
python -m quantmodel rank --universe asx
python -m quantmodel rank --universe book        # every company named in the guide

# Full report on one stock, ranked against a universe
python -m quantmodel analyze RELIANCE.NS --universe india
python -m quantmodel analyze WBC.AX --universe asx
python -m quantmodel analyze NVDA --universe us_large

# Market regime dashboard (india adds India VIX and rupee stress)
python -m quantmodel regime --market india
python -m quantmodel regime --market us
```

Trading costs default to 10 bps per unit of turnover, and 20 bps for India
(STT and stamp duty). Useful options: `--top-n 15`, `--cost-bps 30`, `--ml-weight 0.3`,
`--no-vol-target`, `--no-regime`, `--no-ml` (book rules only),
`--no-fundamentals`, `--start 2010-01-01`.

Outputs (markdown + CSV) are written to `quant/output/`.

## Tests

```bash
python -m pytest -q
```

The suite runs offline on simulated data and checks, among other things,
that no feature can see the future, that training rows are purged, that the
model finds a planted signal and finds none in pure noise, and that every
portfolio respects its caps.

## Layout

| File | Purpose |
|---|---|
| `quantmodel/data.py` | Yahoo prices, FRED series, price repairs (bad ticks, demergers), synthetic market |
| `quantmodel/features.py` | Price features, ranking, forward-return labels |
| `quantmodel/fundamentals.py` | Statement metrics, F-score, dividend-cut risk, flags |
| `quantmodel/model.py` | Book score, gradient-boosted forecaster, walk-forward |
| `quantmodel/portfolio.py` | Selection, inverse-vol weights, caps, vol target |
| `quantmodel/regime.py` | Market regime dial and dashboard (India VIX, rupee) |
| `quantmodel/backtest.py` | Walk-forward simulation with costs |
| `quantmodel/metrics.py` | Performance, IC, Indian after-tax CAGR |
| `quantmodel/analyze.py` | Live ranking and single-stock reports |
| `quantmodel/universes.py` | India (NSE), US, ASX and "book" universes with sectors and market defaults |
