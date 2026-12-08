# 74-Stock NIFTY Model Audit: results for the current model

This is the "74-Stock NIFTY Model Audit Checklist" run on the forecast model as
it stands (`quantmodel/forecast.py`). Every number is out of sample. Reproduce:

```bash
python -m quantmodel forecast-test --universe india          # the model's own track record
python -m quantmodel audit-run ridge      # also: depth3, nopurge, nosize
python -m quantmodel audit --universe india                   # every check below
```

Test periods:
- daily horizons: 2014 to 2026; the 1-year horizon 2016 to 2025;
- intraday: 2025 to 2026;
- training: a rolling 8 years (10 for the 1-year horizon), refitted every 1 to 6 months.

## Summary

| Area | Status |
|---|---|
| 1. Data and survivorship | **RED FLAG**: the universe is today's constituents. The 1-year edge does not survive without size features. |
| 2. Leakage | **PASS**: purged and embargoed walk-forward; point-in-time features; intraday timing correct. |
| 3. Baselines and regimes | **MIXED**: Ridge beats the trees at 3 months and 1 year; the edge holds in every regime. |
| 4. Attribution and sectors | **MIXED**: short horizons run on reversal, long ones on size/liquidity; one sector exceeds 35% of BUY calls on 15-31% of dates. |
| 5. Costs and execution | **PASS for 1 month and 3 months; FAIL for next day, 1 week, and intraday/next-session BUY calls.** |

---

## 1. Data and survivorship bias

### ☒ Verify historical universe membership: **RED FLAG**

The 74 tickers are **today's** NIFTY 50 / large caps, not point-in-time members.
Companies that were dropped or collapsed are missing.

Evidence that this inflates the long horizons:

| Horizon | Rank IC, all features (t) | Without size and liquidity features (t) | Top fifth vs average stock: all | Without size/liquidity |
|---|---|---|---|---|
| 1 month | +0.042 (3.7) | +0.031 (2.5) | +0.43% | +0.22% |
| 3 months | +0.051 (2.9) | +0.042 (2.2) | +1.31% | +0.86% |
| 1 year | +0.112 (4.2) | +0.067 (**1.7, not significant**) | +10.44% | +3.95% |

- In a list of today's large caps, "smaller or less liquid back then" mostly means "grew into the index later". The 1-year model learned exactly that: size/liquidity is its biggest driver (see section 4).
- Even the 1-year horizon's *AVOID* band beat NIFTY by +6.7% a year. Normally 55% of these stocks beat the index over a year, which can't hold for a real index.
- 1 month and 3 months keep a smaller but significant edge without size features.

### ◐ Audit corporate actions and split adjustments: **PARTIAL**

The model's prices were not checked against NSE's corporate-action file, which isn't accessible here. What was checked:

- **Repairs already applied:**
  - unadjusted demergers: NESTLEIND 2010, TMPV 2025, VEDL 2026;
  - bad ticks that reverse within 3 days;
  - 100 holiday-filled or repaired bars, masked in labels.
- **Large moves left in:** 20 one-day moves beyond ±25%. All are 2008-09 crisis or election-day moves, plus DLF on 14 Oct 2014 (−29%, the SEBI ban). They look genuine.
- **Benchmark ETF opens are corrupt:**
  - NIFTYBEES has 1 zero open and 147 sessions with "open-to-close" moves beyond 5%;
  - its December 2019 unit split was never applied to the opens.
  - This had made the next-session horizon look like +0.66% a day. **Fixed:** open-to-close labels now use the NIFTY 50 index (^NSEI), whose opens are clean.
- **Cross-check against hourly bars:** daily and hourly feeds agree on open-to-close moves (correlation 0.97, median difference 0.15%).
- **Still to do:** match every split, bonus and dividend against NSE's corporate-action file.

## 2. Leakage and overlapping horizons

### ☑ Purge gap before every test fold: **PASS**

