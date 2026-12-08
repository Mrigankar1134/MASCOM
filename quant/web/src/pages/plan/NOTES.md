# Plan page: notes for QA (Package F)

## Promote to shared

- **`readFlag` (`plan/lib.tsx`)**: a wider version of `parseFlag` in `@/lib/ticker`. See "Shared bugs" below. If promoted, the News and Overview pages get the same class badges for veto and negative-filing flags.
- **`StockCell` (`plan/components/Cells.tsx`)**: `TickerCell` plus a tax-note mark. A plain note shows a small document icon with the note in a tooltip; a note with a bold warning (`**tax cliff: …**`) shows a warn badge with the warning's headline ("Tax cliff"). Could become a `note?: string` prop on `TickerCell`.
- **`DriverPair` (`plan/components/Cells.tsx`)**: compact `DriverChips` with short group names ("Momentum", "Reversal", "Volatility", "Liquidity", "Today's bar", "Market"); the full name stays in `title`, for screen readers, and in the "Why" sheet. Could become `DriverChips compact`.
- **`RiskBars` (`plan/components/RiskBars.tsx`)**: `HBarList` for two measures: bar + tick on one scale, with both numbers printed in labelled columns ("Risk", "Weight"). `HBarList` prints only the bar's value; its tick has no value label and only a `title` of "Weight".
- **`WeightCell`**: weight with a thin bar scaled to the column maximum (accent; muted when the target rounds to zero shares).
- **Container-width column sets** (`OrdersBlotter`, and `Screener` on the Universe page): `DataTable.hideBelow` works on the viewport, but the sidebar takes 232px, so at a 1024px viewport the card is only 726px wide. Both tables choose their columns from the measured card width (`useElementSize`). A `hideBelowWidth?: number` on `Column` (container width) in `DataTable` would replace this local logic.
- **`buildGates` (`plan/components/StatusGate.tsx`)**: the detailed twin of `buildChecks` in the Overview page (adds the crash-risk row, names the failing stocks, says what a failure does). One shared builder would keep the two pages in step.

## Shared bugs

- **`parseFlag` (`@/lib/ticker`) misses two producer formats.** `news.guardrails` writes `"HARD_VETO, review before holding: …"` (comma, not colon) and `"Negative filing (flag only): …"`; `sheet.py` can then append `" 5% price band"`, a surveillance note, or `"… (flag only)"`. `parseFlag` only matches `CLASS: `, so a hard veto, the one flag that matters most, renders as a neutral flag. `readFlag` handles all three and falls back to neutral.
- **Flag summaries are cut at 90 characters by the producer** (`summary[:90]`), mid-word. `readFlag` adds an ellipsis when the summary is exactly 90 characters and does not end a sentence. The proper fix is in the producer (cut on a word boundary and add the ellipsis there).
- **`HBarList` tick** has no value label or tooltip text (only `title="Weight"`), so the second measure is reachable only through "View data".
- **`Sheet` and `Popover` put `text-fg-3` on `surface-3`**: in the dark theme that is 4.42:1 (axe: serious, needs 4.5:1). It hits `Sheet`'s `description` and `Popover`'s title overline. The "Why" sheet therefore passes no `description` (the same line is rendered in the body in `fg-2`) and uses `fg-2` for all secondary text. In the light theme `fg-3` on `surface-2` is 4.43:1, the same problem for any small text on an inset tile.
- **`Sheet` body is a scroll region with no focusable content** (axe: `scrollable-region-focusable`). The "Why" sheet has Previous / Next buttons inside the body, which satisfies it; a sheet with plain text would fail. `tabIndex={0}` on the body would fix it for every caller.
- **`Segmented` options take a string label**, so a count cannot be styled apart from the word ("All 31"). `Tabs` has a `count` prop; `Segmented` could take one too.

## Deviations from PLAN.md 6.2 (deliberate)

- **Blotter columns depend on the card width.** All eleven columns need about 1,240px; the card is 1,142px at a 1440px viewport. Order of arrival: Action, Stock, Qty, Limit band, Weight, Tier (always) → z (800px) → Cost (866) → Why (1,072) → Risk (1,136) → Ref price (1,240) → Notes (1,500, and only if any order has a note). So at 1440px the reference price is the one column not shown: the limit band already brackets it, and it is in the "Why" sheet and the CSV. No horizontal scroll at any width from 768px up.
- **Notes column** appears only when at least one order has a note (today all 31 are empty, so a column of dashes was dropped). Notes are never hidden: note mark beside the ticker, full text in the "Why" sheet, in the mobile card and in the CSV. The table footer says "No tax or lot notes on today's orders." when there are none.
- **"Est. cost" header is "Cost"** (tooltip: "Estimated at 0.20% of the order value") to save 28px.
- **Risk share vs weight** uses the local `RiskBars` instead of `HBarList` so the weight is printed, not only drawn.
- **Sector weights** rows carry a sub-line "n stocks" (count of positions held in the sector).
- **Guardrail audit** is a hand-written semantic `<table>` (not `DataTable`): no sorting is wanted, and the limit text must be allowed to wrap. Below 620px of card width it becomes a two-line list.
- **Copy orders** writes 29 tab-separated lines with no header row (acceptance: "29 TSV rows").
- **"Why" sheet** has Previous / Next buttons ("3 of 31") to step through the listed lines while placing orders.
- **Additions**: "Status gate" card (data, model and crash-guard checks with the failing stocks named), totals line in the blotter footer, "Before you trade" caveats card, the assumed-account callout, and a designed empty state when the sheet has no lines (PAUSED).
- **"Held mainly to balance risk…"** reads "Wanted mainly…" for a below-one-share row (nothing is held).

## Checked

- Blotter: 31 rows; default order SELL/TRIM/BUY/ADD/HOLD then weight; filters 31/29/2; APOLLOHOSP and TVSMOTOR show "Below one share" with the tooltip; no `.NS` anywhere.
- Flags on ETERNAL, GRASIM, TECHM, UNIONBANK with tooltips; "Why" sheet opens by click, Enter and Space; Esc closes.
- Copy orders: 29 lines on the clipboard, button reads "Copied" for 2s; CSV downloads as `quantmodel-orders-2026-12-08.csv` (31 rows + header).
- Mocked plan.json (Playwright `route.fulfill`): PAUSED with reasons and no orders; HALF-SIZE with SELL/TRIM/ADD, notes, a tax-cliff warning, tax ideas, realised gains, a failing guardrail, bands, surveillance and mismatches; sheet-never-ran file; no orders today; plan.json aborted.
