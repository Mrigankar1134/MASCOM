# News page: notes for QA (Package F)

## Promote to shared
- **Class filter chips with icons** (`components/Feed.tsx`, `ClassChip`): `ChipToggleGroup` only takes a line swatch.
  The feed chips carry the class icon in its hue plus a count, matching `EventClassBadge`. An `icon?: ReactNode`
  on `ChipOption` would let the shared group do this.
- **`splitSummary`, `safeLink`, `linkKind`** (`lib.ts`): the Overview "Latest filings" card shows the raw NSE summary.
  The same subject / text split would make it scan better there too.
- **Clamp with a "More" toggle that appears only when the text is cut** (`Summary` in `components/Feed.tsx`).

## Shared bugs / wishes
- **`ColumnChart.highlightLabel`**: the "Dec to date" tag is drawn beside a short last column, so it covers the taller
  columns left of it (visible in the kit screenshot too). The News chart therefore does not pass `highlightLabel`;
  it keeps `highlightX` (lighter column) and names it in the legend row ("Lighter column: Dec to date"), the caption,
  the tooltip header and the data table. If the tag is moved into the top margin, switch the label back on.
- **`ColumnChart.hideXAxis`** removes the baseline as well as the tick labels, so the upper row of the small
  multiples lost its zero line and its "0" tick. Both rows keep their axis instead; the upper one formats its ticks
  to an empty string. A `hideXTicks` option would be cleaner.
- **Counts differ between files**: `research.events` says 714 positive catalysts and 4,751 earnings filings;
  `news.monthly` sums to 386 and 4,771. Hard vetoes (37) and negative catalysts (22) agree. The page only shows
  numbers from news.json, so nothing contradicts itself here, but the Research page shows the other pair.

## Deviations from PLAN.md 6.7 (all deliberate)
- **Four KPIs, not three**: "Hard vetoes · 21 days" was added (the one class that acts). It also keeps the 2×2 grid
  whole on mobile.
- **A panel "On today's plan"** above "What each class does": the flags the sheet carries on plan stocks
  (`plan.orders[].flag`), each a button that narrows the feed to that ticker.
- **Feed height**: on ≥1024px the feed scrolls inside its card (all 75 items are in the DOM; filters and day headers
  stay in view) and takes the height of the side column. Below 1024px it is part of the page and the first view stops
  at whole days once 20 filings are shown, with "Show all 75 filings"; any filter shows every match.
- **Search** matches tickers, and the filing text once the query has four letters; a query that is exactly a ticker
  shows that stock only (so "LT" is not every "result").
- **"21 days"** is computed from the first and last item in `recent` (inclusive days), not hard-coded.
- **Small multiples** are 100px tall each (72px plot + the axis band) rather than 72px, see `hideXAxis` above.
- When news.json fails, the page keeps the static "What each class does" panel beside the error.