The walk-forward only trains on rows whose label window closed before the prediction date, with an embargo:
- 1 to 10 days for short horizons;
- 252 trading days plus a 10-day embargo for the 1-year horizon.

To show the purge matters, the same models were also run **without** it:

| Horizon | Rank IC, purged (the model) | Rank IC, unpurged | Unpurged inflation |
|---|---|---|---|
| 1 month | +0.042 | +0.054 | +27% |
| 1 year | +0.112 | +0.178 | +59% |

Without the purge, the 1-year skill would be overstated by about 60%: overlapping-label leakage, as the checklist warns. The reported figures are all purged.

### ☑ Cross-sectional ranks strictly point-in-time: **PASS**

- Each date's ranks use only that date's values.
- Every feature uses a trailing window ending at the close of day t.
- The NIFTY backdrop features also use data up to t only.
- A truncation test (`tests/test_forecast.py::test_daily_features_do_not_look_ahead`) recomputes every feature on data cut at t and gets identical values.

### ☑ Intraday bar timestamp alignment: **PASS**

- Yahoo stamps each hourly bar with its *start* time; the 09:15 bar closes at 10:15. Features at a bar use that bar's completed close and earlier bars only.
- The label runs from that close to the session close, and the session's last bar is never a prediction point.
- Incomplete sessions get no label.
- Tested in `test_hourly_features_do_not_look_ahead` and `test_hourly_labels_run_to_the_session_close`.

## 3. Generalization and baselines

### ☒ GBDT vs Ridge / Elastic Net baseline: **RED FLAG at 3 months and 1 year**

| Horizon | Model | Rank IC (t) | Top fifth vs index after costs (t) | Top fifth vs average stock (t) |
|---|---|---|---|---|
| 1 week | **GBDT (current)** | **+0.034 (7.0)** | −0.08% (−1.9) | +0.17% (5.3) |
| 1 week | Ridge / logistic | +0.027 (5.5) | −0.15% (−3.6) | +0.10% (3.2) |
| 1 week | 50/50 blend | +0.034 (6.8) | −0.10% (−2.4) | +0.15% (4.9) |
| 1 month | GBDT (current) | +0.042 (3.7) | +0.70% (3.8) | +0.43% (2.9) |
| 1 month | Ridge / logistic | +0.035 (3.1) | +0.63% (3.9) | +0.36% (2.6) |
| 1 month | **50/50 blend** | **+0.044 (3.9)** | **+0.72% (4.1)** | **+0.45% (3.0)** |
| 3 months | GBDT (current) | +0.051 (2.9) | +3.00% (5.8) | +1.31% (3.1) |
| 3 months | **Ridge / logistic** | **+0.069 (3.1)** | **+3.60% (6.2)** | **+1.90% (3.9)** |
| 3 months | 50/50 blend | +0.066 (3.2) | +3.33% (6.4) | +1.64% (3.7) |
| 1 year | GBDT (current) | +0.112 (4.2) | +19.70% (4.7) | +10.44% (4.6) |
| 1 year | **Ridge / logistic** | **+0.147 (4.0)** | +18.42% (5.1) | +9.15% (4.2) |
| 1 year | 50/50 blend | +0.141 (4.2) | +19.93% (5.2) | +10.67% (5.0) |

- At 3 months and 1 year, the linear model ranks stocks better than the trees: the trees overfit there.
- At 1 month the 50/50 blend beats both, which is the checklist's pass condition.
- At 1 week the trees win.

### ◐ Shallow trees on the long horizons: **small gain**

There is no 6-month horizon, so this was tested on 3 months and 1 year.

| Horizon | GBDT (current, 15 leaves) | GBDT, max depth 3 | Ridge |
|---|---|---|---|
| 3 months | +0.051 | +0.057 | +0.069 |
| 1 year | +0.112 | +0.117 | +0.147 |

Shallower trees help a little, but a linear model or a blend helps more.

