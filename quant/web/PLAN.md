# quantmodel web — build plan (static SPA in `/home/user/MASCOM/quant/web`)

> **Update, 9 December 2026 (redesign).** This is the plan of the first build. The site now has five
> destinations (Today, Universe, Evidence, Live signals, System) instead of the eight in section 1, the
> engine is shown in research mode, and light is the default theme: see `README.md` ("Pages"). The design
> system (section 2), the shared components (section 5) and the rules (section 7) still apply; the page
> specifications in 6.1 to 6.7 are kept as the record of where each block came from.

Everything below is derived from the real files in `/home/user/MASCOM/quant/web/public/data/*.json`, the producer `/home/user/MASCOM/quant/quantmodel/webexport.py`, `/home/user/MASCOM/quant/quantmodel/sheet.py`, and `docs/ROBUSTNESS.md` / `docs/NEWS.md`. Package versions were checked against the npm registry today (2026-12-08); palettes were run through the `dataviz` skill validator.

---

## 0. Read this first: findings that change the build

### 0.1 One cross-project risk needing the lead's attention (R1)
`/home/user/MASCOM/tsconfig.json` (the unrelated Next app) has `"include": ["**/*.ts", "**/*.tsx"]` and `"exclude": ["node_modules"]`. Once `quant/web/src/**/*.tsx` exists, the root app's `npm run typecheck` / `next build` will try to type-check our files and fail on `Cannot find module 'recharts'` etc. (root `node_modules` does not contain our deps). Nested `node_modules` are safe (TS `**` never matches `node_modules` or dot-dirs).
- **Default decision for this build:** builders do NOT touch any root file. Package F records R1 in `quant/web/README.md`.
- **The proper fix (owner/lead must approve since it edits the root app):** one line in `/home/user/MASCOM/tsconfig.json` → `"exclude": ["node_modules", "quant"]`. Nothing else in the root app needs to change. Root `.gitignore` already ignores `dist` and `node_modules` at any depth, so `quant/web/dist` and `quant/web/node_modules` are ignored.

### 0.2 Data-contract gotchas (all verified in the JSON)
| # | Fact | Consequence |
|---|---|---|
| G1 | `generated_at` is `"2026-12-09 02:28:38+05:30"` (space, not `T`) | Never `new Date(str)` directly (Safari). Use `parseStamp()` in `lib/dates.ts`. |
| G2 | `news.recent[].time` is naive IST `"2026-12-08 20:09:50"` | Parse as IST wall-clock; display "20:09 IST". |
| G3 | Tickers carry `.NS` in `plan.json` (orders, drivers, risk_contribution, flags keys) but not in `universe.json` / `news.json` | Always `bare(t)` from `lib/ticker.ts` for display and joins. |
| G4 | `performance.growth.dates` are W-FRI labels; the last is `2026-12-11` while `period[1]` is `2026-12-08` | `clampDates(dates, period[1])` before plotting. |
| G5 | `web-export --fast` omits `optimiser` and `old_plan` everywhere in performance.json | Iterate the keys present in `summary`; never hard-index six. |
| G6 | Nullables: universe `score_pct/tier/z` (82 of 182 non-eligible), `summary[].turnover` (funds), `tracker.current.ic_roll20` (4 leading nulls), `plan.checks.max_diff`, `plan.checks.surveillance` (null = "not reachable"), `plan.coefficients.flips/norm_ratio`, `plan.last_rebalance/next_rebalance`, `orders[].tier/z` | Formatters return "—" for null; sort puts nulls last. |
| G7 | Today's reality is mostly "empty" states: `tax_ideas: []`, `reasons: []`, `tracker.live_days: []`, `realized_this_fy: {}`, `holdings_file: false`, every `orders[].note` is `""`, `last/next_rebalance: null` | Empty states are first-class designs, not afterthoughts. |
| G8 | Two orders are `action:"HOLD", qty:0, target_qty:0, target_weight>0` (APOLLOHOSP, TVSMOTOR): the target rupee amount is less than one share | Show as "Below one share" (derived: `target_weight*nav < price`). |
| G9 | `drawdown` is weekly-sampled (plan min −33.8%); `summary.max_drawdown` is daily (−37.1%) | Caption must say so. |
| G10 | `yearly` first and last years are partial (2013 from Feb; 2026 to 8 Dec); `news.monthly` last month is month-to-date | Mark with `*` + footnote / "to date". |
| G11 | `tracker.current.tmb_cum` is a running sum of daily average spreads, not a compounded tradable return | Caption must say so. Cost-floor line = `cost_floor × (i+1)`. |
| G12 | `plan.guardrails[].value/limit` are pre-formatted strings ("7.6% (SONACOMS)", "≤ 10%") | Render as-is; do not parse. |
| G13 | `plan.flags[t]` is a truncated string prefixed `"CLASS: "` (may also carry "5% price band", ASM text) | Parse class with `/^(HARD_VETO|CATALYST_NEG|CATALYST_POS|EARNINGS|MATERIAL):\s*/`; fall back to neutral. |
| G14 | If the sheet never ran, plan.json is only `{generated_at, sector_weights:{}, source}`; if no ledgers, news.json has only `recent: [], monthly: []`; `tracker.current` may be `{}` | `hasPlan()` guard + "not available yet" states. |
| G15 | No live-scorecard series exists in the contract (sheet block 5 is not exported) | Overview shows an honest "Live scorecard has not started" block. Do not fake one. |
| G16 | Sector codes are `Financials, ConsDisc, Industrials, Materials, Tech, Health, Utilities, Staples, Energy, RealEstate, Comms` (+ `Other`) | Display-name map in `data/constants.ts`. |

---

## 1. Information architecture and navigation

Hash routes (react-router `createHashRouter`), eight pages in three groups:

| Group | Route | Page | The question it answers |
|---|---|---|---|
| Today | `#/` | **Overview** | Is the system healthy? What changed? What do I do next? |
| Today | `#/plan` | **Plan** | Exactly what to buy/sell, at what limit, and why. Guardrails. |
| Today | `#/universe` | **Universe** | Where does every stock rank today? |
| Evidence | `#/performance` | **Performance** | How does the backtest compare with index funds, after tax? |
| Evidence | `#/research` | **Research** | What was tried, what was adopted, what was rejected, how robust is it? |
| Evidence | `#/intraday` | **Intraday** | Is the intraday signal real, and why is it not traded? |
| Evidence | `#/news` | **News** | Which material filings arrived, and what do they do to the plan? |
| System | `#/system` | **System** | Did the server jobs run? How fresh is each file? Which horizons are live? |

Unknown hash → redirect to `#/`.

**Desktop (≥1024px):** fixed left sidebar 232px (brand "quantmodel" + "NSE India" overline; three labelled groups; active item has a 2px accent bar that slides with a shared layout animation; footer of sidebar = theme toggle + "Research output, not advice"). Top bar (56px, sticky, translucent surface with 1px bottom border): page title, then right-aligned `StatusPill` (plan.status, always visible on every page), `FreshnessChip` (meta.generated_at), theme toggle. Content max-width 1320px, 32px padding.

**Mobile (<1024px):** top bar 52px (brand mark, page title, StatusPill compact, theme toggle). Bottom tab bar (56px + safe-area inset, 5 items, labels always shown): Overview, Plan, Performance, News, More. "More" opens a bottom sheet (Radix Dialog) with Universe, Research, Intraday, System and the disclaimer. Content padding 16px, bottom padding 88px.

**Global footer (every page):** `meta.disclaimer` + "Backtests use today's stock list and are flattered by survivorship (about 7% a year)." + "Data built {generated_at}".

**Skip link** "Skip to content" as first focusable element; route change moves focus to the page `<h1>` and scrolls to top.

---

## 2. Design system

### 2.1 Principles
Graphite, not black. Borders, not shadows. One accent (blue) that always means "the plan / the current thing". Colour is never the only carrier: every status has icon + word; every signed number has a sign. Numbers are the loudest thing on the page; chrome is quiet. Rejected research is **neutral grey**, not red: rejecting things is the system working.

### 2.2 Colour tokens (CSS custom properties; dark is default)
Put in `src/styles/tokens.css`. Theme is `data-theme="dark" | "light"` on `<html>`. Contrast ratios were computed (text-on-surface-1): dark fg-1 15.9, fg-2 8.2, fg-3 5.2, pos 8.3, neg 6.5, warn 9.3, accent-fg 8.6; light fg-1 18.0, fg-2 7.7, fg-3 5.0, pos 5.4, neg 5.6, warn 5.5, accent-fg 5.8.

```css
:root, :root[data-theme="dark"] {
  color-scheme: dark;
  /* surfaces */
  --bg: #0a0c0f;            /* page plane */
  --surface-1: #111418;     /* cards, chart surface */
  --surface-2: #171b21;     /* inset rows, hover, table header */
  --surface-3: #1e232b;     /* popover, tooltip, sheet */
  /* lines */
  --line-subtle: #1c2128; --line: #272d36; --line-strong: #3a414c;
  /* text */
  --fg-1: #eceef2; --fg-2: #a6adba; --fg-3: #808898; --fg-disabled: #5a6170;
  /* accent = "the plan" */
  --accent: #338ced; --accent-fg: #7fb4f5; --accent-soft: rgb(51 140 237 / 0.14);
  --accent-solid: #338ced; --on-accent: #0a0c0f;
  /* semantic */
  --pos: #4cc38a; --pos-soft: rgb(76 195 138 / 0.14);
  --neg: #f0736e; --neg-soft: rgb(240 115 110 / 0.14);
  --warn: #e2b04a; --warn-soft: rgb(226 176 74 / 0.14);
  --neutral-soft: rgb(166 173 186 / 0.12);
  /* chart chrome */
  --chart-grid: #1f242c; --chart-axis: #3a414c; --chart-cursor: #5a6170; --chart-muted: #5f6877;
  /* strategies (fixed order, validated) */
  --s-plan: #338ced; --s-momentum: #e76624; --s-nifty: #00a888;
  --s-ew100: #d28e05; --s-optimiser: #e24d8b; --s-oldplan: #9887ef;
  /* event classes */
  --e-veto: #eb6263; --e-neg: #d28e05; --e-pos: #00a888; --e-earnings: #9887ef; --e-material: #6b7483;
  /* elevation */
  --shadow-card: none; --shadow-pop: 0 8px 24px rgb(0 0 0 / 0.45);
}
:root[data-theme="light"] {
  color-scheme: light;
  --bg: #f5f6f8; --surface-1: #ffffff; --surface-2: #f0f2f5; --surface-3: #ffffff;
  --line-subtle: #eceef2; --line: #dfe3e9; --line-strong: #c5cbd5;
  --fg-1: #14171c; --fg-2: #4b5362; --fg-3: #667085; --fg-disabled: #a0a7b4;
  --accent: #257de0; --accent-fg: #1b64be; --accent-soft: rgb(37 125 224 / 0.10);
  --accent-solid: #1b64be; --on-accent: #ffffff;
  --pos: #0b7a45; --pos-soft: rgb(11 122 69 / 0.10);
  --neg: #c2302e; --neg-soft: rgb(194 48 46 / 0.10);
  --warn: #8f5f00; --warn-soft: rgb(143 95 0 / 0.10);
  --neutral-soft: rgb(75 83 98 / 0.08);
  --chart-grid: #eceef2; --chart-axis: #c5cbd5; --chart-cursor: #8a93a3; --chart-muted: #9aa3b2;
  --s-plan: #257de0; --s-momentum: #f47230; --s-nifty: #00b894;
  --s-ew100: #f2a600; --s-optimiser: #ee7fac; --s-oldplan: #6a4ce2;
  --e-veto: #dc3c3d; --e-neg: #f2a600; --e-pos: #00b894; --e-earnings: #6a4ce2; --e-material: #9aa3b2;
  --shadow-card: 0 1px 2px rgb(16 24 40 / 0.04); --shadow-pop: 0 12px 32px rgb(16 24 40 / 0.12);
}
```

Tailwind v4 mapping in `src/styles/index.css` (builders then write `bg-surface-1 text-fg-2 border-line` and never use `dark:`):

