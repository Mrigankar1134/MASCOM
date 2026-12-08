# Forecasts by horizon, with confidence

```bash
python -m quantmodel forecast-test --universe india       # once, and again every few months (slow)
python -m quantmodel predict RELIANCE.NS --universe india  # one stock, every horizon
python -m quantmodel picks --universe india               # BUY and AVOID lists, every horizon
```

## Horizons

| Horizon | What is predicted | Data | Trading cost assumed (round trip) |
|---|---|---|---|
| Intraday | From the latest hourly bar to today's close (only while the market is open) | 60-minute bars, about 2 years | 0.10% (India intraday: STT on the sell side, fees, spread) |
| Next session | Tomorrow's open to tomorrow's close | Daily bars from 2006 | 0.10% |
| Next day | Today's close to tomorrow's close | Daily bars | 0.40% (India delivery: STT on both sides, stamp duty, fees) |
| 1 week | 5 trading days | Daily bars | 0.40% |
| 1 month | 21 trading days | Daily bars | 0.40% |
| 3 months | 63 trading days | Daily bars | 0.40% |
| 1 year | 252 trading days | Daily bars | 0.40% |

## Status after the model audit (docs/AUDIT.md)

| Horizon | Model | Calls |
|---|---|---|
| Intraday (rest of today) | Boosted trees | None: gated; the AVOID edge vanishes within the same session |
| **Next session** | Boosted trees | **AVOID only** (about −0.09% a session vs neutral stocks, t −6.3) |
| Next day, 1 week | Boosted trees | None: the edge is smaller than trading costs |
| 1 month | 50/50 trees + Ridge blend | None: on probation; net stock-picking edge is about 0 after costs |
| 3 months | Ridge / logistic | None: on probation; its edge is a small-over-big tilt that fails once size-neutral |
| 1 year | Boosted trees | None: gated; the edge is mostly survivorship |

If a horizon earns BUY calls again:
- Low-confidence BUYs show as HOLD.
- With fewer than 4 BUYs, each name gets at most 25% of the BUY sleeve, and the rest stays in the index fund.
- No sector exceeds 35% of the list.

Reports show a **tier** for each stock: today's decile on the horizon's model,
10 being the top tenth. Each tier comes with its out-of-sample record, for
example "decile 10: 61% beat the index, +3.14% vs the average stock". The
exact probabilities are not shown, because they forecast no better than the
normal odds. BUY lists take at most 35% of their names from one sector.

## What you get for each stock and horizon

- **P(beat index)**: the probability that the stock does better than the benchmark (NIFTYBEES for India) over the horizon.
- **P(up)**: the probability that the stock's own price rises.
- **Range vs index (10-90%)**: the stock's return minus the index's; it should land inside this range 8 times out of 10.
- **Call and confidence**, from how far the calibrated P(beat index) sits
  above or below the horizon's **normal odds**: the share of stocks that beat
  the index over that horizon. These odds are usually a little under 50%,
  because a few big winners pull the index average up. Over the rest of a
  trading day, for example, only about 47% of stocks beat the NIFTY.

| P(beat index) minus the normal odds | Call |
|---|---|
| +10 points or more | BUY, High confidence |
| +5 to +10 | BUY, Medium |
| +2 to +5 | BUY, Low |
| −2 to +2 | HOLD / NEUTRAL |
| −2 to −5 | AVOID, Low |
| −5 to −10 | AVOID, Medium |
| −10 or less | AVOID, High |

- **Track record**, for example "past BUY-Medium calls: 4,120, 56% beat the index, average +0.9% vs index".

## Why the confidence can be trusted, and when it cannot

1. **Walk-forward test.** For every past date, the models were trained only on
   data whose outcome was already known on that date, with a gap (purge and
   embargo) so no label overlaps the prediction. Every probability in the
   track record is one the model could really have produced at the time.
2. **Calibration.** Boosted trees give scores, not honest probabilities. Each
   year (each quarter for intraday), an isotonic map from score to observed
   frequency is fitted on the *earlier* out-of-sample predictions only. A 58%
   should then have come true about 58% of the time, and the report's
   calibration table shows how close that is.
3. **Earning the right to call.** A horizon makes BUY or AVOID calls only if
   its test is **PROVEN**:
   - the ranking skill (rank IC) has a Newey-West t of at least 2, and is positive in both halves of the test period;
   - BUY calls beat the index **after a round trip of trading costs**, with t ≥ 2;
   - and BUY calls beat the **average stock in the universe** on the same dates, with t ≥ 2.
     The universe is today's large caps, which flatters every stock against the
     index (survivorship). Comparing with the average stock removes most of that
     lift, so this checks that the model really picks better stocks.

   A horizon with real skill that does not pay for its costs is **WEAK**, and
   one without reliable skill is **NONE**. Neither makes BUY calls.
4. **AVOID calls have a lower bar.** Not buying a stock costs nothing. A
   horizon with real skill can therefore still make AVOID calls, even if its
   BUY calls don't pay for costs, provided its past AVOID calls lagged both the
   index and the average stock, each with t ≤ −2. Otherwise it shows **NO CALL**, and its probabilities
   are printed as leanings only.

## How to use it

- **Pick the horizon that matches how you trade.** A 1-month BUY is not a reason to day-trade.
- **Trust bands, not single stocks.** A BUY-Medium call has been right maybe 55-60% of the time. Spread money over several calls; any one of them can lose.
- **Size with the stop.** The `analyze` report gives a stop and the position size that risks 2% of capital.
- **Rerun `forecast-test` every few months.** Calibration and verdicts drift as markets change, and a horizon can lose its PROVEN status.

## Limits

- **Survivorship:** the universe is today's large caps. Stocks that collapsed or were dropped are missing, so past BUY calls look better than they would have been.
- **Relative, not absolute:** P(beat index) is about relative performance. In a falling market a BUY can still lose money; P(up) covers that, and it is close to the market's own odds.
- **Intraday history is short:** about two years of hourly bars. Its verdict carries more uncertainty than the daily horizons.
- **Not point-in-time fundamentals:** the forecasts use prices and volumes only. Company quality is in `rank` and `analyze`.
- **Not financial advice.**