### ☑ Regime-sliced out-of-sample evaluation: **PASS for 1 month and 3 months**

Regimes are based on NIFTY:
- **Drawdown:** 10% or more below its 1-year high;
- **Bull:** above its 200-day average and up more than 3% over 3 months;
- **Sideways:** everything else.

| Horizon | Bull | Sideways | Drawdown | 2020 crash | 2022 chop | 2023-24 rally |
|---|---|---|---|---|---|---|
| 1 month: rank IC | +0.027 | +0.051 | +0.063 | +0.073 | +0.027 | +0.011 |
| 1 month: BUY band vs average stock | +0.37% | +0.89% | +1.42% | +0.52% | +0.37% | +0.23% |
| 3 months: rank IC | +0.052 | +0.029 | +0.079 | +0.070 | +0.077 | +0.055 |
| 3 months: BUY band vs average stock | +1.95% | +0.97% | +2.35% | +3.07% | +5.72% | +3.25% |
| 1 week: BUY band vs average stock | +0.13% | +0.13% | +0.46% | +0.31% | +0.07% | **−0.11%** |

- The edge is positive in every regime and window for 1 month and 3 months.
- It is strongest in drawdowns and weakest in the 2023-24 rally. At 1 month that rally window shows a rank IC of only 0.011, consistent with the edge fading in recent years.

## 4. Attribution and sector risk

### ☑ Clustered permutation importance: **DONE**

Method:
- Correlated features were shuffled together as groups: across stocks within a date, or across dates for the market group.
- The model was trained on data to 2019 and tested on July 2020 onward.
- Each figure is the drop in rank IC when the group is shuffled; larger means more important.

| Feature group | Next day | 1 week | 1 month | 3 months | 1 year |
|---|---|---|---|---|---|
| Rank IC with all features | +0.031 | +0.017 | +0.020 | +0.029 | +0.060 |
| Momentum and trend | +0.001 | +0.006 | +0.003 | −0.013 | +0.021 |
| Recent moves (reversal) | **+0.023** | **+0.008** | **+0.009** | −0.001 | +0.001 |
| Volatility and risk | +0.008 | −0.004 | −0.007 | +0.015 | −0.024 |
| Liquidity and size | +0.000 | −0.001 | +0.008 | **+0.025** | **+0.072** |
| Today's bar | +0.003 | +0.005 | −0.001 | −0.000 | −0.001 |
| Market backdrop | +0.010 | +0.004 | −0.001 | +0.012 | +0.010 |

- **Short horizons** (next day, 1 week, 1 month) run mostly on short-term reversal: last week's and last month's losers bounce.
- **Long horizons** run mostly on size and liquidity, which is the survivorship channel described in section 1. Momentum matters only at 1 year.
- **Negative entries:** in this test window, shuffling those groups *improved* the model. That points to overfitting on those groups.

### ◐ Sector concentration in BUY calls: **FLAG**

| Horizon | Dates with 3+ BUY calls | Dates with one sector > 35% of calls | Average largest sector share | Most common sectors |
|---|---|---|---|---|
| 1 month | 480 | 22% | 30% | Financials 17%, Consumer Disc. 17%, Staples 14% |
| 3 months | 557 | 31% | 32% | Financials 19%, Consumer Disc. 16%, Staples 16% |
| 1 year | 540 | 15% | 29% | Staples 19%, Financials 17%, Consumer Disc. 14% |

- On average no sector dominates, but on 15-31% of dates one sector exceeds the 35% threshold.
- Today's calls are within the limit: the 1-year list is 31% Financials.

## 5. Costs and live execution

### ☑ Indian round-trip cost stress test

**Delivery horizons (BUY band, average vs NIFTY per trade):**