```css
@import "tailwindcss";
@import "./tokens.css";
@import "./base.css";
@custom-variant dark (&:where([data-theme=dark], [data-theme=dark] *));
@theme inline {
  --font-sans: "Inter Variable", ui-sans-serif, system-ui, sans-serif;
  --font-mono: "JetBrains Mono Variable", ui-monospace, SFMono-Regular, monospace;
  --color-bg: var(--bg);
  --color-surface-1: var(--surface-1); --color-surface-2: var(--surface-2); --color-surface-3: var(--surface-3);
  --color-line-subtle: var(--line-subtle); --color-line: var(--line); --color-line-strong: var(--line-strong);
  --color-fg-1: var(--fg-1); --color-fg-2: var(--fg-2); --color-fg-3: var(--fg-3); --color-fg-disabled: var(--fg-disabled);
  --color-accent: var(--accent); --color-accent-fg: var(--accent-fg); --color-accent-soft: var(--accent-soft);
  --color-accent-solid: var(--accent-solid); --color-on-accent: var(--on-accent);
  --color-pos: var(--pos); --color-pos-soft: var(--pos-soft);
  --color-neg: var(--neg); --color-neg-soft: var(--neg-soft);
  --color-warn: var(--warn); --color-warn-soft: var(--warn-soft);
  --color-neutral-soft: var(--neutral-soft);
  --radius-xs: 4px; --radius-sm: 6px; --radius-md: 10px; --radius-lg: 14px;
  --shadow-card: var(--shadow-card); --shadow-pop: var(--shadow-pop);
  --ease-standard: cubic-bezier(0.2, 0, 0, 1); --ease-exit: cubic-bezier(0.4, 0, 1, 1);
}
```

**Semantic mapping (fixed; icon names are lucide-react 1.x, verified to exist):**

| Meaning | Token | Icon | Word |
|---|---|---|---|
| Status ACTIVE | pos | `CircleCheck` | "Active" |
| Status HALF-SIZE | warn | `ShieldHalf` | "Half size" |
| Status PAUSED | neg | `CirclePause` | "Paused" |
| Verdict adopted | pos | `Check` | "Adopted" |
| Verdict rejected | neutral (fg-2 on neutral-soft) | `X` | "Rejected" |
| Verdict "flag only" / "flag + no adding" | warn | `Flag` | as in data |
| Horizon live | pos | `Radio` | "Live" |
| Horizon tracking | accent | `Activity` | "Tracking" |
| Horizon avoid only | warn | `Ban` | "Avoid only" |
| Horizon gated | neutral | `Lock` | "Gated" |
| Horizon no calls | neutral | `CircleMinus` | "No calls" |
| Action BUY / ADD | pos-soft bg, fg-1 text, `ArrowUp` | | "BUY" / "ADD" |
| Action SELL / TRIM | neg-soft bg, fg-1 text, `ArrowDown` | | "SELL" / "TRIM" |
| Action HOLD | neutral-soft | `CircleDot` | "HOLD" (or "Below one share", G8) |
| Guardrail pass / check | pos / warn | `Check` / `TriangleAlert` | "Pass" / "Check" |

**Strategy palette (fixed legend order everywhere; colour follows the entity, never rank):**

| Order | Key | Short label (use in legends) | Token |
|---|---|---|---|
| 1 | `plan` | The plan | `--s-plan` (blue; 2.5px line, always drawn last/on top) |
| 2 | `momentum30` | Momentum 30 (replica) | `--s-momentum` (orange) |
| 2 | `momentum_etf` (only in `since_etf`) | Momentum 30 ETF (actual) | `--s-momentum` (same hue: same index, never co-plotted with the replica; the label carries "actual") |
| 3 | `niftybees` | NIFTYBEES | `--s-nifty` (aqua) |
| 4 | `ew100` | Equal-weight 100 | `--s-ew100` (amber) |
| 5 | `optimiser` | Optimiser (no tax rules) | `--s-optimiser` (magenta) |
| 6 | `old_plan` | Old plan: top 15 | `--s-oldplan` (violet) |

Validator results (`node scripts/validate_palette.js`): dark on `#111418` all checks PASS (worst adjacent CVD ΔE 11.1, normal 20.1, all ≥3:1). Light on `#fff` PASS with a contrast WARN on orange/aqua/amber/magenta, which obligates direct labels plus a table view; every chart has both (ChartCard "View data").

**Event-class palette** (News domain; never co-plotted with strategies): HARD_VETO `--e-veto` + `OctagonAlert`; CATALYST_NEG `--e-neg` + `TrendingDown`; CATALYST_POS `--e-pos` + `TrendingUp`; EARNINGS `--e-earnings` + `FileChartColumn`; MATERIAL `--e-material` (grey, de-emphasis) + `FileText`. Validated stack adjacency violet↔aqua PASS in both modes. Red vs amber fails adjacency (ΔE 14.4 dark), so those two classes are never stacked or adjacent: they get their own labelled small-multiple rows (see News).

**Sectors: deliberately no colour mapping.** 11 sectors exceed the 8-hue ceiling; a 9th+ generated hue is indistinguishable under CVD. Sectors are always text (display name) and sector charts are single-hue ranked bars. Fixed display names (`SECTOR_LABEL`): Financials, ConsDisc→"Consumer discretionary", Industrials, Materials, Tech→"Technology", Health→"Healthcare", Utilities, Staples→"Consumer staples", Energy, RealEstate→"Real estate", Comms→"Communication", Other.

**Sequential / diverging:**
- Tier 1–10 (`TierBadge`): accent tint, `background: color-mix(in oklab, var(--accent) calc(4% + N*4%), var(--surface-2))` (8%…44%), text always `--fg-1`, number always printed. Null tier → "—" in a dashed outline with title "Not in the 100 most traded".
- Signed returns heat (yearly grid, return bar cells): `--pos` / `--neg` arms with `--surface-2` midpoint; tint capped at 45% mix so `--fg-1` text stays ≥4.5:1; the signed value is always printed in the cell.

### 2.3 Typography
Fonts: `@fontsource-variable/inter` and `@fontsource-variable/jetbrains-mono`, imported in `main.tsx` via the **default** entry (`import "@fontsource-variable/inter"`), not `latin.css`: ₹ (U+20B9) lives in the latin-ext subset. Inter features: `font-feature-settings: "cv11", "ss03", "calt"`; `.tnum { font-variant-numeric: tabular-nums }`.

| Token (class) | Size/line | Weight | Tracking | Use |
|---|---|---|---|---|
| `text-display` | 32/38 (mobile 28/34) | 600 | −0.02em | KPI values, status word (Inter, tabular) |
| `text-h1` | 22/30 | 600 | −0.015em | Page title |
| `text-h2` | 17/24 | 600 | −0.01em | Section / card title |
| `text-h3` | 14/20 | 600 | 0 | Sub-heads, table group heads |
| `text-body` | 14/22 | 400 | 0 | Body |
| `text-small` | 13/20 | 400 | 0 | Secondary, captions under charts |
| `text-caption` | 12/16 | 500 | 0.01em | Badges, axis ticks |
| `text-overline` | 11/16 | 600 | 0.08em, uppercase | KPI labels, sidebar group labels |
| `font-mono text-[13px]/5` | 13/20 | 450 | 0 | Table numerals, tickers, timestamps, limit bands |

Define these as `@utility` rules in `base.css`. Inputs are 16px on mobile (no iOS zoom).

### 2.4 Spacing, radii, elevation
4px grid: 4, 8, 12, 16, 20, 24, 32, 40, 48, 64. Card padding 20 (mobile 16). Gap between cards 16 (mobile 12). Section gap 32 (mobile 24). Radii: chips/inputs 6, cards 10, sheets 14, pills full. Cards: `bg-surface-1 border border-line-subtle rounded-md shadow-card`; hover on interactive cards: border → `--line`. Popovers/tooltips: `bg-surface-3 border-line shadow-pop`. Focus ring: `outline: 2px solid var(--accent); outline-offset: 2px` via `:focus-visible` in base.css (global, never removed). Minimum touch target 40×40 on mobile.

### 2.5 Motion
Library: `motion` 15 (successor of framer-motion; `import … from "motion/react"`), wrapped: page builders use only the shared wrappers `Reveal` and `StaggerGroup` and never import `motion` directly.

| Token | Value | Use |
|---|---|---|
| `fast` | 120ms `ease-standard` | hover, press (scale 0.98), row highlight |
| `base` | 180ms `ease-standard` | tooltip, popover, tab indicator, theme icon |
| `slow` | 240ms `ease-standard` | page/section reveal (opacity 0→1, y 6→0), sheet |
| stagger | 30ms, max 8 children | KPI rows, card grids |

`<MotionConfig reducedMotion="user">`; under reduced motion: opacity only, no translate. Charts never animate lines/bars (Recharts `isAnimationActive={false}`); no number count-ups; no parallax.

### 2.6 Iconography
`lucide-react` 1.x, 16px in text, 18px in nav, stroke 1.75. All icons re-exported from `src/components/ui/icons.ts` (Package A) so names are verified once: `LayoutDashboard, ClipboardList, Table2, ChartLine, FlaskConical, Activity, Newspaper, Server, CircleCheck, ShieldHalf, CirclePause, TriangleAlert, OctagonAlert, Flag, Lock, Radio, Ban, CircleMinus, CircleDot, Sun, Moon, ArrowUpRight, ArrowUp, ArrowDown, ChevronsUpDown, ChevronDown, ChevronRight, Info, TrendingUp, TrendingDown, FileText, FileChartColumn, Search, X, Check, Menu, Ellipsis, Copy, Download, Table, Clock, Database, ExternalLink, Scale, CalendarClock, ShieldCheck, ListFilter, History`. Decorative icons get `aria-hidden`.

---

## 3. Tech decisions

| Area | Decision | Why |
|---|---|---|
| Build | Vite 8.4 + `@vitejs/plugin-react` 6.3, `base: './'` | Current create-vite template; relative base works on S3/CloudFront/nginx. |
| UI | React 19.3, TypeScript ~7.0.2 (strict) | Template default; `tsc --noEmit` supported. |
| CSS | Tailwind 4.3 via `@tailwindcss/vite` | Token → utility mapping with `@theme inline`; no config file. |
| Routing | `react-router` 8.5 (`createHashRouter`, `RouterProvider`, route `lazy`) — exports verified in the published types; needs Node ≥22.22 (machine has 22.23.5) | Hash routes, per-route code split. |
| Charts | **Recharts 3.11** for every chart with axes; hand-rolled SVG/HTML for micro-visuals (sparklines, bar cells, heat grid, ranked bar lists, dumbbells, timeline) | SVG marks accept `stroke="var(--s-plan)"`, so theme switches with zero re-render and exact token control; native log scale (`scale="log"`); `ReferenceLine/Area`, `usePlotArea/useXAxisScale/useYAxisScale` hooks for end labels and annotations; React tooltips styled with our tokens; built-in keyboard accessibility layer. ECharts was rejected (canvas cannot read CSS variables, weaker a11y, larger). visx was rejected (too low-level for four parallel builders to stay consistent). Nivo rejected (heavier, weaker log/annotation control). 722 points × 6 series is trivial for SVG. |
| Primitives | `radix-ui` 1.8 (Tooltip, Tabs, Dialog, Popover, ToggleGroup, Collapsible, VisuallyHidden) | Keyboard/ARIA correctness without styling opinions. |
| Motion | `motion` 15 via wrappers | Section 2.5. |
| Data | Own `useData()` hook with a module-level promise cache; `fetch(BASE_URL + 'data/<name>.json', { cache: 'no-cache' })` | No library needed for 7 static files; `no-cache` revalidates so the evening refresh shows new data. |
| Validation | Light structural guards in `data/normalize.ts` (no zod) | Keeps the entry chunk small; producer is ours. |
| Tests | `vitest` for `lib/format.ts`, `lib/dates.ts`, `lib/series.ts` | Indian formatting and date parsing are the error-prone parts. |
| QA | `playwright` (use installed Chrome: `/usr/bin/google-chrome`, "Chrome for Testing 158"; no browser download) + `@axe-core/playwright` | Screenshot matrix + automated contrast/ARIA. |

**Bundle rules:** no `manualChunks`. The Overview page and the shell must not import anything from `components/charts/recharts/**` (its teaser uses the pure-SVG `MiniLine`), so Recharts loads only when a chart page is opened. Budgets (gzip): entry JS ≤ 150 KB, Recharts shared chunk ≤ 150 KB, each page chunk ≤ 35 KB, CSS ≤ 20 KB.

---

## 4. Files, configs, dependencies

