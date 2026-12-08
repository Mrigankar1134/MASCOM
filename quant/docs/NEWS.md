# Company news: how it is integrated, and the plan for the rest

News is kept out of the 3-month model's feature matrix. Price features are dense and continuous
over 13 years; filings and headlines are sparse, bursty and decay in days, so mixing them in one
regression would dilute the price model and add overfitting risk. Instead, two lanes.

## Lane 1: event gate in front of the optimiser (built, live)

    python -m quantmodel news-collect     # server: every 15 minutes in market hours, hourly to 21:05
    python -m quantmodel news-report      # 20:05: today's material filings; logs the forward features

**Source.** NSE's official RSS feeds (`content/RSS/Online_announcements.xml` and
`Corporate_action.xml`): exchange filings with official timestamps, no login. On 8 December 2026
the announcement feed held 1,294 items, 329 of them for our 183 stocks. Company names are mapped
to tickers through NSE's equity list.

**Ledger.** Append-only monthly files in `output/news/ledger_YYYY-MM.csv` (backed up to S3 every
night). Each row keeps:
* `published_at_ist` and `ingested_at_ist`;
* the **session it can first act on**: anything published after 15:30 belongs to the next session;
* the event class, sentiment, severity, a one-line summary and the link.

**Classification.** Done by transparent rules on the filing's subject (`news.RULES`), not by a
language model. A model trained on text from after these events would already know how the prices
moved, which is look-ahead bias. Rules can be read line by line and cannot know the future.

| Class | Examples | Effect in `plan` |
|---|---|---|
| HARD_VETO | SEBI order or show cause, auditor resignation, fraud, default, insolvency, search or raid, pledge invocation, delisting, suspension | Weight capped at 0 for 10 sessions: no buying, and a held stock is sold even between rebalances |
| MATERIAL, negative and HIGH severity | USFDA warning letter or import alert, plant shutdown or fire, rating downgrade, penalty | For 5 sessions: no adding (cap = current weight), expected return halved |
| EARNINGS | results, board outcomes with results | Flag only (rules cannot tell a beat from a miss) |
| MATERIAL, other | orders, approvals, M&A, buybacks, bonuses, splits, block deals | Flag only |
| ROUTINE | trading-window notices, newspaper copies, AGM procedure, lost certificates | Dropped before scoring |

The gate is a risk control, not an alpha claim. It has no backtest, because free historical filings
with reliable timestamps are not available. It only ever removes or caps positions, so it cannot
add model risk.

## Lane 2: news features, logged forward (built, not used by the model)

Every evening `news-report` writes `output/news/features_YYYY-MM-DD.csv`:

* `news_count_5d`, `news_intensity_z`: material filings in the last 5 sessions against the
  stock's previous 60 sessions (an attention shock);
* `sent_5d`, `sent_21d`: rule sentiment, exponentially decayed (half-lives 5 and 21 sessions);
* `divergence_5d`: rank of `sent_5d` minus rank of the 5-day return. Good news with a flat price
  suggests under-reaction; good news after a spike suggests it is already priced in.

These features are recorded strictly forward from 8 December 2026. Every future evaluation date
is after the record was made, so no backtest look-ahead is possible.

## The plan for the rest

| Step | When | What | Pass bar |
|---|---|---|---|
| 1 | Now | Gate live; features logged daily | Ledger and features accumulate; check the classifier's precision by hand each month (sample 30 rows) |
| 2 | After about 6 months (June 2027) | Test the logged features: IC against 1-month and 3-month excess returns, and against `v3`'s residual | IC t ≥ 2 on forward data, positive in both halves |
| 3 | If step 2 passes | Late fusion: `z = 0.85 z_price + 0.15 z_news`, or news as a tie-breaker inside tiers 8-10 | Raises the size-neutral top-fifth return and the after-tax result of `construct-finetune`, counted as a new trial in the deflated Sharpe |
| 4 | Optional | Media tier (Google News RSS or a news API) with de-duplication by normalised title; or a frozen pre-2023 FinBERT for tone | Same forward-only rule. Anonymise names, tickers and dates before any LLM scoring of historical text, and treat such backtests as a sanity check only |
| 5 | Optional | Event-driven intraday: track and report separately the stocks with a fresh material filing and relative volume ≥ 1.5 | The tracker's IC on that slice beats the rest, forward |

## Why no LLM in the loop yet

A modern language model scoring 2018-2025 headlines is not out of sample: its training data
includes what happened next. It can only be validated forward, and the forward record starts now.
When it is added, it will run alongside the rules, logging its own scores, and must beat them on
the forward record before it may act.
