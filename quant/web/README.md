# quantmodel web

A static single-page site for the quantmodel research system (NSE India). It reads seven JSON files
that the server rebuilds every evening and shows today's sheet, the evidence behind it and the state
of the system. It is research output, not investment advice, and it never places orders.

The 3-month engine is in **research mode**: on NSE's point-in-time universe (delisted companies
included) it did not beat a NIFTY 200 Momentum 30 fund after tax, so its orders are paper-tracked and
the default allocation is the fund. The site says so first, on every page (see [Pages](#pages)).

The original design and build plan is in [`PLAN.md`](./PLAN.md). Its design system, shared components
and rules still apply; its page list (eight pages) is superseded by the five described here.

## Pages

Five destinations (`src/app/routes.ts`), in the sidebar on desktop and the bottom bar on a phone:

| Page | Hash | What is on it |
|---|---|---|
| **Today** | `#/` | One status strip (Mode, Sheet, Regime, Guardrails, Data checks: each pill opens the numbers behind it), the default allocation in one line, the tradebook drop zone, one KPI row, the orders, then the gate, recent imports, portfolio shape, the guardrail audit and tax ideas. |
| **Universe** | `#/universe` | Every stock with one rank column (`#3 · top 10%`); tier and z are in the row's detail. |
| **Evidence** | `#/evidence`, `#/evidence/research` | Two tabs. **Performance** opens on the point-in-time view (`performance.pit`); "Today's list (survivor view)" shows the old numbers with the survivorship caveat and the real-ETF chart. **Research** opens with "What is running" (`research.active_rules`), then what was adopted; rejected and flag-only experiments are in a table that starts closed. |
| **Live signals** | `#/signals`, `#/signals/news` | Two tabs. **Intraday**: the tracker. **News**: one row per disclosure (repeats fold under "+N related filings"), opening on "In plan & actionable" (plan stocks, plus hard vetoes and catalysts on any stock) with "All material filings" one click away. |
| **System** | `#/system` | Jobs, data freshness, horizons. |

- **Old links keep working.** `#/plan` → `#/#orders` (Today, scrolled to the orders), `#/performance` →
  `#/evidence/performance`, `#/research` → `#/evidence/research`, `#/intraday` → `#/signals/intraday`,
  `#/news` → `#/signals/news` (`src/app/redirects.ts`). An unknown hash lands on Today.
- **Tabs are addresses** (`src/app/RouteTabs.tsx`): a tab can be linked and bookmarked, Back returns to
  the previous tab, and each tab's code is its own chunk.
- **Mode, not "Active".** `plan.mode` decides the amber "Research (paper)" or the green "Live" pill
  (top bar and Today); only the literal value `"live"` reads as live. `plan.status` (Active / Half size
  / Paused) is shown as "Sheet": the state of the sheet's data and of the market regime, never an
  instruction to trade.
- **Orders in plain words.** "Why" says what each feature group did to the score ("Trend helps",
  "Risk profile hurts": the contribution, never the level; `src/lib/drivers.ts`). "Action" is a short
  tag from `order.timing.advice` with the full sentence on hover and in the row's sheet
  (`timingTag` in `src/pages/today/lib.tsx`).

### Tradebook import (the site's only write)

The "No holdings yet" note on Today is a drop zone, and "Import tradebook" (in the Recent imports card,
and in the page header once holdings exist) opens the same sheet. A `.csv` or `.pdf` up to
`meta.trades_sync.max_bytes` is accepted.

1. A CSV is read **in the browser** (`src/lib/tradebook.ts`): the number of trades and the header found
   for each of date, symbol, side, quantity and price. If a column is missing the sheet says which, in
   plain words, and the file cannot be sent. A PDF has no preview (the server reads it).
2. On confirm the file is sent with one request:
   `fetch(meta.trades_sync.upload_path + safeName, { method: 'PUT', body: file })`. The URL is relative
   to the site (`upload/trades/…`), so it works at the site root and under a sub-path, on the same origin
   and with the browser's basic-auth credentials. A folder on another origin is refused.
   `safeName` is `web-YYYYMMDD-HHMMSS-<original name>` in IST, reduced to `[A-Za-z0-9._-]`, at most 80
   characters, extension kept.
3. The result is shown as it came: "Received. It is applied to your holdings within 10 minutes and this
   page refreshes after it", or the HTTP status. After a success the site re-reads `meta.json` and
   `plan.json` once a minute (for up to 12 minutes) until the import shows up.
4. `meta.trades_sync.recent` is listed as "Recent imports" (applied, or failed with the server's reason).

The server must accept `PUT` under `upload/trades/` (nginx, outside this folder). When `meta.json` has
no `trades_sync` block the note is only a note and no upload control is drawn. Nothing else on the site
writes: `npm run smoke` and `npm run resilience` fail if loading any page sends a non-GET request.

## Requirements

- Node 22.22 or newer (`engines` in `package.json`).
- Run every npm command from this folder (`quant/web`). Never run npm at the repository root: the root
  holds an unrelated Next.js app.

## Commands

| Command | What it does |
|---|---|
| `npm ci` | Installs the locked dependencies. Set `PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1` to skip browser downloads. |
| `npm run dev` | Vite dev server on http://localhost:5173. |
| `npm run typecheck` | `tsc --noEmit` for the app and for `vite.config.ts`. |
| `npm test` | Vitest: formatters, date parsing, series helpers, chart ticks, the flag parser, text helpers, driver labels, order timing tags, the upload file name and CSV column detection, filing groups, ranks, redirects. |
| `npm run build` | Type-checks, then builds to `dist/`. |
| `npm run preview` | Serves `dist/` on http://localhost:4173. |
| `npm run qa` | Tests, build and every QA script below, in order. |

QA scripts (each needs a fresh `npm run build`; see [QA](#qa)):

| Command | What it checks |
|---|---|
| `npm run budget` | Gzip sizes against the bundle budgets; the entry chunk must not contain Recharts. |
| `npm run shots` | 28 full-page screenshots (7 views: five pages, with both tabs of Evidence and Live signals; 1440 and 390 wide; light and dark) plus 14 first-screen phone shots. Fails on console errors, failed requests, page overflow or a missing `h1`. |
| `npm run a11y` | axe-core on every view, both themes, both widths, plus the overlays (order sheet, status popovers, tradebook import), toggled states and data tables. Fails on serious or critical findings. |
| `npm run audit` | No horizontal page scroll from 360 to 1440px, 40px tap targets on a phone, a visible focus ring on every tab stop. |
| `npm run resilience` | Each JSON file blocked in turn, producer variants (an export from before the redesign, live mode, `--fast`, PAUSED, HALF-SIZE, no sheet, empty news, empty tracker), old links, the default theme, the tradebook import, reduced motion, unknown route. |
| `npm run smoke` | The built files behind a plain static server with the production security headers, at the site root and under a sub-path; loading pages must send only GET requests. |

## Data

`public/data/*.json` is written by `python -m quantmodel web-export` (`quantmodel/webexport.py`).
The files are owned by the producer: nobody edits them by hand.

| File | Feeds | Rebuilt |
|---|---|---|
| `meta.json` | Shell (freshness, disclaimer), tradebook import (`trades_sync`), System | Every evening |
| `plan.json` | Top-bar mode, Today, Universe join, News join | Every evening |
| `universe.json` | Universe | Every evening |
| `tracker.json` | Live signals: Intraday | Every evening |
| `news.json` | Live signals: News | Every evening |
| `performance.json` | Evidence: Performance (`pit` first, top-level fields as the survivor view) | When the research is re-run |
| `research.json` | Evidence: Research | When the research is re-run |

Fields added with the redesign are optional in the types and filled in by `normalize.ts`, so an older
file still renders: no `plan.mode` reads as research; no `performance.pit` shows the survivor view with
its caveat; no `research.active_rules` hides "What is running"; filings without `group` each stand alone;
no `meta.trades_sync` hides the upload.

The app fetches `./data/<name>.json` with `cache: 'no-cache'`, so a refreshed file shows up on the next
page load without a rebuild. Types are in `src/data/types.ts`; `src/data/normalize.ts` fills in missing
optional collections so pages can iterate safely. Every page keeps working when a file is missing: the
section that needs it shows an error state with Retry, the rest of the page renders.

## Deploy

The target is nginx on the EC2 server, serving `dist/` at the site root (`/var/www/quantmodel`) over
HTTPS behind a password. The configuration lives in `quant/deploy/aws/web/` (`nginx-quantmodel.conf`,
`headers.conf`, `setup-web.sh`) and the jobs in `quant/deploy/aws/run.sh`.

1. `npm ci && npm run build` (or `npm run qa` to check the build as well).
2. Pack the **contents** of `dist/` (so `index.html` is at the top of the archive) and upload it:
   `tar -czf web.tar.gz -C dist . && aws s3 cp web.tar.gz s3://$QUANTMODEL_S3_BUCKET/code/web.tar.gz`
3. On the server: `quantmodel-run web-deploy`. It unpacks the archive, syncs it into
   `/var/www/quantmodel/` with `rsync --delete`, then runs `web-export --daily` to write fresh data.

Things to know:

- **Keep `data/` in the archive.** `web-deploy` deletes everything that is not in the archive and then
  rebuilds only the five daily files. `performance.json` and `research.json` on the server are the
  copies that shipped in `dist/data/` (from `public/data/` at build time). After a research re-run,
  refresh `public/data/` (`python -m quantmodel web-export`) before building, or run `web-export`
  without `--daily` on the server with `QUANTMODEL_WEB_DATA=/var/www/quantmodel/data`.
- **Nightly refresh.** `quantmodel-run web` (cron, 20:40 IST, every day) overwrites
  `/var/www/quantmodel/data/*.json` in place. No rebuild and no deploy is needed; the site picks the
  files up on the next page load.
- **Cache headers** (already in `nginx-quantmodel.conf`): `/data/` is `Cache-Control: no-cache`,
  `/assets/` is `public, max-age=31536000, immutable` (the file names are content-hashed).
  `index.html` falls under `location /`, which sets no `Cache-Control`; browsers revalidate it with
  `ETag` / `Last-Modified`, but `add_header Cache-Control "no-cache" always;` there would make a new
  build show up at once for everyone.
- **Compression.** The site config does not turn gzip on for scripts, styles or JSON (stock nginx
  compresses `text/html` only). Without it the browser downloads about 900 KB of JavaScript instead of
  about 270 KB. Recommended in the `server` block:
  `gzip on; gzip_types text/css application/javascript application/json image/svg+xml; gzip_min_length 1024;`
- **Content-Security-Policy.** The policy in `headers.conf` (`script-src 'self' 'unsafe-inline'`,
  `style-src 'self' 'unsafe-inline'`, `connect-src 'self'`, `font-src 'self' data:`) is enough: the
  site loads nothing from another origin, and the only inline script is the six-line theme script in
  `index.html`. If `'unsafe-inline'` is ever dropped from `script-src`, add a hash for that script;
  without it the theme choice is still applied, but after first paint. `npm run smoke` serves the build
  with the policy from `headers.conf` and fails on any violation.
- **Location-independent.** The build uses `base: './'`, hash routes and `./data/*.json`, so the same
  `dist/` also works from a sub-path or a bucket. `try_files … /index.html` is not needed by the app
  (routes live in the hash), though it does no harm.

## Structure

```
src/
  app/          shell: router (hash, lazy routes, old-link redirects), route tabs, sidebar, top bar, mobile nav, footer, theme
  styles/       tokens.css (the only place colours are defined), index.css (Tailwind v4 theme map), base.css
  data/         types, loaders (module-level cache), useData / useDataAll, normalize, constants
  lib/          format (₹, lakh/crore, signed %), dates (IST stamps), text (tidy, splitSummary),
                ticker (bare, parseFlag), drivers (plain-English "why"), tradebook (upload name, CSV check),
                series, sort, csv, stats, hooks
  components/
    ui/         primitives: Page, Section, Card, KpiCard, Badge, Tabs, Segmented, DataTable, states, ...
    charts/     pure SVG/HTML charts: ChartCard, MiniLine, HBarList, Dumbbell, HeatGrid, BarCell, ...
    charts/recharts/   TimeSeriesChart, ColumnChart, ChartTooltip (Recharts; loaded only on chart pages)
    domain/     ModePill, StatusPill, ActionBadge, TierBadge, EventClassBadge, FlagMark, HonestyNote, ...
  pages/        today, universe, evidence (tabs: performance, research), signals (tabs: intraday, news),
                system, kit; each `index.tsx` default-exports a component with no props
scripts/        QA: screenshots, a11y, audit, resilience, smoke, budget, states (+ lib.mjs, tiles.py)
```

Rules that keep the site consistent:

- Colours come from tokens and Tailwind utilities (`bg-surface-1`, `text-fg-2`, `border-line`,
  `var(--s-plan)` in SVG). No hex literals outside `tokens.css`, no `dark:` variants.
- Numbers and dates go through `@/lib/format` and `@/lib/dates`. Tickers go through `bare()`.
  Text written by the producer goes through `tidy()` (true minus, en dash in ranges, `×`).
- A flag string from the sheet is read with `parseFlag()` / `readFlag()` in `@/lib/ticker`, nowhere else.
  It knows the three producer shapes (`CLASS: …`, `HARD_VETO, review before holding: …`,
  `Negative filing (flag only): …`); anything else is a neutral flag.
- Every chart sits in a `ChartCard` with a `summary` sentence and a data `table`.
- Every data section goes through `DataBoundary`, so one failed file never blanks a page.
- The shell must not import `@/components/charts/recharts`: Recharts stays out of the entry chunk
  (`npm run budget` checks it). Only the chart tabs (Evidence, Live signals) load it.
- A control drawn smaller than 40px takes the `tap` class: on touch screens its tappable area grows to
  40 × 40 without changing how it looks. `Button`, `Segmented`, chips, `ExternalLinkA`, the "View data"
  button and sortable table headers already carry it.
- `cn()` is `clsx`: it does not merge conflicting utilities. Override a component's size with an
  important modifier (`h-auto!`) or a prop, not by appending a second utility.

## Component kit

`#/_kit` (`src/pages/kit/Kit.tsx`) renders every shared component with real data. It exists in `npm run dev` only. To include it
in a production build for screenshots, build with `VITE_KIT=1 npm run build`.

## Theme

Light is the default. The toggle stores the choice in `localStorage['qm-theme']`; a small inline script
in `index.html` applies a stored choice before first paint, so there is no flash on reload. `--fg-3`, the quietest
text colour, is set so that it passes WCAG AA (4.5:1) on every surface in both themes, including
popovers and inset tiles.

Entrance motion (`Reveal`, `StaggerGroup`) is CSS-only: no animation library is installed. Under
`prefers-reduced-motion` entrances fade without moving and sheets open without sliding.

## Bundle budgets (gzip)

From `npm run budget` on the current build (1 KB = 1,024 bytes). The budgets are unchanged.

| Chunk | Budget | Now |
|---|---|---|
| Entry JS | 150 KB | 132.4 KB |
| Recharts shared chunk | 150 KB | 130.1 KB |
| Largest page chunk (Today) | 35 KB | 20.6 KB |
| Other page and tab chunks | 35 KB | 0.7 to 9.7 KB |
| CSS | 20 KB | 15.0 KB |

## QA

Last full run: 9 December 2026, all green.

| Check | Result |
|---|---|
| `npm run typecheck` (also `npx tsc -b`) | Pass |
| `npm test` | 98 tests in 12 files pass |
| `npm run build` | Pass |
| `npm run budget` | All budgets met; no Recharts in the entry chunk |
| `npm run shots` | 28 full-page + 14 first-screen screenshots; no console errors, failed requests or page overflow |
| `npm run a11y` | 82 axe runs (7 views × 2 themes × 2 widths, plus the order sheet, status popovers, tradebook import, sector filter, row detail, survivor view, rejected table, related filings and data tables): 0 violations of any severity |
| `npm run audit` | No horizontal page scroll at 360, 375, 390, 768, 1024, 1280 and 1440px; every phone control has a 40 × 40 tap area; every tab stop shows a focus ring |
| `npm run resilience` | 81 of 81 checks pass |
| `npm run smoke` | 7 views at the site root and under `/nested/site/`, with the production CSP: clean, 0 writes |

How the scripts find a browser: they use Playwright's default launch, first with the project's own
`playwright`, then with a globally installed one (useful where the image ships browsers for the global
install). Nothing is downloaded. `PORT=5401 npm run shots` uses another preview port;
`QM_URL=http://localhost:5173 npm run a11y` tests a server that is already running.

Reviewing screenshots: `python3 scripts/tiles.py` cuts the full-page images into 1440 × 1000 tiles and
phone columns under `screenshots/_tiles/` (needs Pillow). `node scripts/states.mjs` adds the states a
full-page capture never shows (sheets, popovers, tooltips, data tables, focus rings) under
`screenshots/states/`. `screenshots/` is git-ignored.

What the resilience run covers:

- Each of the seven JSON files blocked once: all seven views still render their shell without a
  script error; the view that owns the file shows "Could not load <file>.json" with Retry; Retry
  recovers once the file is back.
- An export from before the redesign (no mode, gate, timing, point-in-time block, active rules, filing
  groups or upload folder): every page falls back, and the mode still reads as research. Live mode.
  A `--fast` export, a PAUSED sheet with reasons and no orders, a HALF-SIZE sheet with sells, trims, tax
  notes, a hard veto and a failing guardrail, a sheet that never ran, an empty news ledger and an empty
  tracker: every affected view renders at 1440 and 390 with no error and no overflow.
- Old links: the five old hashes land on the right page and tab (`#/plan` with the orders in view);
  a tab click is one history entry and Back returns to the previous tab.
- Theme: a first visit is light; the toggle's choice survives a reload.
- Tradebook import: the CSV preview, the single `PUT` (method, folder, safe name, body), a CSV with
  missing columns, a wrong type, a file over the limit, a PDF, an HTTP 413, drag and drop, the phone
  sheet, and no write from simply loading every view.
- `prefers-reduced-motion`: entrances use the fade only, the order sheet opens without a slide.
- An unknown hash lands on Today.

### Decisions on the builders' notes

(From the first build, when the site had eight pages. "Plan" and "Overview" are now Today; Performance,
Research, Intraday and News are tabs.)

Each page builder left a `NOTES.md` with shared bugs and candidates for promotion. They are processed
and removed; this is what was decided.

Fixed in shared code:

| Item | Change |
|---|---|
| Flag parser missed two producer formats, so a hard veto looked like a neutral flag | One parser, `parseFlag` / `readFlag` in `lib/ticker.ts`, with tests. Used by Overview, Plan, News and (new) the Universe screener, which now marks flagged stocks. A hard veto has its own mark (`FlagMark`). |
| `ChartCard` "View data" printed years as "2,026" | A column of calendar years prints without digit grouping. |
| `ChartCard` "View data" wrapped under the subtitle on narrow cards and phones | The button stays on the title row; the subtitle runs full width below. |
| `fg-3` on `surface-3` (dark) and on `surface-2` (light) was 4.4:1 | `--fg-3` nudged in both themes: at least 4.7:1 on every surface. Fixes `Sheet` descriptions, `Popover` titles and small text on inset tiles in one place. |
| `Sheet` body was a scroll region that could not take focus | The body is focusable. |
| `DataTable` had no sort control for `mobileCard` | `mobileSort` adds a "Sort by" select and a direction button (used by the Performance summary). |
| `DataTable` kept a sort on a column that was no longer shown | It falls back to `initialSort`, or to the given order. |
| `DataTable` dense rows touched a two-line ticker cell | Dense rows keep 2px of air; the screener's local padding is gone. |
| `TimeSeriesChart` formatters did not get the series key | `tooltipFormat` and `endLabelFormat` receive `(value, key)`; Intraday prints "+20.0%" for the spread and "37.5%" for the cost. |
| Reference-line labels landed on the data in narrow plots | `refLines[].labelMinWidth` drops the label (not the line) below a chart width. |
| Point labels were unreadable where lines cross | They carry the same surface halo as reference-line labels. |
| The 2.5px emphasis line became a solid block on phones | 2px on narrow plots. |
| `ColumnChart` default ticks dropped the one next to the end | Default ticks are counted back from the last column. |
| `ColumnChart.highlightLabel` covered neighbouring columns | The tag sits in a reserved top margin. |
| Small multiples did not line up with the chart above | `ColumnChart.yAxisWidth`; the three News charts share one. |
| `HBarList` truncated labels with no way to read them | Truncated labels carry a `title`; `markerValueLabel` puts the tick's value in its tooltip. |
| `KpiCard` label and badge wrapped differently from card to card | The head has a fixed height: one line in a roomy card; in a narrow card the badge drops under the label and two lines are reserved. Values in a row share one baseline. |
| `EventClassBadge` could not wrap an unknown class | `wrap` prop. |
| `BarCell` numbers sat 2px above plain numbers in a row | Block-level flex row. |
| Charts took keyboard focus without a ring | The focused plot shows the standard ring. |
| Controls under 40px on phones (segmented options, chips, sort headers, arrow links, the brand mark) | The `tap` utility. |
| Breadcrumb read "System / System" | The group is left out when it equals the page name. |

Promoted to shared: `parseFlag` / `readFlag` (`lib/ticker.ts`), `tidy` and `splitSummary`
(`lib/text.ts`; the Overview filings card now leads with the filing's subject, as the News feed does),
`FlagMark` (`components/domain`).

Left local on purpose (one caller each; promoting them would add API without removing code):
Plan's `StockCell`, `DriverPair`, `RiskBars`, `WeightCell` and `buildGates`; the container-width
column sets in the Plan blotter and the Universe screener; Universe's `Ret`, `SectorFilter` (it builds
its popover from Radix directly), tier scale and its own "Sort by" list (the labels are specific to the
screener); Research's `LadderChart` and `TailCompare`; Intraday's two-measure `VariantsCompared`;
News's class chips with icons, `safeLink`, `linkKind` and the clamped summary; Performance's finer log
ticks, year-end rows and heat-grid key; System's `fmtIn` / `hhmm` and its container-query timeline.

Not done (small, and nothing on the site needs them today): a `count` on `Segmented` options, a
`hideXTicks` option and a first-column label for `ColumnChart`, `hideBelowWidth` on `DataTable` columns.

Removed: the unused `motion` dependency (entrances are CSS).

### For the producer (outside this folder)

Nothing here blocks the site; each has a workaround in the app.

- `news.guardrails` cuts filing summaries at 90 characters mid-word (`summary[:90]`). The app adds an
  ellipsis; cutting on a word boundary in the producer would read better.
- `meta.json` does not say which files are daily and which jobs run every day. The System page
  hard-codes both (`FILES` and `EVERY_DAY_JOBS` in `src/pages/system/lib.ts`, from `webexport.py` and
  `quantmodel.cron`). A `cadence` per file and `days` per job would remove the constants.
- `research.events` counts a few filings fewer than `news.monthly` (382 against 386 positive catalysts,
  4,767 against 4,771 earnings filings): the event study needs five sessions after a filing. Each page
  shows only its own file's numbers.
- The live scorecard (sheet block 5) is not exported. Today says only that the live record, not a
  backtest, is the test that matters; the empty scorecard card is gone.
- `order.timing.advice` is a sentence. The "Action" tag is derived from its wording (three known
  phrasings; anything else falls back to the first clause). A short `timing.tag` from the producer would
  remove the guesswork.
- The rank on Universe is computed here from `score_pct` (ties broken by `z`). A `rank` field would
  remove that.
- After an upload there is no per-file "applied" signal other than the file's name appearing in
  `meta.trades_sync.recent`; the site polls for that.
- `research.robustness` still quotes 10.7% for the plan on the point-in-time universe while `plan.gate`
  and `performance.pit` say 10.1%, and `plan.brief` opens with "The portfolio rebalance sheet is active".
  The site prints producer strings as they are.

### Known limits

- The data tables are not virtualised (182 rows at most today).
- Full-page phone screenshots leave the fixed bottom bar out; the `-fold` images show it.
- axe cannot judge contrast inside charts drawn on `<svg>`; the palettes were validated separately
  (PLAN.md 2.2), and every chart has a "View data" table.

## Risk R1: the root app and this folder (resolved)

The unrelated Next.js app at the repository root type-checks `**/*.ts(x)`. Left alone, its
`npm run typecheck` / `next build` would also read `quant/web/src/**` and fail on imports that only
exist in this folder's `node_modules` (`recharts`, `radix-ui`, …).

The root `tsconfig.json` already carries the fix (commit `b781799`):

```json
"exclude": ["node_modules", "quant"]
```

Keep `"quant"` in that list. If the root app's type-check ever starts failing on files under
`quant/web`, this line is the first thing to look at. Nothing outside `quant/web` was changed by the
web build or by QA.