### 4.1 Folder structure and ownership
```
quant/web/
  index.html                      A
  package.json  package-lock.json A
  vite.config.ts                  A
  tsconfig.json tsconfig.node.json A
  .gitignore                      A   (node_modules, dist, screenshots, *.tsbuildinfo, playwright-report)
  README.md                       A (F appends QA notes + R1)
  public/favicon.svg              A
  public/data/*.json              PRODUCER-OWNED: nobody edits
  scripts/screenshots.mjs         F
  scripts/a11y.mjs                F
  src/
    main.tsx                      A
    vite-env.d.ts                 A
    app/        App.tsx router.tsx routes.ts AppShell.tsx Sidebar.tsx TopBar.tsx MobileNav.tsx
                Footer.tsx ThemeProvider.tsx RouteFallback.tsx ErrorBoundary.tsx   A
    styles/     index.css tokens.css base.css                                      A
    data/       types.ts loaders.ts useData.ts normalize.ts constants.ts           A
    lib/        format.ts dates.ts ticker.ts series.ts sort.ts cn.ts csv.ts stats.ts
                format.test.ts dates.test.ts series.test.ts                        A
    components/
      ui/       (section 5.1)                                                      A
      charts/   (section 5.2; recharts-based ones under charts/recharts/)          A
      domain/   (section 5.3)                                                      A
    pages/
      overview/      index.tsx + components/**        A
      plan/          index.tsx + components/** NOTES.md   B
      universe/      index.tsx + components/** NOTES.md   B
      performance/   index.tsx + components/** NOTES.md   C
      research/      index.tsx + components/** NOTES.md   D
      intraday/      index.tsx + components/** NOTES.md   D
      news/          index.tsx + components/** NOTES.md   E
      system/        index.tsx + components/** NOTES.md   E
```
Page contract: `src/pages/<name>/index.tsx` default-exports a component with no props. Package A ships a placeholder `index.tsx` in every page folder (title + "Under construction" `EmptyState`) so routing, build and typecheck pass before B–E start; B–E then own their folders entirely.

### 4.2 package.json
```json
{
  "name": "quantmodel-web",
  "private": true,
  "version": "0.1.0",
  "type": "module",
  "engines": { "node": ">=22.22.0" },
  "scripts": {
    "dev": "vite",
    "typecheck": "tsc --noEmit -p tsconfig.json && tsc --noEmit -p tsconfig.node.json",
    "test": "vitest run",
    "build": "npm run typecheck && vite build",
    "preview": "vite preview --port 4173 --strictPort",
    "shots": "node scripts/screenshots.mjs",
    "a11y": "node scripts/a11y.mjs"
  },
  "dependencies": {
    "@fontsource-variable/inter": "^5.3.1",
    "@fontsource-variable/jetbrains-mono": "^5.3.1",
    "clsx": "^2.1.1",
    "lucide-react": "^1.89.0",
    "motion": "^15.0.2",
    "radix-ui": "^1.8.4",
    "react": "^19.3.1",
    "react-dom": "^19.3.1",
    "react-router": "^8.5.3",
    "recharts": "^3.11.3"
  },
  "devDependencies": {
    "@axe-core/playwright": "^4.14.1",
    "@tailwindcss/vite": "^4.3.5",
    "@types/node": "^26.6.11",
    "@types/react": "^19.3.3",
    "@types/react-dom": "^19.3.0",
    "@vitejs/plugin-react": "^6.3.1",
    "playwright": "^1.65.2",
    "tailwindcss": "^4.3.5",
    "typescript": "~7.0.2",
    "vite": "^8.4.2",
    "vitest": "^5.1.2"
  }
}
```
Run all npm commands with `cwd = /home/user/MASCOM/quant/web` only. Never run npm at the repo root.

### 4.3 vite.config.ts
```ts
import { fileURLToPath, URL } from 'node:url'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

export default defineConfig({
  base: './',
  plugins: [react(), tailwindcss()],
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
  build: { outDir: 'dist', target: 'es2022', sourcemap: false },
  server: { port: 5173 },
  preview: { port: 4173 },
  test: { environment: 'node', include: ['src/**/*.test.ts'] },
})
```

### 4.4 tsconfig.json (app; plain `npx tsc --noEmit` checks this)
```json
{
  "compilerOptions": {
    "target": "es2023", "lib": ["ES2023", "DOM", "DOM.Iterable"], "module": "esnext",
    "types": ["vite/client"], "skipLibCheck": true,
    "moduleResolution": "bundler", "allowImportingTsExtensions": true,
    "verbatimModuleSyntax": true, "moduleDetection": "force", "noEmit": true, "jsx": "react-jsx",
    "strict": true, "noUnusedLocals": true, "noUnusedParameters": true,
    "erasableSyntaxOnly": true, "noFallthroughCasesInSwitch": true,
    "paths": { "@/*": ["./src/*"] }
  },
  "include": ["src"]
}
```
`tsconfig.node.json`: same lint flags, `"lib": ["ES2023"]`, `"module": "nodenext"`, `"types": ["node"]`, `"include": ["vite.config.ts"]`. Consequences builders must know: `import type` is mandatory for type-only imports (`verbatimModuleSyntax`); no `enum`/namespaces (`erasableSyntaxOnly`); unused locals fail the build.

### 4.5 index.html essentials
`<html lang="en-IN" data-theme="dark">`; `<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">`; `<meta name="theme-color" content="#0a0c0f">`; `<meta name="robots" content="noindex">`; title "quantmodel · NSE research"; inline pre-paint script: `try{var t=localStorage.getItem('qm-theme');if(t==='light'||t==='dark')document.documentElement.dataset.theme=t}catch(e){}`. Default is dark regardless of OS; the toggle persists to `localStorage['qm-theme']` and updates `theme-color`.

---

## 5. Shared components (all owned by Package A; read-only for B–E)

### 5.1 `components/ui/`
| Component | Props | Notes |
|---|---|---|
| `Page` | `title: string; description?: string; actions?: ReactNode; children` | Renders `<h1 tabIndex={-1}>` (focus target), description in fg-2, sets `document.title`. |
| `Section` | `title: string; description?: string; actions?: ReactNode; id?: string; children` | `<section aria-labelledby>`, h2. |
| `Card` | `as?; padding?: 'none'|'sm'|'md'; interactive?: boolean; className?; children` | Base surface. |
| `KpiCard` | `label: string; value: ReactNode; sub?: ReactNode; delta?: {value: number; format: 'pct'|'pts'; label?: string}; tone?: Tone; icon?: ReactNode; caveat?: string; spark?: number[]; to?: string` | `value` in `text-display tnum`; `caveat` renders a small `Badge tone="neutral"` (e.g. "Backtest"); `to` makes the card a link. |
| `Badge` | `tone?: 'neutral'|'accent'|'pos'|'neg'|'warn'; icon?: ReactNode; size?: 'sm'|'md'; variant?: 'soft'|'outline'; children` | Soft bg + fg-1 text + coloured icon/dot; never colour-only. |
| `Tabs` | `items: {id: string; label: string; count?: number}[]; value; onChange; ariaLabel: string` + `TabPanel` | Radix Tabs; sliding underline. |
| `Segmented` | `options: {value: T; label: string; icon?: ReactNode}[]; value: T; onChange(v: T); ariaLabel: string; size?: 'sm'|'md'` | Radix ToggleGroup single; arrow-key nav. |
| `ChipToggleGroup` | `options: {value: string; label: string; swatch?: string; count?: number}[]; values: string[]; onChange(v: string[]); ariaLabel: string; minSelected?: number` | Multi-select chips with `aria-pressed`; used for legends and filters. |
| `Tooltip` | `content: ReactNode; side?; children` | Radix; 180ms; also opens on focus. |
| `Popover`, `Sheet` | `trigger; title; children` | Sheet = Radix Dialog bottom sheet on mobile, right drawer (420px) on desktop. |
| `SearchInput` | `value; onChange; placeholder; ariaLabel` | With clear button. |
| `Button`, `IconButton` | `variant?: 'solid'|'soft'|'ghost'; size?; icon?; ariaLabel (IconButton)` | |
| `DataTable<T>` | see below | |
| `Skeleton` | `variant: 'text'|'kpi'|'chart'|'table'|'block'; rows?: number; height?: number` | Shimmer disabled under reduced motion. |
| `ErrorState` | `title?: string; error: Error; onRetry?: () => void; file?: string` | Copy: "Could not load {file}. The data files are rebuilt at 20:40 IST." + Retry. |
| `EmptyState` | `icon?: ReactNode; title: string; body?: ReactNode; action?: ReactNode` | |
| `DataBoundary` | `state: DataState<T>; skeleton: ReactNode; children: (data: T) => ReactNode; file: string` | The standard loading/error/ready switch every page uses. |
| `Callout` | `tone: 'info'|'warn'|'neutral'; title?: string; icon?: ReactNode; children` | The honesty-layer container. |
| `Meter` | `value: number (0–1); label: string; valueLabel: string; marker?: number; tone?: Tone` | Thin 6px track; for percentiles/breadth. |
| `Delta` | `value: number|null; format?: 'pct'|'pts'|'num'; digits?: number; neutral?: boolean` | Sign + arrow glyph + pos/neg colour; "—" for null. |
| `Money` | `value: number|null; compact?: boolean; digits?: 0|2` | `₹5,00,000` / `₹5.00 L` / `₹1.25 Cr`. |
| `Percent` | `value: number|null; digits?: number; signed?: boolean; colored?: boolean` | |
| `Num` | `value: number|null; digits?: number; suffix?: string` | Mono, tabular. |
| `ThemeToggle` | none | Sun/Moon, `aria-label="Switch to light theme"`. |
| `Reveal`, `StaggerGroup` | `delay?: number; children` | Motion wrappers (2.5). |
| `Kbd`, `Divider`, `VisuallyHidden`, `ExternalLinkA` (`href; children`; adds `target=_blank rel="noopener noreferrer"` + icon + sr-only "opens in new tab") | | |

**`DataTable<T>`**
```ts
interface Column<T> {
  id: string;
  header: string;                 // visible header
  headerTitle?: string;           // tooltip explaining the column
  accessor: (row: T) => string | number | boolean | null;   // used for sorting
  cell?: (row: T) => ReactNode;   // defaults to formatted accessor
  align?: 'left' | 'right' | 'center';   // numeric columns: right + mono
  sortable?: boolean;             // default true
  sortDescFirst?: boolean;        // first click sorts descending (numbers)
  width?: string;                 // CSS width
  hideBelow?: 'sm' | 'md' | 'lg' | 'xl';
  sticky?: boolean;               // first column sticky on horizontal scroll
}
interface DataTableProps<T> {
  columns: Column<T>[];
  rows: T[];
  rowKey: (row: T) => string;
  caption: string;                // sr-only <caption>
  initialSort?: { id: string; dir: 'asc' | 'desc' };
  stickyHeader?: boolean;         // default true
  maxHeight?: string;             // makes the body scroll; header sticks
  dense?: boolean;                // 36px rows instead of 44px
  onRowClick?: (row: T) => void;  // row becomes focusable, Enter/Space activate
  renderExpanded?: (row: T) => ReactNode;
  mobileCard?: (row: T) => ReactNode;   // <768px renders a card list instead of the table
  empty?: ReactNode;
  footer?: ReactNode;
  rowTone?: (row: T) => 'accent' | undefined;  // 2px left accent bar
}
```
Semantic `<table>`; header cells are `<button>`s with `aria-sort`; nulls always last; stable sort; no virtualization; horizontal scroll container with `tabIndex=0` and `role="region" aria-label`.

### 5.2 `components/charts/`
Pure SVG/HTML (safe to import anywhere):
| Component | Props |
|---|---|
| `ChartCard` | `title: string; subtitle?: string; actions?: ReactNode; legend?: ReactNode; children; caption?: ReactNode; source?: string; summary: string; table?: { columns: {key: string; label: string; format?: (v) => string}[]; rows: Record<string, string|number|null>[] }; height?: number; honesty?: 'backtest'|'survivorship'|'none'` — title (h3), plain subtitle, legend row, plot (`role="img"` with `aria-label={summary}`), caption/source line in `text-small fg-3`, and a "View data" toggle (`Table` icon, `aria-expanded`) that swaps the plot for a `DataTable` built from `table` (capped at 400px height). `honesty='backtest'` prints a small "Backtest" badge beside the title. |
| `ChartLegend` | `items: {key: string; label: string; color: string; hidden?: boolean; emphasis?: boolean}[]; onToggle?: (key) => void` — line-key swatch + label in text ink; toggle chips when `onToggle` set. |
| `MiniLine` | `series: {key: string; values: number[]; color: string; emphasis?: boolean}[]; height?: number; log?: boolean; ariaLabel: string; endLabels?: boolean` — axis-less SVG teaser. |
| `Sparkline` | `values: (number|null)[]; width?; height?; color?; zero?: boolean` |
| `BarCell` | `value: number|null; max: number; format: (v) => string` — diverging mini-bar from a centre zero line + the signed number (Universe returns columns). |
| `HBarList` | `rows: {key: string; label: string; value: number; valueLabel: string; marker?: number; markerLabel?: string; emphasis?: boolean; sub?: string}[]; max?: number; refLine?: {value: number; label: string}; ariaLabel: string` — ranked horizontal bars, one hue (`--chart-muted`, emphasis row `--accent`), bars ≤ 14px with 4px rounded end, optional tick marker and a labelled reference line. Rendered as a `<ul>`. |
| `Dumbbell` | `rows: {key: string; label: string; sub?: string; a: number; b: number; emphasis?: boolean}[]; aLabel: string; bLabel: string; format: (v) => string; domain: [number, number]; zeroLine?: boolean; ariaLabel: string` — hollow dot = a, filled dot = b, connector. |
| `HeatGrid` | `rowLabels: {key: string; label: ReactNode}[]; colLabels: string[]; values: (number|null)[][]; format: (v) => string; maxAbs: number; caption: string; colNotes?: Record<string, string>` — a real `<table>` with tinted cells, sticky first column. |
| `chartFormat.ts` | tick/tooltip formatters: `fmtAxisPct`, `fmtAxisMultiple` ("5×"), `fmtAxisDate` (year only for long ranges; "Mar '24" otherwise). |