| Horizon | Gross | Net at 0.15% | Net at 0.25% | Net at 0.35% | Net at 0.50% |
|---|---|---|---|---|---|
| Next day | +0.11% | −0.04% | −0.14% | −0.24% | −0.39% |
| 1 week | +0.35% | +0.20% (t 2.3) | +0.10% (t 1.1) | +0.00% | −0.15% |
| 1 month | +1.40% | +1.25% | +1.15% | +1.05% | +0.90% (t 4.0) |
| 3 months | +3.85% | +3.70% | +3.60% | +3.50% | +3.35% (t 5.0) |
| 1 year | +19.17% | +19.02% | +18.92% | +18.82% | +18.67% (t 4.2) |

**Intraday:**

| Horizon | BUY band, gross | Net at 0.08% | Net at 0.10% | Net at 0.15% | AVOID band vs NIFTY (avoiding is free) |
|---|---|---|---|---|---|
| Next session (open to close) | +0.087% | +0.01% | −0.01% | −0.06% | −0.091% (t −6.0) |
| Rest of today (hourly) | +0.002% | −0.08% | −0.10% | −0.15% | −0.042% (t −4.5) |

### ☑ Next-open execution instead of signal close

| Horizon | Selection alpha, close entry | Next-open entry | Retained |
|---|---|---|---|
| Next day | +0.041% | +0.023% | **56%** |
| 1 week | +0.153% | +0.133% | 87% |
| 1 month | +0.447% | +0.438% | 98% |
| 3 months | +1.383% | +1.375% | 99% |
| 1 year | +8.824% | +8.813% | 100% |

Selection alpha is the top fifth of stocks against the average stock, measured against the NIFTY 50 index. Nearly half of the next-day edge disappears overnight; the other horizons are unaffected.

### ☑ Signal performance around earnings dates: **no blackout needed for 1 month and 3 months**

The check used 5,190 results dates from Yahoo, for 73 of the 74 stocks (JIOFIN listed only in 2023). It compares BUY calls issued within 3 sessions before a results date with all other BUY calls:

| Horizon | Share of calls near results | Beat NIFTY: near / other | Average vs NIFTY: near / other | High-confidence near results: calls, beat NIFTY |
|---|---|---|---|---|
| 1 month | 6% | 53% / 54% | +1.45% / +1.30% | 11 calls, 45% |
| 3 months | 6% | 58% / 58% | +4.27% / +4.13% | 14 calls, 50% |
| 1 year | 6% | 57% / 62% | +16.51% / +19.28% | 125 calls, 58% |

- Calls near results perform about the same as others at 1 month and 3 months, and somewhat worse at 1 year.
- High-confidence calls right before results are rare: too few to judge at 1 and 3 months.

---

## Pass vs red-flag thresholds

| Audit check | Result | Status |
|---|---|---|
| Purged vs unpurged | The purge cuts rank IC by 22% (1 month) and 37% (1 year) against the unpurged run | Leakage confirmed in the unpurged version. **The model is purged**, so its reported numbers are the clean ones. |
| GBDT vs linear baseline | 1 week: GBDT best. 1 month: blend beats both. 3 months and 1 year: Ridge beats GBDT. | **PASS** at 1 week and 1 month, **RED FLAG** at 3 months and 1 year |
| Signal close vs next open | Retains 87-100% at 1 week to 1 year; 56% at next day | **PASS** at 1 week and longer, **RED FLAG** at next day (already NO CALL) |
| Indian cost floor, delivery (0.25-0.35%) | 1 month, 3 months, 1 year profitable even at 0.50%. 1 week only below 0.15%. Next day never. | **PASS** at 1 month and longer, **RED FLAG** at next day and 1 week (both already NO CALL) |
| Indian cost floor, intraday (0.08-0.15%) | BUY side negative after costs for both intraday horizons | **RED FLAG** for BUY calls, which already aren't made. AVOID calls cost nothing and are kept. |
| Probability calibration | Calls at 57-63% beat NIFTY 55% (1 month), 58% (3 months), 53% (1 year). Brier skill is at or slightly below the normal-odds baseline for next day (−0.0001), 1 month (−0.0001) and 3 months (−0.0017). | **RED FLAG**: the ranking is useful, but the exact probabilities are not better than the normal odds. Treat P(beat) as a ranking and band, not a precise %. |

