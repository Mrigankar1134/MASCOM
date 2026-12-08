# Research page: notes for QA (Package F)

## Promote to shared

- **`components/LadderChart.tsx`**: a variant of the shared `Dumbbell`. Same marks (hollow dot, filled dot,
  connector), but laid out as a real `<table>` with value columns beside the plot (raw, size-neutral, IC, each with
  its t-statistic, and a diverging size-tilt mini bar), grouped rows with a group heading, and tick gridlines that run
  through the rows. Below 760px of container width it becomes a labelled list. The shared `Dumbbell` could take
  `groups` and `columns` props and replace it.
- **`components/tidy.ts` `tidy()`**: typographic fixes for producer strings (`-37.1%` to a true minus, `46-200` to an
  en dash, `2.4x` and `VWAP x volume` to `×`). Used for verdict, robustness and rule text. A better home is
  `lib/format`, or the producer could write these characters itself.
- **`TailCompare` in `components/EventStudy.tsx`**: two thin bars on one scale with both values printed ("13.5%"
  against "6.5% others"). A candidate for `components/charts` beside `BarCell`.

## Shared bugs and limits

- `ColumnChart.labelLastAndExtremes` labels the last, highest and lowest column. Plan 6.5 also wanted the first year
  (2013) labelled; there is no prop for that, so the chart labels 2020 (18%) and 2026 (43%) only.
- `ColumnChart` default x ticks (`preserveStartEnd`) drop the tick next to the last one on narrow plots (2023 went
  missing at 390px). Worked around with explicit `xTicks`, counted back from the latest year.
- `EventClassBadge` renders an unknown class as a no-wrap badge. "Block-sale overhang ≥0.5% mcap" is too long for a
  table column, so `EventStudy` overrides it with `h-auto! whitespace-normal!`. A `wrap` prop would be cleaner.
- `ChartCard` header: on a narrow card the "View data" button wraps under the subtitle (Account size card at 4/12).
  It looks acceptable, but a compact icon-only variant would be tidier.
- **Screenshots:** a Playwright full-page screenshot changes the viewport for a moment (a `resize` and a
  `matchMedia` change fire). Any `Reveal` or `StaggerGroup` inside an element whose `display` switches at a breakpoint
  replays its entrance and is captured half-faded. The verdict board therefore keeps its one `Reveal` outside the
  CSS-switched layouts. For the QA script, `page.screenshot({ animations: 'disabled' })` avoids the problem everywhere.

## Deviations from the plan

- **Variant ladder:** built on the local `LadderChart`. Added a three-step summary above the plot (highest raw edge,
  the same variant with the tilt removed, the current model), all computed from the ladder rows. Rows are grouped as
  "Before the size tilt was removed", "Current model" and "Tested since"; the current row is the one whose description
  contains "(current)", with `v3` as the fallback. The Raw column also shows its t-statistic.
- **Verdicts:** four columns from 1280px, two from 768px, an accordion (Radix Collapsible, first area open) below.
  Both layouts are in the DOM and switched in CSS. A filter that empties a column shows a quiet placeholder so the
  columns do not jump.
- **Robustness callout at the top:** uses the fixed `HONESTY_COPY` texts (momentum, survivorship) inside one `Callout`
  rather than two nested `HonestyNote` boxes; `research.notes` is the source line.
- **Survivorship:** the examples for the first and the latest year are printed under the chart, so they do not depend
  on hover. The caption adds the reading from `docs/ROBUSTNESS.md`: early gaps are merged or delisted companies, the
  latest gaps are mostly recent listings the hand-made list lacks.
- **Event study:** not sortable (five rows, file order is the order of the study). "Already gone" and "5 days after"
  are plain signed numbers; the tail column has the two-bar comparison. The 8/4 split with Account size starts at
  1360px; below that the two cards stack. Below 768px each row is a card.
- **Account size:** the caption adds each account's gap to "Unlimited" in points, computed from the data.