Recharts-based (`components/charts/recharts/`; never imported by the shell or Overview):
| Component | Props |
|---|---|
| `TimeSeriesChart` | `data: {t: number; [key: string]: number|null}[]` (t = epoch ms); `series: {key: string; label: string; color: string; emphasis?: boolean; dashed?: boolean; area?: boolean}[]; yScale?: 'linear'|'log'; yDomain?: [number|'auto', number|'auto']; yTicks?: number[]; yFormat: (v: number) => string; xFormat?: (t: number) => string; tooltipFormat?: (v: number) => string; refLines?: {y?: number; x?: number; label?: string; tone?: 'neutral'|'warn'}[]; refAreas?: {x1: number; x2: number; label?: string}[]; endLabels?: boolean; endLabelFormat?: (v: number) => string; height?: number (default 360, mobile 260); bars?: {key: string; color: string}` — Lines 1.5px (emphasis 2.5px, drawn last), `dot={false}`, `connectNulls={false}`, hairline solid grid on y only (`--chart-grid`), axis ticks 12px mono `--fg-3`, crosshair cursor `--chart-cursor`, shared `ChartTooltip`, `isAnimationActive={false}`. `endLabels` uses `usePlotArea` + `useYAxisScale` to place labels at line ends with a 14px minimum vertical gap and leader lines; disabled automatically below 640px (legend carries identity). `bars` draws thin columns behind the lines (daily IC). |
| `ColumnChart` | `data: Record<string, string|number|null>[]; xKey: string; series: {key: string; label: string; color: string}[]; stacked?: boolean; yFormat; xFormat?; refLines?; labelLastAndExtremes?: boolean; highlightX?: string; height?` — columns ≤ 24px, 4px top radius, 2px surface gap between stacked segments (stroke = `var(--surface-1)`, strokeWidth 2). |
| `ChartTooltip` | shared `content` component: date/category header, one row per visible series (line-key swatch, label, mono value), sorted by value desc, plan row first and bold. |
| `rechartsTheme.ts` | shared axis/grid/margin props (`margin={{top: 8, right: endLabels ? 132 : 12, bottom: 0, left: 0}}`). |

### 5.3 `components/domain/`
| Component | Props |
|---|---|
| `StatusBanner` | `plan: Plan` — full-width card with 3px left bar in status tone; icon + status word (`text-display`), one-line meaning, reasons list (PAUSED), right column facts (sheet date, rebalance line, crash-trim line). |
| `StatusPill` | `status: PlanStatus | null; compact?: boolean` — top bar. |
| `FreshnessChip` | `stamp: string; label?: string` — "Data 9 Dec, 02:28 IST" + tone from age (≤30h none; ≤78h neutral "over a day old"; >78h warn "stale"). |
| `ActionBadge` | `action: OrderAction; belowOneShare?: boolean` |
| `TierBadge` | `tier: number|null` |
| `EventClassBadge` | `cls: string` (unknown → neutral) |
| `VerdictBadge` | `status: string` |
| `HorizonBadge` | `status: string` |
| `TickerCell` | `ticker: string; sector?: string; flag?: string; inPlan?: boolean` — mono ticker, sector display name as sub-line, `Flag` icon with tooltip when flagged. |
| `StrategySwatch` | `k: StrategyKey | 'momentum_etf'; label?: boolean` |
| `HonestyNote` | `kind: 'backtest' | 'survivorship' | 'not-advice' | 'momentum' | 'intraday'; compact?: boolean` — fixed copy (section 6.0). |
| `DriverChips` | `drivers: string[]` — parses the trailing `(+)`/`(−)` into a small sign glyph + text. |

### 5.4 `lib/` and `data/` API
```ts
// lib/format.ts — all return "—" for null/undefined/NaN; negative sign is U+2212
fmtINR(v, {digits?: 0|2, compact?: boolean}): string   // en-IN grouping; compact: ≥1e7 "₹1.25 Cr", ≥1e5 "₹5.00 L", else full
fmtPct(v, {digits = 1, signed = false}): string        // 0.2137 → "21.4%" / "+21.4%"
fmtPts(v, digits = 1): string                          // −0.02 → "−2.0 pts"
fmtNum(v, digits = 2): string;  fmtInt(v): string      // en-IN grouping: 102700 → "1,02,700"
fmtT(v): string                                        // 5.357 → "t 5.4"
fmtX(v, digits = 1): string                            // 1.768 → "1.8×"
fmtBps(v): string;  fmtSignedInt(v): string            // +39 / −12
// lib/dates.ts
parseStamp(s): Date            // "2026-12-09 02:28:38+05:30" and naive IST "2026-12-08 20:09:50"
fmtDate(isoDate): string       // "8 Dec 2026"
fmtDateShort(isoDate): string  // "8 Dec"
fmtStampIST(s): string         // "9 Dec 2026, 02:28 IST"
fmtTimeIST(s): string          // "20:09"
ageHours(s, now = new Date()): number;  fmtAge(s): string   // "3 h ago", "2 days ago"
dayKeyIST(s): string           // grouping key for the news feed; labelDay(): "Today" / "Yesterday" / "6 Dec"
nowIST(): {h: number; m: number}
// lib/ticker.ts
bare(t: string): string        // strips ".NS"
// lib/series.ts
toRows(dates: string[], cols: Record<string, (number|null)[]>): {t: number; [k: string]: number|null}[]
clampDates(dates: string[], maxIso: string): string[]
sliceFrom(rows, fromT: number);  rebase(rows, keys: string[]): rows   // divide by first non-null in range
rangeStart(lastT: number, range: 'all'|'10y'|'5y'|'3y'|'1y'): number
// lib/sort.ts: compareNullable; lib/csv.ts: toCSV(rows, columns), downloadText(name, text), copyText(text)
// lib/stats.ts: sum, max, min, groupBy, countBy
// data/useData.ts
type DataState<T> = {status: 'loading'} | {status: 'error'; error: Error; retry: () => void} | {status: 'ready'; data: T}
useData<K extends DataFile>(name: K): DataState<DataFiles[K]>
useDataAll<K extends DataFile[]>(...names): DataState<{[P in K[number]]: DataFiles[P]}>
// data/constants.ts
STRATEGY_ORDER, STRATEGY_META (short label, css var), DEFAULT_VISIBLE = ['plan','momentum30','niftybees','ew100'],
SECTOR_LABEL, EVENT_CLASS_META (label, css var, icon, effect-in-plan copy), ACTION_ORDER = ['SELL','TRIM','BUY','ADD','HOLD'],
STATUS_META (word, sentence, tone, icon), LIMIT_BAND = 0.003, MARKET_OPEN = '09:15', MARKET_CLOSE = '15:30'
```
`vitest` cases required: `fmtINR(500000) === '₹5,00,000'`, `fmtINR(500000,{compact:true}) === '₹5.00 L'`, `fmtINR(12500000,{compact:true}) === '₹1.25 Cr'`, `fmtINR(1210.5,{digits:2}) === '₹1,210.50'`, `fmtPct(-0.370749,{signed:true}) === '−37.1%'`, `fmtPct(0.2137,{signed:true}) === '+21.4%'`, `fmtInt(102700) === '1,02,700'`, `fmtPct(null) === '—'`, `parseStamp('2026-12-09 02:28:38+05:30').toISOString() === '2026-12-08T20:58:38.000Z'`, `fmtStampIST(...) === '9 Dec 2026, 02:28 IST'`, `clampDates([... '2026-12-11'], '2026-12-08')` last === `'2026-12-08'`.

### 5.5 TypeScript types (`src/data/types.ts`, derived from the actual JSON)
```ts
export type ISODate = string;     // "2026-12-08"
export type Stamp = string;       // "2026-12-09 02:28:38+05:30"
type Open<T extends string> = T | (string & {});

// ---- meta.json
export interface ScheduleJob { time: string; job: string; what: string }   // time: "09:05" or "08:00-15:00"
export type HorizonStatus = Open<'live' | 'tracking' | 'avoid only' | 'no calls' | 'gated'>;
export interface Horizon { horizon: string; status: HorizonStatus; note: string }
export interface Meta {
  generated_at: Stamp; name: string; market: string; disclaimer: string;
  schedule: ScheduleJob[]; horizons: Horizon[];
}

// ---- plan.json
export type PlanStatus = 'ACTIVE' | 'HALF-SIZE' | 'PAUSED';
export type OrderAction = 'BUY' | 'ADD' | 'TRIM' | 'SELL' | 'HOLD';
export interface Order {
  action: OrderAction; ticker: string;            // "ADANIGREEN.NS"
  sector: string; qty: number;                    // signed share delta; 0 for HOLD
  target_qty: number; price: number;
  limit_low: number; limit_high: number;          // price × (1 ∓ 0.003)
  target_weight: number;                          // fraction of NAV
  tier: number | null; z: number | null;
  note: string;                                   // tax/lot notes; may contain **markdown bold**; "" today
  est_cost: number; flag: string;                 // "" or "MATERIAL: …"
}
export interface Regime {
  nifty_vs_200d: number; vol_20d: number; vol_pctile_3y: number; breadth_50d: number; crash_state: boolean;
}
export interface Checks {
  missing: string[]; nse_checked: boolean; max_diff: number | null; mismatch: string[];
  bands: Record<string, number>;                  // ticker → band %
  surveillance: Record<string, string> | null;    // null = lists not reachable
}
export interface Coefficients { flips: number | null; norm_ratio: number | null; alert: boolean }
export interface Guardrail { metric: string; value: string; limit: string; pass: boolean }
export interface Plan {
  generated_at: Stamp; date: ISODate; status: PlanStatus; reasons: string[];
  rebalance_due: boolean; crash_trim: boolean; tax_ideas: string[];
  realized_this_fy: { stcg?: number; ltcg?: number };
  last_rebalance: ISODate | null; next_rebalance: ISODate | null;
  nav: number; cash: number; holdings_file: boolean;
  regime: Regime; checks: Checks; coefficients: Coefficients;
  orders: Order[]; guardrails: Guardrail[];
  drivers: Record<string, string[]>;              // ticker.NS → ["momentum and trend (+)", "volatility and risk (−)"]
  risk_contribution: Record<string, number>;      // ticker.NS → share of portfolio risk (sums to 1)
  flags: Record<string, string>;                  // ticker.NS → "CLASS: summary…" (also non-plan tickers)
  sector_weights: Record<string, number>;         // sector → weight of NAV, sorted desc
  source: string;
}
export type PlanFile = Plan | { generated_at: Stamp; sector_weights: Record<string, number>; source: string };
export const hasPlan = (p: PlanFile): p is Plan => typeof (p as Plan).status === 'string';

// ---- universe.json
export interface Stock {
  ticker: string; sector: string; price: number;
  ret_1m: number | null; ret_3m: number | null; ret_1y: number | null;
  vol: number | null;                              // 63-day annualised
  liquidity_rank: number | null;                   // 1 = most traded
  eligible: boolean;                               // in the 100 most traded
  score_pct: number | null; tier: number | null; z: number | null;   // null when not eligible
}
export interface Universe { generated_at: Stamp; as_of: ISODate; model: string; stocks: Stock[] }

// ---- performance.json
export type StrategyKey = 'plan' | 'optimiser' | 'old_plan' | 'ew100' | 'momentum30' | 'niftybees';
export type SinceKey = 'plan' | 'ew100' | 'momentum_etf' | 'niftybees';
export interface StrategySummary {
  key: StrategyKey; label: string; cagr_pre_tax: number; cagr_after_tax: number;
  sharpe: number | null; max_drawdown: number | null; volatility: number | null; turnover: number | null;
}
export type SeriesBlock<K extends string> = { dates: ISODate[] } & Partial<Record<K, number[]>>;
export interface Performance {
  generated_at: Stamp; period: [ISODate, ISODate];
  labels: Partial<Record<StrategyKey, string>>; notes: string[];
  summary: StrategySummary[];
  growth: SeriesBlock<StrategyKey>;       // weekly, growth of 1
  drawdown: SeriesBlock<StrategyKey>;     // weekly, ≤ 0
  yearly: { years: number[] } & Partial<Record<StrategyKey, number[]>>;
  since_etf: SeriesBlock<SinceKey> & { start: ISODate; labels: Partial<Record<SinceKey, string>> };
}

// ---- research.json
export interface LadderRow {
  horizon: '3m' | '1m'; variant: string; description: string;
  ic: number; ic_t: number; top_vs_avg: number; top_t: number;
  size_exposure: number; size_neutral: number; size_neutral_t: number;
}
export type VerdictStatus = Open<'adopted' | 'rejected' | 'flag only' | 'flag + no adding'>;
export interface Verdict { area: Open<'Model' | 'Portfolio' | 'Events' | 'Intraday'>; change: string; result: string; status: VerdictStatus }
export interface RobustnessCheck { check: string; value: string; verdict: string }
export interface SurvivorshipYear { year: number; top100_ever: number; missing: number; share_missing: number; examples: string }
export interface EventStudyRow {
  class: string; events: number; already_gone: number; after_5d: number; t: number;
  tail: number; tail_control: number; rule: string;
}
export interface AccountRow { account: string; after_tax: number }
export interface Research {
  generated_at: Stamp; ladder: LadderRow[]; verdicts: Verdict[]; robustness: RobustnessCheck[];
  survivorship: SurvivorshipYear[]; events: EventStudyRow[]; accounts: AccountRow[]; notes: string;
}

// ---- tracker.json
export interface TrackerVariant {
  key: Open<'base' | 'long' | 'nomarket' | 'sector_long'>; label: string;
  ic: number; ic_t: number; tmb: number; tmb_t: number; days: number; ic_pos_share: number;
}
export interface TrackerCurrent {
  dates?: ISODate[]; ic?: number[]; ic_roll20?: (number | null)[]; tmb_cum?: number[];
  by_snapshot?: { snapshot: string; ic: number }[];      // "09:45" … "14:45"
}
export interface Tracker {
  generated_at: Stamp; comparison: TrackerVariant[]; current: TrackerCurrent;
  live_days: { date: string; rows: number }[]; cost_floor: number; schedule: string[];
}

// ---- news.json
export type EventClass = 'HARD_VETO' | 'CATALYST_NEG' | 'CATALYST_POS' | 'EARNINGS' | 'MATERIAL';
export interface Filing { time: string; ticker: string; class: Open<EventClass>; summary: string; link: string }
export type MonthlyCounts = { month: string } & Partial<Record<EventClass, number>>;   // month "2023-01"
export interface News {
  generated_at: Stamp; recent: Filing[]; monthly: MonthlyCounts[];
  classes?: EventClass[]; total_filings?: number; material?: number;
}

export interface DataFiles { meta: Meta; plan: PlanFile; universe: Universe; performance: Performance; research: Research; tracker: Tracker; news: News }
export type DataFile = keyof DataFiles;
```

