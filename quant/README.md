# quantmodel: stock analysis and prediction

A research-grade model for analysing stocks, ranking them, and forecasting
next-month relative returns with honest error bands. It is built from:

* **the Livewire *Ultimate Investing Guide 2026***: every page was read, and
  each usable principle is mapped to code in [docs/BOOK_PRINCIPLES.md](docs/BOOK_PRINCIPLES.md);
* **the published factor and financial-ML literature** (momentum, quality,
  low-risk, Piotroski, gradient boosting, purged walk-forward validation),
  documented in [docs/METHODOLOGY.md](docs/METHODOLOGY.md);
* **the NSE NCFM *Technical Analysis Module* workbook**: candles, patterns,
  gaps, indicators, Dow, Elliott, Fibonacci and risk rules, built as causal
  detectors and features, then tested under a pre-registered protocol with a
  sealed 2023-26 hold-out. See [docs/TA_BOOK.md](docs/TA_BOOK.md) (concept by
  concept), [docs/TA_PREREG.md](docs/TA_PREREG.md) (the protocol) and
  [docs/TA_RESULTS.md](docs/TA_RESULTS.md) (what survived).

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

# Forecasts by horizon (intraday, next session, next day, 1 week, 1 month,
# 3 months, 1 year), with calibrated confidence and BUY / AVOID calls only where
# the horizon has a proven out-of-sample edge. See docs/FORECAST.md.
python -m quantmodel forecast-test --universe india    # build the track record (slow, once)
python -m quantmodel predict RELIANCE.NS --universe india
python -m quantmodel picks --universe india
python -m quantmodel review --universe india          # what it said a month ago vs what happened
python -m quantmodel audit --universe india           # model audit checklist (docs/AUDIT.md)
python -m quantmodel upgrade-report                   # five model upgrades, tested one at a time (docs/UPGRADES.md)
python -m quantmodel plan                             # 3-month basket: size-neutral model, turnover-aware optimiser
python -m quantmodel construct-backtest               # portfolio construction with costs and Indian capital-gains tax
python -m quantmodel robustness                       # IIMA factor alpha, overfitting probability, deflated Sharpe (docs/ROBUSTNESS.md)

# Intraday (free Yahoo 5-minute bars; see docs/INTRADAY.md)
python -m quantmodel intraday-collect      # grow the local bar store (run at least monthly)
python -m quantmodel intraday-test         # walk-forward test: ORB5, ORB15, VWAP fade, meta-labelling
python -m quantmodel intraday-scan         # during market hours: setups, scored, paper ledger
python -m quantmodel intraday-collect --source upstox --start 2022-01-01   # free, no login: 5-minute bars since 2022
python -m quantmodel fyers-login           # free Fyers account: daily login, then --source fyers for years of bars
python -m quantmodel track-snapshot        # intraday: predict every 30 min, record; track-report compares after the close

# Full report on one stock, ranked against a universe
python -m quantmodel analyze RELIANCE.NS --universe india
python -m quantmodel analyze WBC.AX --universe asx
python -m quantmodel analyze NVDA --universe us_large

# The report includes a "Technical checklist" from the NSE workbook: trend,
# RSI ranges, MACD, MFI, support/resistance zones, Fibonacci levels, recent
# patterns, a stop, a target, reward/risk and position size at 2% risk.

