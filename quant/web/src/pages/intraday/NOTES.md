# Intraday page: notes for QA (Package F)

## Promote to shared

- **`components/VariantsCompared.tsx` (`Measure` rows)**: a variant of `HBarList` with two measures per row (IC and
  the daily top-minus-bottom spread), each on its own zero-based scale, and labels that wrap. The shared `HBarList`
  truncates labels at 15rem with no title, which cut "Sector-relative + conviction (current)".

## Shared bugs and limits

- `TimeSeriesChart.endLabelFormat` and `tooltipFormat` get the value only, not the series key. The plan wanted
  "+20.0%" for the spread and "37.5%" for the cost line; with one formatter both are unsigned ("20.0%", "37.5%").
  Passing the key as a second argument would fix it.
- `TimeSeriesChart.refLines[].label` sits inside the plot at the right end. On a narrow plot the "Mean 0.048" label
  landed on the 20-day line, so the label is shown from 1024px only and the caption names the mean. A
  `labelPosition: 'none'` below a width, or automatic hiding on narrow plots, would be cleaner.
- `KpiCard`: label and caveat badge wrap by content width, so cards in one row misalign when only some wrap. The four
  labels here are short enough to behave alike at every width; reserving two lines in the component would remove the
  constraint.
- `ColumnChart`: with 2.5-step ticks a two-decimal `yFormat` rounds 0.025 to "0.03". `SnapshotIc` chooses its own
  ticks on a step that prints exactly.

## Deviations from the plan

- **KPIs:** shorter labels ("Rank correlation", "Days above zero", "Daily spread", "Round-trip cost"). The first
  three carry a "Backtest" badge because `tracker.current` and `tracker.comparison` come from the session replay
  (`backtest_records_*`); the cost floor carries "Assumed" because it is a fixed 0.15% in the exporter.
- **Charts carry the "Backtest" badge** for the same reason, and the Live days card says so in its empty state.
- **Variants compared:** local two-measure list instead of `HBarList` (see above). The "(current)" marker in the label
  becomes a "Current" badge.
- **Daily IC:** the columns use a 62% tint of `--chart-muted` so the 20-day line stays readable; the y axis is pinned
  to tenths around the data.
- **IC by snapshot:** the title "Later snapshots predict the close better" is used only when the last third of
  snapshots averages above the first third; otherwise it reads "IC by snapshot time". Three decimals on desktop, two
  below 1024px where the direct labels would touch the neighbouring columns.
- **Schedule:** each step gets one explanatory line chosen by keyword (train, predict, compare); the time and the
  step text are from `tracker.schedule`.
- **Page callout:** the fixed `HONESTY_COPY.intraday` text, followed by one sentence with the daily spread and the
  cost floor from the data.