---

## 6. Pages: wireframes, bindings, chart specs, copy

### 6.0 Honesty layer (fixed copy in `HonestyNote`)
- `not-advice`: "Research output, not investment advice. The system never places orders." (also from `meta.disclaimer`)
- `backtest`: "Backtest, not a promise. Out of sample, after costs of 0.20% a side."
- `survivorship`: "The stock list is today's, so every backtest except NIFTYBEES and the real ETF is flattered by survivorship: about 7% a year."
- `momentum`: "After the India market, size, value and momentum factors the remaining alpha is +1.6% a year (t 0.7): not significant. Most of the edge is momentum exposure."
- `intraday`: "The intraday signal is real but smaller than trading costs. It is tracked, not traded."
Placement rule: every card that shows a backtest number carries the "Backtest" badge; the Performance and Research pages open with a `Callout` (survivorship); the footer always carries `not-advice`.

---

### 6.1 Overview (`#/`) — Package A. Loads `meta`, `plan`, `performance`, `tracker`, `news` (each section has its own `DataBoundary`; a failed file never blanks the page).

```
┌ StatusBanner ────────────────────────────────────────────────────────────────┐
│ ● Active        The 3-month sleeve runs at full size.     Sheet for 8 Dec 2026│
│                                                           Rebalance: due today│
└──────────────────────────────────────────────────────────────────────────────┘
[Callout neutral, only if !holdings_file] No holdings.json yet: an empty account of ₹5,00,000 is assumed.
┌ KPI ─────┐┌ KPI ─────┐┌ KPI ──────┐┌ KPI ──────┐
│ ACCOUNT  ││ ORDERS   ││ POSITIONS ││ GUARDRAILS│     (4-up desktop, 2×2 mobile)
│ ₹5,00,000││ 29       ││ 29        ││ 7 of 7    │
│ cash …   ││ est. ₹917││ largest…  ││ all pass  │
└──────────┘└──────────┘└───────────┘└───────────┘
┌ Market regime (card, 5/12) ───────┐┌ Data checks (card, 7/12) ─────────────────┐
│ NIFTY vs 200-day avg     +8.6%    ││ ✓ Closes        All eligible stocks have… │
│ 20-day volatility 13.8%  ▮▮▮▯ 77th││ ✓ NSE cross-check  Max difference 0.00%…  │
│ Above 50-day avg  76%    ▮▮▮▯     ││ ✓ Surveillance  0 under ASM/GSM           │
│ Crash-risk state         Off      ││ ✓ Price bands   0 on a 2% or 5% band      │
│                                   ││ ✓ Model stability 0% changed sign; 1.00   │
└───────────────────────────────────┘└───────────────────────────────────────────┘
┌ What to do next (7/12) ───────────────────┐┌ Backtest vs index funds (5/12) [Backtest]┐
│ Top orders (5 rows: action ticker qty lim)││ MiniLine (log): plan, Momentum 30, NIFTY  │
│ "Sell first, then buy."   View all 29 →   ││ After tax: plan +20.0% · M30 +22.0% · …   │
└───────────────────────────────────────────┘│ one honest sentence        Performance → │
                                             └───────────────────────────────────────────┘
┌ Horizons (6 chips in a row, scroll on mobile) ───────────────────────────────┐
┌ Latest filings (7/12) ────────────────────┐┌ Live scorecard (5/12) ─────────────────┐
│ 6 newest items  ·  flags on plan stocks   ││ Not started. (explanation)              │
└───────────────────────────────────────────┘└─────────────────────────────────────────┘
```

Bindings:
- **StatusBanner**: `plan.status`, `plan.reasons[]`, `plan.date`, `plan.rebalance_due`, `plan.last_rebalance`, `plan.next_rebalance`, `plan.crash_trim`. Sentences: ACTIVE "The 3-month sleeve runs at full size."; HALF-SIZE "Crash-risk state is on. Half the sleeve waits in NIFTYBEES at the next rebalance."; PAUSED "No changes today. Fix the data problems first:" + reasons as a list. Rebalance line: due → "Rebalance: due today" (+ " (last {last_rebalance})" if set); not due → "Rebalance: not due; next about {next_rebalance}"; `crash_trim` → extra line "Crash-risk trim to half size today". If `!hasPlan` → `EmptyState` "No rebalance sheet yet. The server writes it at 20:15 IST."
- **KPI Account**: value `fmtINR(plan.nav)`; sub "Cash {fmtINR(plan.cash)}"; caveat "Assumed" if `!holdings_file`.
- **KPI Orders today**: `orders.filter(o => o.qty !== 0).length`; sub: counts by action ("29 buy") + "est. cost {fmtINR(sum(est_cost))}". Links to `#/plan`.
- **KPI Positions after orders**: `orders.filter(o => o.target_qty > 0).length`; sub: `guardrails.find(g => g.metric === 'Largest stock')?.value` prefixed "Largest ".
- **KPI Guardrails**: `{pass count} of {guardrails.length}`; tone pos if all pass else warn; sub "All pass" or failing metric names.
- **Regime**: `plan.regime.nifty_vs_200d` (signed pct, `Delta`), `vol_20d` + `Meter value=vol_pctile_3y` ("77th percentile of 3 years"), `breadth_50d` + `Meter`, `crash_state` → Badge "Off" (neutral) / "On" (warn).
- **Data checks** (icon + label + sentence; tone pos unless stated): missing → `checks.missing.length === 0` ? "All eligible stocks have a close" : "{n} missing: {first 5 bare tickers}" (warn); NSE → `nse_checked` ? "Max difference {fmtPct(max_diff, {digits: 2})}; {mismatch.length} excluded" : "NSE bhavcopy not available yet (cross-check not done)" (warn); surveillance → null ? "Lists not reachable" (warn) : "{n} under ASM/GSM"; bands → "{n} on a 2% or 5% price band"; model → `flips === null` ? "First run: nothing to compare yet" (neutral) : "{fmtPct(flips, {digits: 0})} of the main coefficients changed sign; size ratio {norm_ratio.toFixed(2)}" (neg if `coefficients.alert`).
- **What to do next**: top 5 of `orders.filter(qty !== 0)` sorted by ACTION_ORDER then `target_weight` desc: `ActionBadge`, `bare(ticker)`, `fmtSignedInt(qty)`, limit "₹{limit_low}–{limit_high}" (1 decimal). Footer text "Sell first, then buy. Limits are ±0.3% around the last close." If no orders: "No orders today. Keep the current positions."
- **Backtest teaser**: `MiniLine log` with `performance.growth.plan/momentum30/niftybees` (those present). Three figures from `summary[].cagr_after_tax`. Sentence, computed: if plan < momentum30: "In the backtest the plan did not beat a Momentum 30 index fund after tax ({plan} vs {m30} a year). It beat the equal-weight basket by {plan − ew100 in pts}." else "In the backtest the plan beat a Momentum 30 index fund after tax by {pts}." Always followed by compact `HonestyNote kind="survivorship"`.
- **Horizons**: `meta.horizons[]` → chip per row: horizon name, `HorizonBadge`, note in tooltip and as sub-line on desktop.
- **Latest filings**: `news.recent.slice(0, 6)`: `fmtTimeIST` + day label, ticker, `EventClassBadge`, summary clamped to 2 lines, link. Above it, if any `orders[].flag !== ''`: "Flags on plan stocks: ETERNAL, GRASIM, TECHM, UNIONBANK" as chips with the flag text in a tooltip.
- **Live scorecard**: static honest block (G15): title "Live scorecard", body "Not started. Once you trade and save holdings.json, the sheet tracks the account against NIFTYBEES, the Momentum 30 ETF and the equal-weight basket. That record, not the backtest, is the test that matters." If `tracker.live_days.length > 0` add "Intraday tracker: {n} live days recorded."

---

### 6.2 Plan (`#/plan`) — Package B. Loads `plan` (+ `meta` not needed).

```
Page: "Rebalance sheet"  ·  "8 Dec 2026 · research output; you place the orders"     [Copy orders] [CSV]
┌ StatusBanner (same component) ───────────────────────────────────────────────┐
┌ Summary strip: Account ₹5,00,000 · Invested after orders ₹4,58,488 (91.7%) · Cash left ₹41,512 ·
│                Est. costs ₹917 (18 bps) · Est. tax ₹0 · Turnover 45.8%       │
┌ Orders ──────────────────────────────────────── [All 31 | Orders 29 | Unchanged 2] ┐
│ Action  Stock        Qty  Ref price  Limit band        Weight   Tier  z    Why        Risk  Cost │
│ ▲ BUY   SONACOMS     +39  ₹977.70    ₹974.8–980.6   ▮▮▮ 7.6%   10  +2.33  momentum +…  9.6%  ₹76 │
│ …                                                                                              │
│ "Sell first, then buy. Limit band ±0.3% around the last close; check the 09:46 tracker        │
│  snapshot before buying a stock that opens far from it."                                      │
└────────────────────────────────────────────────────────────────────────────────────────────────┘
┌ Sector weights (6/12) ──────────────┐┌ Risk share vs weight (6/12) ───────────────┐
│ ranked bars + 35% limit line        ││ ranked bars (risk) with tick (weight)      │
└─────────────────────────────────────┘└─────────────────────────────────────────────┘
┌ Guardrail audit (7/12) ─────────────┐┌ Tax ideas (5/12) ──────────────────────────┐
│ Check | Plan | Limit | Pass         ││ list or empty state                        │
└─────────────────────────────────────┘└─────────────────────────────────────────────┘
┌ Flags on other stocks ────────────────────────────────────────────────────────┐
```