# Pre-registered test of the technical-analysis workbook (India; see docs/TA_PREREG.md)
python -m quantmodel.ta_study census     # event counts per detector
python -m quantmodel.ta_study events     # event study on 2006-2022 (DISCOVERY)
python -m quantmodel.ta_study ic         # residual IC of every TA feature
python -m quantmodel.ta_study model      # walk-forward R1 (base), R2 (+TA), R4 (placebo)
python -m quantmodel.ta_study unseal     # one-time 2023-26 hold-out test
# Running stages in parallel? Set OMP_NUM_THREADS=1 for each process; several
# gradient-boosting fits sharing a few cores otherwise slow down by 20x or more.
# Model runs save a checkpoint each month and resume if interrupted.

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
| `quantmodel/technical.py` | NSE workbook: indicators, causal pivots, zones, pattern detectors, TA features, checklist |
| `quantmodel/ta_params.py` | Frozen, hashed parameters for the TA study |
| `quantmodel/ta_study.py` | Pre-registered event study, feature IC, paired model test, hold-out unseal |
| `quantmodel/forecast.py` | Multi-horizon models, walk-forward, calibration, skill verdicts, calls |
| `quantmodel/hourly.py` | Hourly bars, intraday features and labels |
| `quantmodel/intraday.py` | Intraday: 5-minute bar store, stocks in play, ORB/VWAP setups, triple-barrier labels, meta-labelling, costs |
| `quantmodel/audit.py` | Model audit: baselines, purge, regimes, costs, next-open, sectors, earnings, importance |
| `quantmodel/forecast_cli.py` | `forecast-test`, `predict` and `picks` commands and reports |
| `quantmodel/universes.py` | India (NSE), US, ASX and "book" universes with sectors and market defaults |

## Website

The frontend in `web/` (see `web/README.md`) is served by nginx on the EC2 server over HTTPS
(Let's Encrypt), behind a password, with rate limiting and fail2ban. The address and password are
kept out of this public repository: read them in AWS CloudShell with

    aws ssm get-parameter --name /quantmodel/web/URL --query Parameter.Value --output text --region ap-south-1
    aws ssm get-parameter --with-decryption --name /quantmodel/web/PASSWORD --query Parameter.Value --output text --region ap-south-1

Its data refreshes every evening at 20:40 IST (`quantmodel-run web`). To ship a new build:
`cd web && npm run build`, upload `tar czf web.tar.gz -C dist .` to `s3://<bucket>/code/web.tar.gz`,
then run `quantmodel-run web-deploy`.

## Point-in-time check (read this first)

`python -m quantmodel pit-backtest` re-runs the 3-month engine and the plan on NSE's daily
bhavcopy (the 200 most traded stocks on each date, delisted companies included, split re-issues
chained, unadjusted bonus days corrected). From 2018 to 2026, with dividends, the plan made 11.5% a year after tax
there, against 17.9% on today's stock list, 11.3% for NIFTYBEES and 20.9% for a Momentum 30
replica: most of the backtest edge was survivorship. Details in `docs/ROBUSTNESS.md`.

## Trades and holdings

Upload a broker tradebook CSV (or a contract note, if a language-model key is set) to
`s3://<bucket>/trades/`. Every 30 minutes from 16:00 to 23:30 IST, `quantmodel-run sync-trades`
applies new files to `output/upgrades/holdings.json` (FIFO lots, realised short- and long-term
gains, charges, cash; trades already applied are skipped) and refreshes the website. Locally:
`python -m quantmodel sync-trades tradebook.csv [--cash N]`.

## Optional language-model helpers

Off unless a key is saved. Each is fail-open (no key, an error or a bad answer leaves the rules'
result) and none touches the model's numbers, the optimiser or the intraday snapshots:
a second opinion on ambiguous filings at 20:05 (logged; the rules still decide), a plain-English
brief of the rebalance sheet (dropped if it contains a number not in the sheet), and a
contract-note reader for `sync-trades` (every price it extracts must appear in the note).
Save the key in AWS CloudShell, never in chat or the repository:

    read -rsp "LLM API key: " K && aws ssm put-parameter --name /quantmodel/llm/API_KEY --type SecureString --value "$K" --overwrite --region ap-south-1; unset K

The key is a Gemini API key from Google AI Studio. Optional: `/quantmodel/llm/PROVIDER` (`gemini`, the
default, or `openrouter`), `/quantmodel/llm/MODEL` (default `gemini-3.5-flash-lite`), `/quantmodel/llm/NOTE_PASSWORD` (contract-note PDF password).
Test with `quantmodel-run llm-check`.