## Follow-up: selection alpha net of costs, and the changes made

### Selection alpha vs the equal-weight universe, net of costs (new check, section 5)

This row was added after a second review. "BUY vs NIFTY" mixes stock-picking
skill with the lift every survivor gets against the index. "Top fifth vs
average stock" is pure selection. Net of a 0.40% round trip, it is what a
stock picker actually keeps.

| Horizon | Engine | Top fifth vs average stock | Net of 0.40% round trip | Without size features, net |
|---|---|---|---|---|
| 1 week | GBDT | +0.17% (t 5.3) | **−0.23%** | — |
| 1 month | GBDT | +0.43% (t 2.9) | **+0.03%** | −0.18% |
| 3 months | **Ridge** | +1.90% (t 3.9) | **+1.50%** | +0.74% (t 2.3 before costs) |
| 1 year | GBDT | +10.44% (t 4.6) | **+10.04%** | +3.55% (t 1.9, not significant) |

The 1-month edge is about breakeven once costs are paid, and negative without
size features. The 3-month Ridge edge clears costs with and without size.

### Engine comparison, with and without size, and on non-overlapping dates

| Horizon | Engine | Rank IC (HAC t) | Top fifth vs avg (HAC t) | Non-overlapping dates: vs avg (t, n) | 2023-24 rally vs avg |
|---|---|---|---|---|---|
| 1 month | GBDT | +0.042 (3.7) | +0.43% (2.9) | +0.53% (3.1, 136) | +0.42% |
| 1 month | Ridge | +0.035 (3.1) | +0.36% (2.6) | +0.40% (2.1, 136) | +0.43% |
| 1 month | 50/50 | +0.044 (3.9) | +0.45% (3.0) | +0.45% (2.3, 136) | +0.29% |
| 1 month | GBDT, no size | +0.031 (2.5) | +0.22% (1.3) | +0.20% (0.9, 136) | +0.13% |
| 1 month | Ridge, no size | +0.027 (2.3) | +0.34% (2.4) | +0.52% (2.6, 136) | +0.18% |
| 3 months | GBDT | +0.051 (2.9) | +1.31% (3.1) | +1.30% (2.0, 52) | +2.19% |
| 3 months | **Ridge** | **+0.069 (3.1)** | **+1.90% (3.9)** | **+2.00% (3.2, 52)** | **+2.99%** |
| 3 months | 70/30 Ridge/GBDT | +0.068 (3.1) | +1.82% (3.9) | +1.65% (2.7, 52) | +2.56% |
| 3 months | 50/50 | +0.066 (3.2) | +1.64% (3.7) | +1.68% (2.4, 52) | +2.41% |
| 3 months | GBDT, no size | +0.042 (2.2) | +0.86% (1.9) | +1.02% (1.2, 52) | +1.63% |
| 3 months | Ridge, no size | +0.045 (1.9) | +1.14% (2.3) | +1.48% (2.1, 52) | +2.49% |
| 3 months | 70/30, no size | +0.046 (1.9) | +1.12% (2.3) | +1.59% (2.1, 52) | +2.11% |

- **The t-statistics already allow for overlap.** They use Newey-West with a lag equal to the label overlap: 5 at 1 month (weekly predictions), 13 at 3 months, 51 at 1 year.
- **Non-overlapping dates agree.** Spacing predictions at least one horizon apart gives the same picture: 3-month Ridge t 3.2 on 52 independent quarters.
- **Ridge beats the 70/30 and 50/50 blends at 3 months**, so it is used alone.

### Intraday AVOID as an entry gate: tested, not adopted

The rule tested: when a 3-month BUY stock also has a next-session AVOID flag,
delay the entry by one session.