- **Summary strip** (definition list): `nav`; invested = `Σ target_qty × price` and `/nav`; cash left = `nav − invested`; costs/tax/turnover = the `value` strings of guardrails "Estimated costs", "Estimated tax on sales", "One-way turnover this run".
- **Orders table** (`DataTable<Order>`, default sort: ACTION_ORDER then weight desc; `rowTone` none):

| Column | Binding | Format |
|---|---|---|
| Action | `action` | `ActionBadge`; G8 rows show "Below one share" with tooltip "The target of {fmtINR(target_weight × nav)} is less than one share at {fmtINR(price, 2)}." |
| Stock | `bare(ticker)`, `sector` | `TickerCell` with `flag` |
| Qty | `qty` | `fmtSignedInt`; mono; 0 → "—" |
| Ref price | `price` | `fmtINR(…, {digits: 2})` |
| Limit band | `limit_low`, `limit_high` | "₹974.8–980.6" (1 decimal, mono) |
| Weight | `target_weight` | pct 1dp + thin bar scaled to max weight |
| Tier | `tier` | `TierBadge` |
| z | `z` | signed 2dp; header tooltip "Size-neutral z-score among the 100 most traded" |
| Why | `plan.drivers[ticker]` | `DriverChips`; header tooltip "The two feature groups that moved the score most" |
| Risk | `plan.risk_contribution[ticker]` | pct 1dp; `hideBelow: 'xl'` |
| Notes | `note` | render `**bold**` as `<strong>`; "—" if empty; `hideBelow: 'lg'` |
| Est. cost | `est_cost` | `fmtINR` 0dp |

  Filter `Segmented`: All / Orders (`qty !== 0`) / Unchanged (`qty === 0`). Row click opens a `Sheet` "Why {TICKER}": weight, tier, z, both drivers, risk share, flag text in full, note, and the line "Held mainly to balance risk against the equal-weight basket." when `tier !== null && tier <= 6` (rule from `sheet.py`). `mobileCard`: line 1 `ActionBadge` + ticker + signed qty (right); line 2 limit band (mono) + weight; line 3 tier + drivers.
  **Copy orders** → TSV of rows with `qty !== 0`: `action, ticker (bare), qty, limit_low, limit_high` rounded to 2dp; toast-less confirmation (button label flips to "Copied" for 2s, `aria-live="polite"`). **CSV** → `quantmodel-orders-{date}.csv` with all columns.
- **Sector weights** (`HBarList`, no donut: ranked bars compare close values exactly): rows from `Object.entries(plan.sector_weights)` (already sorted), label `SECTOR_LABEL`, `valueLabel` pct 1dp, `refLine: {value: 0.35, label: 'Limit 35%'}`, max = 0.40. Caption: "Share of the account after today's orders. {fmtPct(1 − Σweights)} stays in cash." Summary sentence for aria: "Largest sector Financials at 26.3%, under the 35% limit."
- **Risk share vs weight** (`HBarList`): rows = orders with `target_qty > 0`, sorted by risk share desc, top 12 with "Show all {n}" toggle; `value` = `risk_contribution[ticker]`, `marker` = `target_qty × price / nav`, `markerLabel: 'Weight'`. Subtitle: "Bar: share of portfolio risk. Tick: share of the money. A bar past its tick means the stock carries more risk than its weight."
- **Guardrail audit**: table from `plan.guardrails[]`: Check (`metric`), Plan (`value`), Limit (`limit` or "—"), Status badge (Pass / Check). Caption: "Limits are checked on the plan after whole-share rounding."
- **Tax ideas**: `plan.tax_ideas[]` as a list under the sub-line "Optional. India has no wash-sale rule, but check with your tax adviser." Empty: "No tax ideas today." Below, if present: "Realised this financial year: short-term {fmtINR(stcg)}, long-term {fmtINR(ltcg)}."
- **Flags on other stocks**: `Object.entries(plan.flags)` whose ticker is not in orders with `target_qty > 0`: ticker, `EventClassBadge` (parsed, G13), remaining text. Sub-line: "Flags never trade by themselves. A HARD_VETO stops adding for 10 sessions; everything else is for you to read."

---

### 6.3 Universe (`#/universe`) — Package B. Loads `universe`, `plan` (for the "In plan" join; if plan fails, the page still works without it).

```
Page: "Universe"  ·  "182 stocks ranked by the 3-month model · as of 8 Dec 2026"
[Search ticker…] [Eligibility: All | 100 most traded | Others] [Top tiers 8–10] [In plan]  Sector ▾ (popover, 11 checkboxes)
Showing 182 of 182                                                    (mobile: column set [Signal | Returns | Risk])
┌ # │ Stock        │ Tier │  z    │ Score │   1M     │   3M     │   1Y     │ Vol  │ Liq │ Price    ┐
│ 1 │ SOLARINDS  ● │ 10   │ +2.58 │ 100   │ ▮ +9.3%  │ ▯ −5.8%  │ ▮▮ +52.7%│ 45%  │ 44  │ ₹20,250  │
└───────────────────────────────────────────────────────────────────────────────────────────────────┘
┌ Top tiers by sector (card) ───────────────────────────────────────────────────┐
```

- Header: `universe.stocks.length`, `universe.as_of`, `universe.model` (sub-line "Model: v3 (size-neutral Ridge, 3-month target)").
- **Table** (`DataTable<Stock>`, `maxHeight: calc(100dvh - 260px)`, dense, sticky header, sticky first column, default sort `score_pct` desc):

| Column | Binding | Notes |
|---|---|---|
| # | row index in current sort | not sortable |
| Stock | `ticker`, `sector` | `TickerCell`; `inPlan` dot (accent) when `plan.orders` has `bare(ticker)` with `target_qty > 0`; tooltip "In today's plan" |
| Tier | `tier` | `TierBadge`; sortDescFirst |
| z | `z` | signed 2dp |
| Score | `score_pct` | `Math.round(×100)`; header tooltip "Percentile among the 100 most traded" |
| 1M / 3M / 1Y | `ret_1m`, `ret_3m`, `ret_1y` | `BarCell` with max = 0.25 / 0.40 / 1.00 (clipped), signed pct 1dp |
| Vol | `vol` | pct 0dp; tooltip "63-day volatility, annualised" |
| Liq | `liquidity_rank` | int; tooltip "1 = most traded" |
| Price | `price` | `fmtINR` 2dp when < 1000 else 0dp |

  Eligibility is shown by the Tier cell (null tier = dashed "—") plus a muted row (`fg-2`) for non-eligible stocks. Row hover highlight; no row click.
- **Filters** (component state): search (`ticker` contains, case-insensitive); eligibility Segmented on `eligible`; "Top tiers 8–10" chip (`tier >= 8`); "In plan" chip; Sector popover with checkbox per sector present in the data (count beside each). "Showing n of 182" with `aria-live="polite"`. A "Clear filters" ghost button appears when any filter is active. Empty: "No stocks match these filters."
- **Mobile (<768px)**: columns Stock + the chosen set: Signal (Tier, z, Score) / Returns (1M, 3M, 1Y) / Risk (Vol, Liq, Price), via `Segmented`.
- **Top tiers by sector** (`HBarList`): per sector, `count(tier >= 8) / count(eligible)`; `valueLabel` "{k} of {n}"; sorted by share. Subtitle: "Share of each sector's eligible stocks in tiers 8–10." Caption: "A tilt, not a recommendation: the optimiser caps any sector at 35%."
- Footnote: "Tiers are deciles of the model's score among the 100 most traded stocks (10 = best). The other 82 stocks are tracked but cannot enter the plan."

---

### 6.4 Performance (`#/performance`) — Package C. Loads `performance`.

```
Page: "Performance"  ·  "Out-of-sample backtest, 11 Feb 2013 – 8 Dec 2026"
[Callout warn-neutral] performance.notes[0]  /  performance.notes[1]   (survivorship)
┌ Headline row (3 KPI, all with "Backtest" badge) ─────────────────────────────┐
│ THE PLAN, AFTER TAX +20.0% a yr │ VS MOMENTUM 30 (REPLICA) −2.0 pts │ VS NIFTYBEES +8.6 pts │
┌ Growth of ₹1 ───────────────── [All|10Y|5Y|3Y|1Y]  [Log|Linear]   legend chips (6, toggle) ┐
│ log-scale multi-line, plan emphasised, end labels                                           │
┌ Drawdown ────────────────────────────────────────────────────────────────────────────────────┐
┌ Summary table ───────────────────────────────────────────────────────────────────────────────┐
┌ Year by year ──────────────────────────────────────── [Returns | Minus NIFTYBEES] ───────────┐
┌ Since a real Momentum 30 ETF has traded (Sep 2022 →) ────────────────────────────────────────┐
```

Page state shared by Growth and Drawdown: `visible: StrategyKey[]` (default `DEFAULT_VISIBLE ∩ present keys`; `minSelected: 1`), `range` (default `all`), `scale` (default `log`).

- **Headline KPIs** from `summary`: plan `cagr_after_tax`; `plan − momentum30` (pts, `Delta`, sub "Momentum 30 replica {m30} after tax"); `plan − niftybees` (pts). Under the row one sentence: "Before tax the plan made {plan.cagr_pre_tax} a year; tax and costs are already in the after-tax figure."
- **Growth of ₹1** (`ChartCard honesty="backtest"` + `TimeSeriesChart`):
  - data: `toRows(clampDates(growth.dates, period[1]), growth)`; then `sliceFrom(rangeStart)` and `rebase` to 1.00 at the range start.
  - x: time; ticks = years (every 2 years for All; mobile every 4). y: `scale` log (default) with ticks chosen from `[0.5, 1, 2, 5, 10, 20]` within the domain, `yFormat = v => '₹' + v` ("₹1", "₹10"); linear option uses auto ticks.
  - series: visible keys in STRATEGY_ORDER; plan `emphasis`; colours from tokens.
  - annotations: `refLines: [{y: 1, label: 'Start: ₹1'}]`; end labels "The plan ₹14.54" etc. (`endLabelFormat = v => '₹' + v.toFixed(2)`).
  - tooltip: date "Fri 13 Mar 2020"; rows "₹x.xx".
  - title "Growth of ₹1"; subtitle "Before tax, after costs. Log scale: equal distances are equal percentage moves."; caption "Weekly closes. Every line except NIFTYBEES uses today's stock list (survivorship)."; summary (aria): "From Feb 2013 to Dec 2026, ₹1 grew to ₹{plan} in the plan, ₹{m30} in the Momentum 30 replica and ₹{nifty} in NIFTYBEES."
  - "View data": year-end values per visible strategy.
- **Drawdown** (`TimeSeriesChart`, height 220): data from `drawdown` (same clamp and range; not rebased); y domain `[min − 0.02, 0]`, `yFormat = fmtAxisPct`; plan drawn with `area: true` (10% wash) + line; other visible series as 1.5px lines; `refLines: [{y: 0}]`; a labelled dot at the plan's minimum: "{fmtPct(min)} · {fmtDate}". Title "Drawdown"; subtitle "Fall from the previous peak."; caption "Weekly closes, so shallower than the daily worst in the table ({fmtPct(summary.plan.max_drawdown)})."
- **Summary table** (`DataTable<StrategySummary>`, default sort `cagr_after_tax` desc so the Momentum 30 replica sits honestly on top; `rowTone` accent for `plan`): Strategy (`StrategySwatch` + `label`), "Before tax" (`cagr_pre_tax`, signed pct 1dp), "After tax" (`cagr_after_tax`, bold), Sharpe (2dp), "Max drawdown" (pct 1dp), Volatility (pct 1dp), "Turnover a year" (`fmtX`, null → "—"). Footer: "CAGR 2013–2026. Funds pay long-term tax at the end and an expense ratio." Mobile: columns Strategy, After tax, Max drawdown; rest in `renderExpanded`.
- **Year by year** (`HeatGrid`): rows = present strategies in STRATEGY_ORDER; cols = `yearly.years` (first and last get `*`); values = `yearly[key]`; toggle "Minus NIFTYBEES" subtracts `yearly.niftybees` per year (NIFTYBEES row then hidden); `maxAbs` 0.6 (returns) / 0.4 (excess); format signed pct 0dp. Title "Year by year"; subtitle "Calendar-year return before tax."; footnote "* 2013 starts 11 Feb; 2026 runs to 8 Dec." (from `period`). Mobile: horizontal scroll, sticky first column.
- **Since a real ETF** (`ChartCard` + `TimeSeriesChart`, linear): data from `since_etf` (clamped); series order plan, momentum_etf, niftybees, ew100 with `since_etf.labels`; `yFormat = v => '₹' + v.toFixed(1)`; `refLines: [{y: 1}]`; end labels with final values (plan ₹2.23, equal-weight ₹2.11, ETF ₹1.61, NIFTYBEES ₹1.56). Title "Since a real Momentum 30 ETF has traded"; subtitle "Growth of ₹1 from 1 Sep 2022, before tax."; caption "The ETF and NIFTYBEES are real funds with real costs. The plan and the equal-weight basket are backtests on today's stock list, so their lead is overstated."

