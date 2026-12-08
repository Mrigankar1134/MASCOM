# Universe page: notes for QA (Package F)

## Promote to shared

- **Container-width column sets** (`universe/components/Screener.tsx`): same need as the Plan blotter. The full table with return bars needs 1,056px; the card is 726px at a 1024px viewport (sidebar). The screener swaps `BarCell` for plain signed numbers below 1,066px, drops `#` and `Liq` below 856px and `Vol` below 752px. See the `hideBelowWidth` suggestion in `plan/NOTES.md`.
- **`Ret`**: a signed return as coloured mono text (sign + colour), used where `BarCell` does not fit. Could be `BarCell compact`.
- **`SectorFilter`**: a checkbox list in a `Popover` with counts, "n selected" and Clear. A shared `CheckboxList` (or `MultiSelect`) would serve the News class filter too.
- **Tier scale legend** (ten swatches, "Tier 1 … 10") in the table footer: the same ramp as `TierBadge`; could be exported beside it as `TierScale`.

## Shared bugs

- **`DataTable` has no sort control in `mobileCard` mode** (no header). The card view here sorts the rows itself with a native `<select>` and passes them pre-sorted (no `initialSort`).
- **`DataTable` keeps its sort when `columns` change.** Switching the mobile column set would leave the rows sorted by a column that is no longer visible, with no header showing it. The screener remounts the table per set (`key`) so each set starts at "Score, best first".
- **`DataTable` dense rows (36px) are exactly as tall as a two-line `TickerCell`** (20 + 16px), so the text touches the row borders. The screener adds `py-0.5` to the cell content (rows are 40px).

- **`Popover` title is `text-fg-3` on `surface-3`**: 4.42:1 in the dark theme (axe: serious). `SectorFilter` therefore builds its popover from Radix directly with the same `qm-pop pop` classes and an `fg-2` title. Fixing the shared title colour lets it go back to `Popover`. (Same issue for `Sheet`'s description: see `plan/NOTES.md`.)

## Deviations from PLAN.md 6.3 (deliberate)

- **Mobile has four views, not three**: Signal / Returns / Risk column sets (as planned, sortable by header) plus **Cards**, which shows every field for each stock with a "Sort by" select. The lead's brief asked for a card mode; the plan asked for column sets; both are there. Default is Signal.
- **Return columns are plain signed numbers (no bars) on mobile** and on cards narrower than 1,066px: three `BarCell`s do not fit beside the ticker.
- **Extra chart "The plan by tier"** beside "Top tiers by sector": how many of each tier's ten stocks the plan holds after today's orders (the plan join). Hidden when plan.json is unavailable; the sector chart then takes the full width.
- **"Top tiers by sector" bars are on a 0–100% scale** (`max={1}`), so a bar is the literal share; no row is emphasised (three sectors tie at the top).
- **Table height** is `max(480px, 100dvh − 260px)` on desktop and `max(420px, 100dvh − 200px)` on mobile, so short viewports still show a useful number of rows.
- **Footnote** counts (100 / 82) are computed from the data, and it sits in the table footer with the tier scale.
- If plan.json fails, a neutral callout says the "In plan" marks and filter are hidden; everything else works.

## Checked

- 182 rows; "100 most traded" gives exactly 100; "Top tiers 8–10" gives 30; filters combine; "Showing n of 182" is `aria-live`; "Clear filters" appears when any filter is on; empty state has its own Clear button.
- Every column sorts both ways with nulls last (checked each header twice).
- Mobile: Signal, Returns, Risk and Cards views; no page-level horizontal scroll at 390px.
- plan.json aborted: page renders without the join. universe.json aborted: error state with Retry.
