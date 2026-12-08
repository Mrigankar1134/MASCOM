# quantmodel web

A static single-page site for the quantmodel research system (NSE India). It reads seven JSON files
that the server rebuilds every evening and shows the plan, the evidence behind it and the state of the
system. It is research output, not investment advice, and it never places orders.

The full design and build plan is in [`PLAN.md`](./PLAN.md).

## Requirements

- Node 22.22 or newer (`engines` in `package.json`).
- Run every npm command from this folder (`quant/web`). Never run npm at the repository root: the root
  holds an unrelated Next.js app.

## Commands

| Command | What it does |
|---|---|
| `npm install` | Installs dependencies. Set `PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1` to skip browser downloads. |
| `npm run dev` | Vite dev server on http://localhost:5173. |
| `npm run typecheck` | `tsc --noEmit` for the app and for `vite.config.ts`. |
| `npm test` | Vitest: formatters, date parsing, series helpers, chart ticks and label layout. |
| `npm run build` | Type-checks, then builds to `dist/`. |
| `npm run preview` | Serves `dist/` on http://localhost:4173. |

`npm run shots` and `npm run a11y` are reserved for the QA scripts (`scripts/screenshots.mjs`,
`scripts/a11y.mjs`), which the QA package adds.

## Data

`public/data/*.json` is written by `python -m quantmodel web-export` (`quantmodel/webexport.py`).
The files are owned by the producer: nobody edits them by hand.

| File | Feeds |
|---|---|
| `meta.json` | Shell (freshness, disclaimer), Overview horizons, System |
| `plan.json` | Top-bar status, Overview, Plan, Universe join, News join |
| `universe.json` | Universe |
| `performance.json` | Overview teaser, Performance |
| `research.json` | Research |
| `tracker.json` | Overview scorecard note, Intraday |
| `news.json` | Overview filings, News |

The app fetches `./data/<name>.json` with `cache: 'no-cache'`, so a refreshed file shows up on the next
page load without a rebuild. Types are in `src/data/types.ts`; `src/data/normalize.ts` fills in missing
optional collections so pages can iterate safely.

## Deploy

The build is fully static (`base: './'`, hash routes), so it works from any sub-path.

1. `npm run build`
2. Sync `dist/` to the bucket or web root.
3. Cache headers: `assets/*` are content-hashed, serve them `immutable`. Serve `index.html` and
   `data/*.json` with `no-cache`.
4. The evening `web` job (20:40 IST) may overwrite `dist/data/*.json` in place. No rebuild is needed.

## Structure

```
src/
  app/          shell: router (hash, lazy routes), sidebar, top bar, mobile nav, footer, theme, error boundary
  styles/       tokens.css (the only place colours are defined), index.css (Tailwind v4 theme map), base.css
  data/         types, loaders (module-level cache), useData / useDataAll, normalize, constants
  lib/          format (₹, lakh/crore, signed %), dates (IST stamps), series, sort, csv, stats, hooks
  components/
    ui/         primitives: Page, Section, Card, KpiCard, Badge, Tabs, Segmented, DataTable, states, ...
    charts/     pure SVG/HTML charts: ChartCard, MiniLine, HBarList, Dumbbell, HeatGrid, BarCell, ...
    charts/recharts/   TimeSeriesChart, ColumnChart, ChartTooltip (Recharts; loaded only on chart pages)
    domain/     StatusBanner, StatusPill, ActionBadge, TierBadge, EventClassBadge, HonestyNote, ...
  pages/        one folder per route; each `index.tsx` default-exports a component with no props
```

Rules that keep the site consistent:

- Colours come from tokens and Tailwind utilities (`bg-surface-1`, `text-fg-2`, `border-line`,
  `var(--s-plan)` in SVG). No hex literals outside `tokens.css`, no `dark:` variants.
- Numbers and dates go through `@/lib/format` and `@/lib/dates`. Tickers go through `bare()`.
- Every chart sits in a `ChartCard` with a `summary` sentence and a data `table`.
- Every data section goes through `DataBoundary`, so one failed file never blanks a page.
- The shell and the Overview page must not import `@/components/charts/recharts`: Recharts stays out
  of the entry chunk.

## Component kit

`#/_kit` renders every shared component with real data. It exists in `npm run dev` only. To include it
in a production build for screenshots, build with `VITE_KIT=1 npm run build`.

## Theme

Dark is the default. The toggle stores the choice in `localStorage['qm-theme']`; a small inline script
in `index.html` applies it before first paint, so there is no flash on reload.

## Bundle budgets (gzip)

| Chunk | Budget | Now |
|---|---|---|
| Entry JS | 150 KB | 135 KB |
| Recharts shared chunk | 150 KB | about 130 KB (measured with the kit included) |
| Each page chunk | 35 KB | Overview 10.7 KB |
| CSS | 20 KB | 13.4 KB |

Entrance motion (`Reveal`, `StaggerGroup`) is CSS-only, which keeps a JS animation library out of the
entry chunk. The mobile "More" sheet loads on first use.