---

### 6.5 Research (`#/research`) — Package D. Loads `research`.

```
Page: "Research"  ·  "What was tested, what was adopted, what was rejected"
[Callout] HonestyNote momentum + survivorship;  research.notes as source line
┌ Verdicts ── "17 changes tested: 6 adopted, 8 rejected, 3 kept as flags"  [All|Adopted|Rejected|Flags] ┐
│ Model (6)        │ Portfolio (5)     │ Events (3)       │ Intraday (3)      │   (4 columns; accordion on mobile)
│ card: change / result / badge                                                │
┌ Variant ladder ───────────────────────────────────────────── [3 months | 1 month] ┐
│ dumbbell: raw top-fifth edge ○ → size-neutral ●, v0…v10; v3 highlighted + table   │
┌ Robustness checks (6 rows) ──────────┐┌ Survivorship gap by year (columns) ────────┐
┌ Event study (table) ─────────────────────────────────┐┌ Account size (bars) ───────┐
```

- **Verdicts board**: group `research.verdicts` by `area` in the order Model, Portfolio, Events, Intraday. Card = `change` (h3), `result` (small, fg-2), `VerdictBadge`. Counts computed from data: adopted = `status === 'adopted'`, rejected = `'rejected'`, flags = starts with `'flag'`. Filter `Segmented`. Rejected cards are not dimmed (they are results, not failures).
- **Variant ladder** (`ChartCard` + `Dumbbell` + adjacent columns), rows = `ladder.filter(horizon)` in file order:
  - label `variant` (mono) + `description` as sub; `a = top_vs_avg` (hollow, "Raw"), `b = size_neutral` (filled, "Size-neutral"); `emphasis` when `variant === 'v3'` (accent; others `--chart-muted`); domain `[0, 0.045]` for 3m and `[0, 0.012]` for 1m; `zeroLine`; format pct 2dp.
  - right-hand columns (desktop): "Size-neutral" pct 2dp + `fmtT(size_neutral_t)`, "IC" 3dp + `fmtT(ic_t)`, "Size tilt" (`size_exposure`, 2dp, mini diverging bar, domain −0.7…0.1).
  - title "Variant ladder"; subtitle "Top fifth minus the average stock, per {quarter|month}. Hollow: raw. Filled: after removing the size tilt."; caption "v0–v2 look strong only because they lean on smaller stocks; the edge shrinks once size is removed. v3 (current) has no size tilt, so its dots coincide. Later variants do not clearly improve on it."; "View data" = all nine fields.
  - Mobile: dumbbell full width with label above each row; extra columns via "View data".
- **Robustness checks**: list from `research.robustness`: `check` (body), `value` (mono, `text-h2`), `verdict` (fg-2 with `Scale` icon). Neutral tone throughout (do not infer tone from text). Title "Does it survive scrutiny?"; subtitle "Factor attribution, overfitting and survivorship tests."
- **Survivorship gap** (`ColumnChart`): data `research.survivorship`; x `year`; y `share_missing` (`fmtAxisPct`, domain 0–0.5); one series in `--chart-muted`, `labelLastAndExtremes` (labels on 2013, min 2020, 2026); tooltip "{missing} of {top100_ever} stocks that were in the top 100 during {year} are not in today's list · e.g. {examples}". Title "Stocks missing from the backtest"; subtitle "Share of each year's 100 most traded stocks that today's list does not contain."; caption "Missing stocks include delisted and merged names. This is why backtests on today's list are flattered."
- **Event study** (`DataTable<EventStudyRow>`): Class (`EventClassBadge`), Events (`fmtInt`), "Already gone" (`already_gone`, signed pct 2dp; tooltip "Move before the first possible trade"), "5 days after" (`after_5d` signed pct 1dp + `fmtT(t)`), "Fell > 5% in 5 days" (`tail` vs `tail_control`: "13.5% vs 6.5% others" with a two-bar mini comparison), Rule. Caption: "The price reaction happens before the system can trade; nothing is left to avoid afterwards. So filings are flags, not trades."
- **Account size** (`HBarList`): `research.accounts`; `value = after_tax`, max 0.25, `valueLabel` signed pct 1dp. Title "Does account size matter?" [Backtest badge]; subtitle "After-tax return a year with whole shares."; caption "Small accounts lose about a point to whole-share rounding."

---

### 6.6 Intraday (`#/intraday`) — Package D. Loads `tracker`.

```
Page: "Intraday tracker"  ·  "Tracked, not traded"
[Callout info] HonestyNote intraday
┌ KPI: RANK CORRELATION (IC) 0.048 (t 9.0) │ DAYS WITH IC > 0  72% │ TOP − BOTTOM A DAY 0.08% (t 5.9) │ COST FLOOR 0.15% a round trip │
┌ Cumulative top-minus-bottom vs the cost floor ───────────────────────────────┐
┌ Daily IC with 20-day average ────────────────────────────────────────────────┐
┌ IC by snapshot time (6/12) ───────────┐┌ Variants compared (6/12) ───────────┐
┌ Schedule (3 steps) ───────────────────┐┌ Live days ─────────────────────────┐
```

`cur = comparison.find(v => v.key === 'sector_long') ?? comparison.at(-1)`. If `!tracker.current.dates?.length` → charts replaced by `EmptyState` "No backtest records on this machine yet."

- **KPIs**: `cur.ic` (3dp) + `fmtT(cur.ic_t)`; `cur.ic_pos_share` (pct 0dp, sub "{cur.days} sessions"); `cur.tmb` (pct 2dp) + `fmtT(cur.tmb_t)`; `tracker.cost_floor` (pct 2dp), sub "The spread covers {fmtPct(cur.tmb / cost_floor, {digits: 0})} of it".
- **Cumulative spread vs cost floor** (`TimeSeriesChart`): rows from `current.dates`, `tmb_cum`, plus derived `cost = cost_floor × (i + 1)`; series: "Top fifth minus bottom fifth, before costs" (`--accent`, emphasis) and "Cost of one round trip a day" (`--chart-muted`, `dashed: true` — a threshold, so dashing is correct here); `yFormat = fmtAxisPct`; `refLines: [{y: 0}]`; end labels with final values (+20.0% and 37.5%). Title "The signal does not cover its costs"; subtitle "Running sum of the daily spread between predicted winners and losers."; caption "A sum of daily average spreads, not a tradable return. The gap to the cost line is why this stays a tracker."
- **Daily IC** (`TimeSeriesChart` with `bars`): `bars: {key: 'ic', color: var(--chart-muted)}` (thin columns from zero), line `ic_roll20` (`--accent`, emphasis, label "20-day average"); `refLines: [{y: 0}, {y: cur.ic, label: 'Mean ' + cur.ic.toFixed(3)}]`; y format 2dp. Title "Daily rank correlation"; subtitle "How well the morning-to-afternoon predictions ranked the close, each day."; caption "{fmtPct(cur.ic_pos_share, {digits: 0})} of days above zero."
- **IC by snapshot time** (`ColumnChart`): `current.by_snapshot`; x `snapshot`, y `ic` (domain from 0); single series `--chart-muted`, `labelLastAndExtremes`. Title "Later snapshots predict the close better"; subtitle "Average IC by time of prediction (IST)."
- **Variants compared** (`HBarList` + numbers): rows = `comparison` in file order; `label`, `value = ic`, `valueLabel = ic.toFixed(3) + ' · ' + fmtT(ic_t)`; emphasis for `sector_long`; `sub` = "top−bottom {fmtT(tmb_t)} · {fmtPct(ic_pos_share, {digits: 0})} of days positive". Title "Variants compared"; subtitle "Same {days} sessions."
- **Schedule**: `tracker.schedule[]` as three steps (split at the first space: time in mono + text).
- **Live days**: `tracker.live_days` → table Date / Rows; empty: "No live days yet. The server records one each trading day from 09:46 IST."

---

### 6.7 News (`#/news`) — Package E. Loads `news`, `plan` (optional join).

```
Page: "News and filings"  ·  "NSE corporate announcements, classified by transparent rules"
┌ KPI: FILINGS SINCE 2023  1,02,700 │ MATERIAL  10,134 (9.9%) │ ON PLAN STOCKS (21 days)  n ┐
┌ Feed (8/12) ─────────────────────────────────────┐┌ What each class does (4/12) ────────┐
│ [class chips ×5 with counts] [Search] [In plan]  ││ 5 rows: badge + effect in the plan  │
│ Today                                            │└──────────────────────────────────────┘
│ 20:09  BRITANNIA  ▣ Material  Acquisition: …  ↗  │
│ Yesterday …                                      │
└──────────────────────────────────────────────────┘
┌ Filings per month: routine volume ───────────────────────────────────────────┐
┌ Filings per month: risk-relevant (two small rows) ───────────────────────────┐
```

- **KPIs**: `news.total_filings` (`fmtInt`), `news.material` + share; "On plan stocks" = count of `recent` whose `ticker` is in plan orders with `target_qty > 0`. Missing optional fields → "—".
- **Feed**: `news.recent` (75, newest first), grouped by `dayKeyIST(time)` with sticky day headers ("Today", "Yesterday", "6 Dec"). Item: `fmtTimeIST` (mono), ticker (mono, accent dot if in plan), `EventClassBadge`, `summary` clamped to 3 lines with "More" toggle (`aria-expanded`), `ExternalLinkA` to `link` labelled "Filing" (hidden when `link === ''`). Filters: `ChipToggleGroup` of the classes (default all on; counts from `recent`), ticker search, "In plan" chip. Empty: "No filings match." Caption above the list: "Last 21 days, material filings only. Anything published after 15:30 acts on the next session."
- **What each class does** (static copy from `docs/NEWS.md`, in `EVENT_CLASS_META`): HARD_VETO "No adding for 10 sessions; read the filing. No forced sale."; CATALYST_NEG "Flag only."; CATALYST_POS "Flag only."; EARNINGS "Flag only: rules cannot tell a beat from a miss."; MATERIAL "Flag only." Footer: "Rules, not a language model: a model trained on later text would already know how prices moved." + link "Event study →" to `#/research`.
- **Routine volume** (`ColumnChart stacked`): data `news.monthly` (48 months; missing class → 0); series bottom→top MATERIAL (`--e-material`), EARNINGS (`--e-earnings`), CATALYST_POS (`--e-pos`); x ticks at each January ("2023"…); `highlightX` = last month drawn at 55% opacity with a label "Dec to date". Legend present (3 series). Title "Material filings per month"; subtitle "Earnings seasons are the quarterly peaks."
- **Risk-relevant** (two stacked `ColumnChart`s, height 72 each, shared x, each with its own direct label at left — small multiples, never stacked together): HARD_VETO (`--e-veto`, y domain 0–4) and CATALYST_NEG (`--e-neg`, y domain 0–4). Title "The rare ones"; subtitle "Hard vetoes and negative catalysts per month: {Σ HARD_VETO} and {Σ CATALYST_NEG} since 2023."

---

### 6.8 System (`#/system`) — Package E. Loads all seven files (`useDataAll`; per-row error tolerance for the freshness table: use seven separate `useData` calls).

