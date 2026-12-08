# Performance page: notes for QA (Package F)

Owner: Package C. Everything here lives in `src/pages/performance/**`; no shared file was edited.

## Deviations from PLAN.md 6.4 (deliberate)

- **Range selector is All / 10Y / 5Y / 3Y / Since ETF** (the brief asked for "since ETF" in place of 1Y).
  The Since ETF option disappears if `since_etf.start` is missing.
- **"All" is not rebased.** The first weekly close is 0.9846, so rebasing would print ₹14.76 instead of the
  ₹14.54 the summary and the Overview teaser show. Only the shorter ranges are rebased to ₹1.
- **Range and series chips sit in one row above both charts** (dataviz rule: filters scope everything below
  them, never inside one card). Log / Linear stays in the growth card because it only affects that chart.
- **Four headline tiles, not three**: "Worst fall" (`summary.plan.max_drawdown`) was added so the risk figure
  sits beside the return figures, and so the row is 2 × 2 on a phone.
- **Honesty layer is a three-point callout**, not the two notes verbatim: survivorship (the rate is read out
  of `notes[1]` by regex, never typed in), the computed gap to the Momentum 30 replica after tax, and
  `notes[0]`. It still uses the shared `Callout`.
- **Summary table adds a "Lost to tax" column** (`cagr_pre_tax − cagr_after_tax`, in points) and a sub-line
  per row ("Backtest on today's stock list" / "Real fund"). On phones it uses `mobileCard` (every figure
  visible) instead of three columns plus `renderExpanded`.
- **Drawdown annotation** is a dot at the plan's low plus a hairline at that depth with a haloed label at the
  emptier edge, instead of a label beside the dot: beside the dot it collided with other lines on the
  shorter ranges (see "Promote to shared").
- **Since-ETF chart uses the short strategy labels** (`STRATEGY_META`) for lines, legend and end labels; the
  long `since_etf.labels` are used as column headers in "View data". Beside the chart there is a "Where ₹1
  ended" card that splits real funds from backtests.
- **Year by year, "Minus NIFTYBEES"** prints bare signed points ("+31"), not "%": a difference of two returns
  is in percentage points. On a phone the grid opens scrolled to the latest years.

## Data findings worth knowing

- `since_etf.plan` and `since_etf.ew100` are **fresh runs started from cash on 1 Sep 2022** (see
  `webexport.py`), so they do not equal the growth block rebased at the same date (plan ₹2.23 vs ₹2.26).
  The side card says so in one sentence.
- Over the same weeks the **Momentum 30 replica made ₹1.94 while the real ETF made ₹1.61**. The page states
  this as a "Replica check". It is the most concrete evidence on the page that replicas flatter.
- `since_etf` is rebased at its first weekly close (2 Sep 2022), not at `start` (1 Sep 2022); the subtitle
  uses the first date in the series.

## Promote to shared

- `TimeSeriesChart.points[].label`: add the same surface halo that `REF_LABEL` gives reference-line labels
  (`stroke: var(--surface-1)`, `paintOrder: stroke`). Without it a point label is unreadable where lines cross.
- `TimeSeriesChart`: on narrow plots the 2.5px emphasis line turns a spiky series (drawdown) into a solid
  block. Consider dropping emphasis to 1.5–2px under `NARROW`. Worked around locally with `useIsSm()`.
- `logTicks()` in `chartFormat.ts`: for a range spanning less than about one 1-2-5 step it returns two ticks.
  The local finer ladder (`0.8, 1, 1.25, 1.5, 2, 2.5, 3 …`) in `GrowthDrawdown.tsx` could move there.
- `HeatGrid`: export the `tint()` rule or add a `scaleKey` prop (a local copy draws the key under the grid),
  and add `startAtEnd` so a time grid opens on the latest columns on narrow screens.
- `lib/series.ts`: `yearEndRows`, `quarterEndRows`, `minPoint` from `performance/lib.ts` are generic.
- `Range` in `lib/series.ts` has no "since a date" member; `performance/lib.ts` has `PerfRange` + `startOfRange`.

## Shared bugs

- `ChartCard` "View data" formats integer cells with `fmtNum(v, 0)`, which applies Indian digit grouping:
  a numeric year column prints as "2,026". This page passes years and dates as strings. The Kit's growth
  table (`year` as a number) is affected.
- `ChartCard` passes `height` only as a min-height from `sm` up; nothing to fix, but a chart that sets its own
  `height` must pass the same number to both.

## Checked

- `npm run typecheck`, `npm run build` green.
- 1440 and 390, dark and light; tooltip hover; all five ranges; log and linear; six series on; "View data"
  on every chart; "Minus NIFTYBEES"; a `--fast` export (no `optimiser` / `old_plan`) via request interception.
- axe-core on `<main>`: 0 violations in both themes at both widths. No horizontal page scroll at 390.