| 3-month BUY band | Cases | 3-month excess, enter today | Enter one session later | Gain from waiting |
|---|---|---|---|---|
| With a next-session AVOID flag | 1,438 | +5.98% | +5.97% | −0.007% (t −0.2) |
| Without | 4,765 | +3.59% | +3.59% | +0.002% (t 0.5) |

The one-session dip the flag predicts is noise against a 3-month holding period.

### Feature pruning: not done

The importance table (section 4) was measured on July 2020 onward. Dropping
the groups that "hurt" in that window, then scoring on the same years, would be
selection on the test set. Ridge's regularisation is the honest version of
that fix. It already beats the trees at 3 months, and it is now the 3-month
engine.

### Changes applied (`quantmodel/forecast_cli.py`: `ENGINES`, `GATES`, `SECTOR_CAP`)

| Horizon | Before | Now |
|---|---|---|
| 3 months | GBDT, BUY calls | **Ridge, BUY calls.** Re-tested: PROVEN. Rank IC +0.070 (t 3.0); BUY calls +2.22% a quarter vs the average stock (t 3.4); Brier skill now positive (+0.0008). The skill was 0.104 in the first half of the test and 0.035 in the second, so it is fading. |
| 1 month | GBDT, BUY calls | **50/50 GBDT + Ridge blend, on probation: no calls, leanings only.** Re-tested on the blend: rank IC +0.042 (t 3.5), but BUY calls beat the average stock by only +0.29% (t 1.8). That fails the PROVEN rule even before the gate. The top fifth nets +0.05% after a 0.40% round trip. Skill was 0.070 in the first half of the test and 0.015 in the second. |
| 1 year | BUY calls | **Gated: no calls, leanings only.** The edge comes from size, i.e. survivorship; without size features it is not significant. |
| All BUY lists | no limit | **At most 35% from one sector**, keeping the strongest calls. |
| Output | P(beat) % | **Tier** (today's decile, 10 = top) and that decile's out-of-sample record, because the exact percentages have about zero Brier skill. |

## Second follow-up: the 3-month size tilt, and AVOID calls within the same date

Prompted by the look-back (`review`): on 27 Aug 2026 the 3-month Ridge model
put HDFC Bank, ICICI, Kotak and Bharti in tier 1, and Reliance, TCS, ITC and
SBI in tier 2. Its top tier (VEDL, Ambuja, JIO Financial, Hindalco, TMPV,
Siemens) then lagged NIFTY by 6-22% while the heavyweights led.

**The tilt is structural.** The rank correlation between the 3-month score and
traded value has been −0.4 to −0.67 every year since 2013 (−0.54 on 27 Aug).

**Without it, the edge is gone:**

| 3-month engine | Score vs traded value | Rank IC (t) | Top fifth vs avg stock (t) | Net of 0.40% | Non-overlapping (t) | Since 2024: IC | Since 2024: vs avg |
|---|---|---|---|---|---|---|---|
| Ridge (was live) | −0.51 | +0.069 (3.1) | +1.90% (3.9) | +1.50% | +2.00% (3.2) | +0.018 | +0.46% |
| Ridge, no size features | −0.17 | +0.045 (1.9) | +1.14% (2.3) | +0.74% | +1.48% (2.1) | −0.025 | +0.39% |
| Ridge, size-neutral scores | −0.04 | +0.035 (1.6) | **+0.44% (1.0)** | **+0.04%** | +0.62% (1.0) | −0.009 | +0.35% |
| Ridge no-size, size-neutral | −0.02 | +0.030 (1.3) | +0.56% (1.1) | +0.16% | +0.76% (1.0) | −0.030 | +0.33% |

- **Dropping the two size features is not enough.** Volatility and beta also proxy for size. Only removing the traded-value component from the scores themselves takes the tilt out.
- **What remains is not significant.** It is about breakeven after costs.
- **The cause can't be settled here.** In a list of today's large caps, "small beats big" is what survivorship produces. Without point-in-time membership, a real small-size premium cannot be told apart from survivorship.

**AVOID calls, measured within the same date** (AVOID band minus NEUTRAL band, same date or session):

| Horizon | Full test | Last 21 sessions |
|---|---|---|
| Next session | **−0.093%** (t −6.3, 3,599 dates; AVOID worse on 56% of dates) | −0.21% (t −0.8, 19 dates) |
| Rest of today (hourly) | −0.016% (t −1.8, 408 sessions) | +0.064% (t 0.5, 20 sessions) |

- **Next-session AVOID** separates losers on the same day.
- **Intraday AVOID** mostly reflected *which* sessions the calls fell on.

**Changes applied:**
- **3 months:** on probation, with no calls.
- **Intraday:** gated.
- **Conviction floor:** whenever a horizon earns BUY calls again, Low-confidence BUYs show as HOLD.
- **Breadth limit:** with fewer than 4 BUYs, each name takes at most 25% of the BUY sleeve, and the rest stays in NIFTYBEES.

### Where the model stands now

| Horizon | Calls |
|---|---|
| Next session | **AVOID only** (about 0.09% a session, stock-level). Best used as "don't buy this at tomorrow's open". |
| All other horizons | **None.** Leanings by tier, for information only. |

With price and volume only, and today's 74 large caps, no horizon has a BUY
edge that survives costs, survivorship and size neutrality. Two things would
change that:
1. **Point-in-time NIFTY membership.** It would show whether the size effect is real.
2. **New information.** Point-in-time fundamentals dated by their NSE filing date would give the model something prices don't already contain.

## What this means for the calls (as first assessed)

| Horizon | Calls today | After the audit |
|---|---|---|
| Rest of today, next session | AVOID only | **Keep.** BUY calls correctly blocked; AVOID calls survive costs (avoiding is free). |
| Next day, 1 week | NO CALL | **Keep NO CALL.** They fail the cost floor, and next day also fails next-open execution. |
| 1 month | BUY | **Keep, upgrade the model** to the GBDT + Ridge blend. Its edge survives without size features (t 2.5), at next-open entry, at 0.50% costs, around earnings and in every regime. |
| 3 months | BUY | **Keep, switch to Ridge or the blend.** Its edge survives without size features (t 2.2), but trees overfit here. |
| 1 year | BUY | **Downgrade to NO CALL** until a point-in-time universe is available. The edge is mostly a size effect, which in a today's-constituents universe is largely survivorship. Without it the edge is not significant. |

## Upgrades, in order of value

1. **Gate the 1-year horizon** (or drop size and liquidity features from the long horizons) until the universe is point-in-time.
2. **Blend GBDT with Ridge** for 1 month, and use Ridge or the blend for 3 months. Both are measured gains in this audit.
3. **Point-in-time NIFTY membership**, from NSE's index-change history, including stocks later dropped. This is the only real fix for survivorship.
4. **A sector cap on BUY lists**: at most 35% from one sector.
5. **Calibration:** show bands and track records rather than precise percentages, or recalibrate over longer windows, since Brier skill is about zero.
6. **Earnings blackout: not needed** on this evidence. Monitor it with `review`.

## Corrections to the external review's assumptions

- **Purging and embargo** were already in the model before this audit (section 2). The audit measured what they protect against.
- **Training and test windows** are longer than assumed:
  - training uses a rolling 8 years (10 for 1 year) of data from 2006 to 2026;
  - the test covers 2014-2026, or 2016-2025 for 1 year, which gives about 10 independent years for the 1-year horizon, not 8.
  - The point stands: 10 independent years is still a small sample for a 1-year forecast.
- **Point-in-time fundamentals:** the forecasts never used Yahoo's current fundamentals. Those appear only in the separate `rank`/`analyze` reports.