```
Page: "System"  ·  "Server jobs, data freshness and what is live"
┌ Daily schedule (IST) ────────────────────────────────────────────────────────┐
│ 08 ─ 09 ─ 10 ─ 11 ─ 12 ─ 13 ─ 14 ─ 15 ─ 16 ─ 17 ─ 18 ─ 19 ─ 20 ─ 21 ─ 22 ─ 23 ─ 24 │
│ fyers-auto  ▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬                Picks up the day's Fyers login │
│ track-train    ●                                      Trains the intraday tracker   │
│ …            ░░ market hours 09:15–15:30 ░░      │ now                              │
┌ Horizons (table) ────────────────────┐┌ Data files (table) ──────────────────────┐
│ Horizon | Status | Note              ││ File | Built | Age | As of | State       │
┌ About ───────────────────────────────────────────────────────────────────────┐
```

- **Schedule timeline** (page-local HTML/CSS grid component): rows = `meta.schedule` in file order; parse `time` as `HH:MM` (dot at that time) or `HH:MM-HH:MM` (bar); axis 08:00–24:00; background band 09:15–15:30 labelled "Market hours"; vertical "now" line from `nowIST()` if within the axis (updated each minute; no animation). Each row: `job` (mono), marker, `what`. Rows `plan` and `web` carry an accent marker ("these two feed this site"). Mobile: vertical list (time in mono, job, what). `role="list"`; each row has full text so nothing is colour-only. Caption: "Times are IST on the server. The system collects, scores and reports; it never places orders."
- **Horizons** (`DataTable<Horizon>` not sortable): `horizon`, `HorizonBadge(status)`, `note`. Sub-line: "Only the 3-month plan is live. The rest are gated until they clear costs and survivorship."
- **Data files**: seven rows: file name (mono), `fmtStampIST(generated_at)`, `fmtAge`, "As of" = meta "—"; plan `plan.date`; universe `universe.as_of`; performance `period[1]`; research "—"; tracker `current.dates.at(-1)`; news `fmtStampIST(recent[0].time)`; State badge from age (≤30h "Fresh" pos; ≤78h "Over a day old" neutral; >78h "Stale" warn); failed file → "Missing" neg badge with retry. Caption: "Rebuilt by the web job at 20:40 IST after the evening plan. Weekends and holidays look old; that is expected." Below: `plan.source`.
- **About**: `meta.name`, `meta.market`, `meta.disclaimer`, the four `HonestyNote`s in full, and "How to read tiers and z" (two sentences from the Universe footnote).

---

## 7. Work breakdown and file ownership

Sequence: **A** (alone) → **B, C, D, E** in parallel → **F** (alone, may edit anything under `quant/web`).

### Rules for B–E (strict)
1. Write only inside your page folders listed in 4.1. Never edit `src/app`, `src/components`, `src/data`, `src/lib`, `src/styles`, `package.json`, configs, `public/`, or another package's folder. Never add a dependency.
2. Import (read-only) anything from `@/components/ui`, `@/components/charts`, `@/components/domain`, `@/data`, `@/lib`. Icons come from `@/components/ui/icons`; if one is missing, import it from `lucide-react` directly inside your folder.
3. Need a new shared component, a variant, or found a bug in a shared one? Build it (or a thin wrapper) locally in `src/pages/<page>/components/`, and add a line under "Promote to shared" or "Shared bugs" in `src/pages/<page>/NOTES.md`. Package F decides.
4. Colours only via tokens/utilities from section 2; no hex literals, no `dark:` variants, no new hues. Numbers and dates only via `@/lib/format` and `@/lib/dates`.
5. Before writing any chart, invoke Skill `dataviz` and follow its procedure. The palettes in this plan are already validated; do not change them. One y-axis per chart, never dual-axis.
6. Every chart goes in a `ChartCard` with `summary` and `table`. Every data section goes through `DataBoundary` with a matching `Skeleton`.
7. Use `Reveal`/`StaggerGroup` for entrance motion; do not import `motion`.
8. Finish with `npm run typecheck` and `npm run build` green from `/home/user/MASCOM/quant/web`. Do not run npm anywhere else and do not touch files outside `quant/web`.

### Package A — Foundation (must finish first)
Owns everything in `quant/web` except the seven non-overview page folders (for which it creates placeholders).
1. Scaffold: `package.json`, configs, `index.html`, `.gitignore`, `README.md` (dev/build/deploy: sync `dist/` to the bucket; `data/*.json` served `no-cache`, `assets/*` immutable; the server may overwrite `dist/data/*.json` in place without a rebuild), `npm install`.
2. Styles: `tokens.css`, `index.css`, `base.css` (focus ring, typography utilities, scrollbar styling, selection colour, `prefers-reduced-motion` guard).
3. `data/` (types exactly as 5.5, loaders, `useData`, `normalize`, constants) and `lib/` with vitest tests.
4. Shell: `ThemeProvider`, `AppShell`, `Sidebar`, `TopBar`, `MobileNav`, `Footer`, `ErrorBoundary`, `RouteFallback`, router with lazy routes and focus/scroll management.
5. All shared components in 5.1–5.3, including both Recharts wrappers with end labels, tooltip and reference lines.
6. Overview page (6.1) complete.
7. Placeholder `index.tsx` in the seven other page folders.
8. A hidden dev route `#/_kit` (`src/pages/overview/Kit.tsx`, registered in the router only when `import.meta.env.DEV`) rendering every shared component and both chart wrappers with sample data from `performance.json`, as living documentation for B–E.

### Package B — Plan + Universe
`src/pages/plan/**`, `src/pages/universe/**` per 6.2 and 6.3.

### Package C — Performance
`src/pages/performance/**` per 6.4.

### Package D — Research + Intraday
`src/pages/research/**`, `src/pages/intraday/**` per 6.5 and 6.6.

### Package E — News + System
`src/pages/news/**`, `src/pages/system/**` per 6.7 and 6.8.

### Package F — QA (after B–E)
1. `npm ci`, `npm run typecheck`, `npm test`, `npm run build`; check bundle budgets from the build output.
2. `scripts/screenshots.mjs`: spawn `vite preview` on 4173; Playwright `chromium.launch({ executablePath: process.env.CHROME_PATH ?? '/usr/bin/google-chrome' })`; for each of 8 routes × {1440×900, 390×844} × {dark, light} (set `localStorage['qm-theme']` via `addInitScript`): wait for `networkidle` and for `[data-loading]` to be absent, full-page screenshot to `screenshots/{theme}-{width}-{route}.png` (32 images); collect console errors and failed requests and exit non-zero on any.
3. `scripts/a11y.mjs`: `@axe-core/playwright` on the 8 routes in both themes at 1440; fail on serious/critical (colour contrast included).
4. Review every screenshot: overflow at 390px, clipped end labels, label collisions, legend wrapping, table scroll, tap-target sizes, focus rings (tab through each page once), reduced-motion run (`emulateMedia({ reducedMotion: 'reduce' })`).
5. Resilience runs: block one JSON at a time (`page.route('**/data/plan.json', r => r.abort())`) and confirm error states with Retry; serve a `--fast`-style performance.json (strip `optimiser`/`old_plan` via `route.fulfill`) and a plan with `status: 'PAUSED'` + reasons and one with `'HALF-SIZE'`; confirm the pages render.
6. Process each `NOTES.md` (promote or fix), fix visual issues anywhere, remove `NOTES.md` files, append a QA section and risk R1 to `README.md`.

---

## 8. Acceptance criteria

**Global (all packages)**
- [ ] `npm run typecheck`, `npm test`, `npm run build` pass in `/home/user/MASCOM/quant/web`; `dist/` opens from a sub-path and from `file`-style relative hosting (`base: './'`, hash routes, `./data/*.json`).
- [ ] No file outside `/home/user/MASCOM/quant/web` is created or modified. `public/data/*.json` untouched.
- [ ] No hex colours outside `tokens.css`; no number/date formatting outside `lib/`.
- [ ] Every value shown traces to a JSON path named in section 6; nothing is invented, and no backtest figure appears without the "Backtest" badge or a survivorship note in the same card or page header.
- [ ] Keyboard: every control reachable, visible focus ring, Esc closes sheets/popovers. Screen reader: one `h1` per page, tables have captions, charts have `aria-label` summaries and a working "View data" table.
- [ ] Works at 375px width with no horizontal page scroll (tables scroll inside their own region).

**A — Foundation**
- [ ] All eight routes navigate; unknown hash redirects to Overview; active nav state correct on desktop and mobile; "More" sheet works.
- [ ] Theme toggle switches instantly without a flash on reload; default dark; choice persisted.
- [ ] Top bar shows `plan.status` pill and data freshness on every page; footer shows the disclaimer.
- [ ] All components in 5.1–5.3 exist with the listed props; `#/_kit` renders them in dev.
- [ ] `TimeSeriesChart` renders `performance.growth` in log scale with end labels and no label overlap at 1440px; legend toggle hides/shows series without recolouring the rest.
- [ ] Entry chunk does not contain Recharts (verify in build output).
- [ ] Overview matches 6.1, including the empty-account callout, the "not started" scorecard and per-section error isolation.
- [ ] Format tests in 5.4 pass.

**B — Plan + Universe**
- [ ] Blotter shows 31 rows, default order SELL/TRIM/BUY/ADD/HOLD then weight; filter counts 31/29/2; APOLLOHOSP and TVSMOTOR show "Below one share".
- [ ] Tickers never show `.NS`; flags on ETERNAL, GRASIM, TECHM, UNIONBANK visible with tooltips; "Why" sheet opens by click and by keyboard.
- [ ] Copy orders puts 29 TSV rows on the clipboard; CSV downloads.
- [ ] Sector bars show the 35% limit line; guardrail table shows 7 rows with Pass badges; tax ideas empty state shown.
- [ ] Universe shows 182 rows, sorts every column with nulls last, filters combine, "100 most traded" yields exactly 100, count is announced; mobile column sets work.

**C — Performance**
- [ ] Growth chart: log default, linear toggle, five ranges with rebasing to ₹1, default four series visible, plan on top and thicker, last point dated 8 Dec 2026 (not 11 Dec).
- [ ] Drawdown caption states weekly vs daily; summary table default-sorted by after-tax CAGR with the plan row accented and turnover "—" for funds.
- [ ] Heat grid shows 14 years × present strategies with `*` on 2013 and 2026 and the "Minus NIFTYBEES" toggle.
- [ ] Since-ETF chart shows four labelled series and its caveat caption.
- [ ] Page renders correctly when `optimiser`/`old_plan` are absent.

**D — Research + Intraday**
- [ ] Verdict header reads "17 changes tested: 6 adopted, 8 rejected, 3 kept as flags" (computed); filter works; rejected is neutral grey.
- [ ] Ladder shows 11 variants per horizon, v3 highlighted, raw vs size-neutral dots, toggle 3m/1m with correct domains.
- [ ] Survivorship columns with tooltip examples; event-study table with 5 rows including the block-sale row (neutral badge); accounts bars.
- [ ] Intraday: four KPIs; cumulative chart with the dashed cost line above the signal line and both end-labelled; daily IC bars + rolling line with nulls skipped; snapshot columns (11); variants with `sector_long` highlighted; live-days empty state.

**E — News + System**
- [ ] Feed shows 75 items grouped by IST day, class chips with counts, search and "In plan" filters, external links open safely in a new tab.
- [ ] Monthly stacked chart has three series with legend and the last month marked "to date"; the two rare classes are separate rows.
- [ ] Schedule timeline shows 10 jobs with correct bars/dots, market-hours band and a "now" marker in IST; mobile list variant.
- [ ] Horizons table shows 6 rows with badges; data-files table shows 7 rows with age and state, and survives one missing file.

**F — QA**
- [ ] 32 screenshots produced and reviewed; zero console errors; axe reports no serious/critical issues in either theme.
- [ ] Resilience runs in step 5 pass; reduced-motion run shows no translate animations.
- [ ] Bundle budgets met (or the overage is explained in README).
- [ ] README contains run/deploy notes and risk R1 with the one-line root `tsconfig.json` fix for the owner.

---

### Critical Files for Implementation
- /home/user/MASCOM/quant/quantmodel/webexport.py (the producer: the exact shape, optional branches and `--fast` behaviour of every JSON file)
- /home/user/MASCOM/quant/quantmodel/sheet.py (meaning of every plan.json field: status rules, action logic, limit band, guardrails, copy to reuse)
- /home/user/MASCOM/quant/web/public/data/plan.json (and its six siblings in the same folder: the data contract every binding in section 6 refers to)
- /home/user/MASCOM/quant/web/src/data/types.ts (to be created by Package A from section 5.5; every page depends on it)
- /home/user/MASCOM/quant/web/src/styles/tokens.css (to be created by Package A from section 2.2; the single source of colour for UI and charts)
- /home/user/MASCOM/tsconfig.json (not to be edited by builders; source of risk R1 in section 0.1)