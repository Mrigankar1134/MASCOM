// Living reference of every shared component, rendered with real data from public/data.
// Development only: registered in the router when import.meta.env.DEV (route #/_kit).
import { useMemo, useState, type ReactNode } from 'react'
import { fmtDate, fmtDateShort, fmtMonth, fmtStampIST, isoToT, tToIso } from '@/lib/dates'
import {
  fmtBand, fmtBps, fmtINR, fmtInt, fmtNum, fmtPct, fmtPts, fmtSignedInt, fmtSignedNum, fmtT, fmtX,
} from '@/lib/format'
import { clampDates, lastValue, rangeStart, rebase, sliceFrom, toRows, type Range } from '@/lib/series'
import { bare } from '@/lib/ticker'
import {
  DEFAULT_VISIBLE, EVENT_CLASS_META, EVENT_CLASS_ORDER, STRATEGY_META, STRATEGY_ORDER, sectorLabel,
} from '@/data/constants'
import { hasPlan, type Plan, type Stock, type StrategyKey, type StrategySummary } from '@/data/types'
import { useDataAll } from '@/data/useData'
import {
  BarCell, ChartCard, ChartLegend, Dumbbell, HBarList, HeatGrid, MiniLine, Sparkline, fmtAxisPct, fmtAxisRupee,
} from '@/components/charts'
import { ColumnChart, TimeSeriesChart } from '@/components/charts/recharts'
import {
  ActionBadge, DriverChips, EventClassBadge, FreshnessChip, HonestyNote, HorizonBadge, StatusBanner, StatusPill,
  StrategySwatch, TickerCell, TierBadge, VerdictBadge,
} from '@/components/domain'
import {
  Button, Callout, Card, ChipToggleGroup, DataBoundary, DataTable, Delta, Divider, EmptyState, ErrorState,
  ExternalLinkA, IconButton, Kbd, KpiCard, Meter, Money, Num, Page, Percent, Popover, Reveal, SearchInput, Section,
  Segmented, Sheet, Skeleton, StaggerGroup, TabPanel, Tabs, ThemeToggle, Tooltip, type Column,
} from '@/components/ui'
import {
  ClipboardList, Copy, Download, Flag, ICON, Info, ListFilter, Search, ShieldCheck, Wallet,
} from '@/components/ui/icons'

// ---------------------------------------------------------------- local helpers
function Demo({ name, props, note, children, className }: { name: string; props?: string; note?: string; children: ReactNode; className?: string }) {
  return (
    <Card className={className}>
      <div className="mb-4 flex flex-wrap items-baseline gap-x-3 gap-y-1 border-b border-line-subtle pb-3">
        <h3 className="font-mono text-[13px] font-semibold text-fg-1">{name}</h3>
        {props ? <code className="font-mono text-[12px] leading-5 text-fg-3">{props}</code> : null}
      </div>
      {children}
      {note ? <p className="mt-4 text-[12.5px] leading-[18px] text-fg-3">{note}</p> : null}
    </Card>
  )
}

const Row = ({ children, className }: { children: ReactNode; className?: string }) => (
  <div className={`flex flex-wrap items-center gap-2.5 ${className ?? ''}`}>{children}</div>
)

function Swatch({ token, label }: { token: string; label?: string }) {
  return (
    <div className="flex items-center gap-2.5">
      <span className="size-7 shrink-0 rounded-sm border border-line" style={{ background: `var(${token})` }} />
      <span className="min-w-0">
        <span className="block truncate font-mono text-[12px] leading-4 text-fg-1">{token}</span>
        {label ? <span className="block truncate text-[11.5px] leading-4 text-fg-3">{label}</span> : null}
      </span>
    </div>
  )
}

const TOKEN_GROUPS: { title: string; tokens: [string, string?][] }[] = [
  { title: 'Surfaces', tokens: [['--bg', 'page plane'], ['--surface-1', 'cards, charts'], ['--surface-2', 'inset, hover, table head'], ['--surface-3', 'popover, tooltip, sheet']] },
  { title: 'Lines', tokens: [['--line-subtle'], ['--line'], ['--line-strong']] },
  { title: 'Text', tokens: [['--fg-1', 'primary'], ['--fg-2', 'secondary'], ['--fg-3', 'tertiary'], ['--fg-disabled']] },
  { title: 'Accent and semantic', tokens: [['--accent', 'the plan'], ['--accent-fg'], ['--pos'], ['--neg'], ['--warn']] },
  { title: 'Strategies (fixed order)', tokens: [['--s-plan', 'The plan'], ['--s-momentum', 'Momentum 30'], ['--s-nifty', 'NIFTYBEES'], ['--s-ew100', 'Equal-weight 100'], ['--s-optimiser', 'Optimiser'], ['--s-oldplan', 'Old plan']] },
  { title: 'Event classes', tokens: [['--e-veto', 'HARD_VETO'], ['--e-neg', 'CATALYST_NEG'], ['--e-pos', 'CATALYST_POS'], ['--e-earnings', 'EARNINGS'], ['--e-material', 'MATERIAL']] },
  { title: 'Chart chrome', tokens: [['--chart-grid'], ['--chart-axis'], ['--chart-cursor'], ['--chart-muted', 'de-emphasis']] },
]

const TYPE_SCALE: [string, string][] = [
  ['text-display', '32/38 · 600 · KPI values'],
  ['text-h1', '22/30 · 600 · page title'],
  ['text-h2', '17/24 · 600 · section title'],
  ['text-h3', '14/20 · 600 · card title'],
  ['text-body', '14/22 · 400 · body'],
  ['text-small', '13/20 · 400 · secondary, captions'],
  ['text-caption', '12/16 · 500 · badges, ticks'],
  ['text-overline', '11/16 · 600 · KPI labels'],
  ['text-mono', '13/20 · 450 · numerals, tickers'],
]

const RANGES: { value: Range; label: string }[] = [
  { value: 'all', label: 'All' }, { value: '10y', label: '10Y' }, { value: '5y', label: '5Y' },
  { value: '3y', label: '3Y' }, { value: '1y', label: '1Y' },
]

// ---------------------------------------------------------------- page
export default function Kit() {
  const all = useDataAll('meta', 'plan', 'universe', 'performance', 'research', 'tracker', 'news')
  return (
    <Page
      title="Component kit"
      description="Every shared component with real data. Import from @/components/ui, @/components/charts, @/components/charts/recharts and @/components/domain. Development only."
      actions={<ThemeToggle />}
    >
      <Foundations />
      <DataBoundary state={all} file="data" skeleton={<Skeleton variant="chart" height={320} />}>
        {(d) => <KitBody d={d} />}
      </DataBoundary>
    </Page>
  )
}

function Foundations() {
  return (
    <Section title="Foundations" description="Tokens live in src/styles/tokens.css. Use utilities (bg-surface-1, text-fg-2, border-line); never hex, never dark: variants.">
      <div className="grid gap-3 lg:grid-cols-2 lg:gap-4">
        <Demo name="Colour tokens" props="bg-* · text-* · border-* · var(--token) in SVG">
          <div className="flex flex-col gap-4">
            {TOKEN_GROUPS.map((g) => (
              <div key={g.title}>
                <p className="mb-2 text-overline text-fg-3">{g.title}</p>
                <div className="grid grid-cols-2 gap-x-4 gap-y-2 sm:grid-cols-3">
                  {g.tokens.map(([t, l]) => (
                    <Swatch key={t} token={t} label={l} />
                  ))}
                </div>
              </div>
            ))}
          </div>
        </Demo>
        <div className="flex flex-col gap-3 lg:gap-4">
          <Demo name="Typography" props="@utility classes in base.css">
            <ul className="flex flex-col divide-y divide-line-subtle">
              {TYPE_SCALE.map(([cls, spec]) => (
                <li key={cls} className="flex items-baseline justify-between gap-4 py-2">
                  <span className={`${cls} truncate text-fg-1`}>{cls === 'text-mono' ? '₹1,210.50 SONACOMS' : cls === 'text-display' ? '₹5,00,000' : 'Research, not advice'}</span>
                  <span className="shrink-0 text-right font-mono text-[11.5px] leading-4 text-fg-3">
                    {cls}
                    <br />
                    {spec}
                  </span>
                </li>
              ))}
            </ul>
          </Demo>
          <Demo name="lib/format · lib/dates" props="all return “—” for null">
            <dl className="grid grid-cols-[minmax(0,1fr)_auto] gap-x-4 gap-y-1.5 font-mono text-[12px] leading-5">
              {(
                [
                  ['fmtINR(500000)', fmtINR(500000)],
                  ['fmtINR(500000, {compact: true})', fmtINR(500000, { compact: true })],
                  ['fmtINR(12500000, {compact: true})', fmtINR(12500000, { compact: true })],
                  ['fmtINR(1210.5, {digits: 2})', fmtINR(1210.5, { digits: 2 })],
                  ['fmtPct(-0.370749, {signed: true})', fmtPct(-0.370749, { signed: true })],
                  ['fmtPts(0.0855)', fmtPts(0.0855)],
                  ['fmtInt(102700)', fmtInt(102700)],
                  ['fmtSignedInt(39) · fmtSignedNum(2.331)', `${fmtSignedInt(39)} · ${fmtSignedNum(2.331)}`],
                  ['fmtT(5.357) · fmtX(1.768) · fmtBps(0.0018)', `${fmtT(5.357)} · ${fmtX(1.768)} · ${fmtBps(0.0018)}`],
                  ['fmtBand(974.77, 980.63)', fmtBand(974.77, 980.63)],
                  ['fmtPct(null)', fmtPct(null)],
                  ["fmtStampIST('2026-12-09 02:28:38+05:30')", fmtStampIST('2026-12-09 02:28:38+05:30')],
                  ["fmtDate('2026-12-08')", fmtDate('2026-12-08')],
                ] as [string, string][]
              ).map(([call, out]) => (
                <div key={call} className="contents">
                  <dt className="truncate text-fg-3">{call}</dt>
                  <dd className="text-right text-fg-1">{out}</dd>
                </div>
              ))}
            </dl>
          </Demo>
        </div>
      </div>
    </Section>
  )
}

type AllData = {
  meta: import('@/data/types').Meta
  plan: import('@/data/types').PlanFile
  universe: import('@/data/types').Universe
  performance: import('@/data/types').Performance
  research: import('@/data/types').Research
  tracker: import('@/data/types').Tracker
  news: import('@/data/types').News
}

function KitBody({ d }: { d: AllData }) {
  const plan = hasPlan(d.plan) ? d.plan : null
  return (
    <>
      <DomainSection d={d} plan={plan} />
      <ControlsSection />
      <NumbersAndStates plan={plan} />
      <TablesSection d={d} plan={plan} />
      <MicroCharts d={d} plan={plan} />
      <RechartsSection d={d} />
    </>
  )
}

// ---------------------------------------------------------------- domain
function DomainSection({ d, plan }: { d: AllData; plan: Plan | null }) {
  const flagged = plan?.orders.find((o) => o.flag !== '')
  const first = plan?.orders[0]
  return (
    <Section title="Domain components" description="@/components/domain: status, actions, tiers, classes, verdicts, horizons, honesty copy.">
      <div className="flex flex-col gap-3 lg:gap-4">
        {plan ? (
          <Demo name="StatusBanner" props="plan: Plan" note="Second and third banners are state previews: the real sheet with only `status` (and sample reasons) overridden.">
            <div className="flex flex-col gap-3">
              <StatusBanner plan={plan} />
              <StatusBanner plan={{ ...plan, status: 'HALF-SIZE', crash_trim: true, rebalance_due: false, next_rebalance: plan.date }} />
              <StatusBanner plan={{ ...plan, status: 'PAUSED', reasons: ['Example reason: 3 eligible stocks have no close', 'Example reason: NSE cross-check found a mismatch'], rebalance_due: false }} />
            </div>
          </Demo>
        ) : null}
        <div className="grid gap-3 lg:grid-cols-2 lg:gap-4">
          <Demo name="StatusPill · FreshnessChip" props="status: PlanStatus | null; compact? · stamp; label?">
            <Row>
              <StatusPill status="ACTIVE" />
              <StatusPill status="HALF-SIZE" />
              <StatusPill status="PAUSED" />
              <StatusPill status={null} />
              <StatusPill status="ACTIVE" compact />
            </Row>
            <Row className="mt-3">
              <FreshnessChip stamp={d.meta.generated_at} />
              <FreshnessChip stamp="2026-12-06 20:40:00+05:30" label="Old sample" />
              <FreshnessChip stamp="2026-11-30 20:40:00+05:30" label="Stale sample" />
            </Row>
          </Demo>
          <Demo name="ActionBadge · TierBadge" props="action; belowOneShare? · tier: number | null">
            <Row>
              <ActionBadge action="SELL" />
              <ActionBadge action="TRIM" />
              <ActionBadge action="BUY" />
              <ActionBadge action="ADD" />
              <ActionBadge action="HOLD" />
              <ActionBadge action="HOLD" belowOneShare />
            </Row>
            <Row className="mt-3 gap-1.5">
              {[1, 2, 3, 4, 5, 6, 7, 8, 9, 10].map((t) => (
                <TierBadge key={t} tier={t} />
              ))}
              <TierBadge tier={null} />
            </Row>
          </Demo>
          <Demo name="EventClassBadge · VerdictBadge · HorizonBadge" props="cls · status · status (unknown values fall back to neutral)">
            <Row>
              {EVENT_CLASS_ORDER.map((c) => (
                <EventClassBadge key={c} cls={c} />
              ))}
              <EventClassBadge cls="BLOCK_SALE" />
            </Row>
            <Row className="mt-3">
              {['adopted', 'rejected', 'flag only', 'flag + no adding'].map((s) => (
                <VerdictBadge key={s} status={s} />
              ))}
            </Row>
            <Row className="mt-3">
              {d.meta.horizons.map((h) => (
                <HorizonBadge key={h.horizon} status={h.status} />
              ))}
            </Row>
          </Demo>
          <Demo name="TickerCell · DriverChips · StrategySwatch" props="ticker; sector?; flag?; inPlan? · drivers · k; label?">
            <Row className="gap-6">
              {first ? <TickerCell ticker={first.ticker} sector={first.sector} inPlan /> : null}
              {flagged ? <TickerCell ticker={flagged.ticker} sector={flagged.sector} flag={flagged.flag} inPlan /> : null}
              <TickerCell ticker="RELIANCE.NS" />
            </Row>
            {first && plan ? <DriverChips className="mt-3" drivers={plan.drivers[first.ticker] ?? []} /> : null}
            <Row className="mt-3 gap-x-5 text-small">
              {STRATEGY_ORDER.map((k) => (
                <StrategySwatch key={k} k={k} label />
              ))}
              <StrategySwatch k="momentum_etf" label />
            </Row>
          </Demo>
        </div>
        <Demo name="HonestyNote" props="kind: 'backtest' | 'survivorship' | 'not-advice' | 'momentum' | 'intraday'; compact?">
          <div className="grid gap-2.5 lg:grid-cols-2">
            {(['not-advice', 'backtest', 'survivorship', 'momentum', 'intraday'] as const).map((k) => (
              <HonestyNote key={k} kind={k} />
            ))}
            <HonestyNote kind="survivorship" compact />
          </div>
        </Demo>
      </div>
    </Section>
  )
}

// ---------------------------------------------------------------- controls
function ControlsSection() {
  const [seg, setSeg] = useState<'all' | 'orders' | 'unchanged'>('all')
  const [tab, setTab] = useState('model')
  const [chips, setChips] = useState<string[]>([...EVENT_CLASS_ORDER])
  const [q, setQ] = useState('')
  const [copied, setCopied] = useState(false)
  return (
    <Section title="Controls and overlays" description="@/components/ui: Radix primitives underneath, so keyboard and ARIA are correct by construction.">
      <div className="grid gap-3 lg:grid-cols-2 lg:gap-4">
        <Demo name="Button · IconButton" props="variant?: 'solid' | 'soft' | 'ghost'; size?: 'sm' | 'md'; icon?">
          <Row>
            <Button variant="solid" icon={<Copy {...ICON} />} onClick={() => { setCopied(true); setTimeout(() => setCopied(false), 2000) }}>
              <span aria-live="polite">{copied ? 'Copied' : 'Copy orders'}</span>
            </Button>
            <Button icon={<Download {...ICON} />}>CSV</Button>
            <Button variant="ghost">Clear filters</Button>
            <Button size="sm">Small</Button>
            <Button disabled>Disabled</Button>
            <IconButton ariaLabel="Search" icon={<Search {...ICON} />} />
            <IconButton ariaLabel="Filter" variant="soft" icon={<ListFilter {...ICON} />} />
          </Row>
        </Demo>
        <Demo name="Segmented · ChipToggleGroup" props="options; value; onChange; ariaLabel · options; values; onChange; minSelected?">
          <Segmented
            ariaLabel="Rows shown"
            value={seg}
            onChange={setSeg}
            options={[{ value: 'all', label: 'All 31' }, { value: 'orders', label: 'Orders 29' }, { value: 'unchanged', label: 'Unchanged 2' }]}
          />
          <Segmented
            className="ml-3"
            size="sm"
            ariaLabel="Scale"
            value={seg === 'all' ? 'all' : 'orders'}
            onChange={(v) => setSeg(v)}
            options={[{ value: 'all', label: 'Log' }, { value: 'orders', label: 'Linear' }]}
          />
          <ChipToggleGroup
            className="mt-3"
            ariaLabel="Filing classes"
            minSelected={1}
            values={chips}
            onChange={setChips}
            options={EVENT_CLASS_ORDER.map((c, i) => ({ value: c, label: EVENT_CLASS_META[c].label, swatch: EVENT_CLASS_META[c].color, count: [2, 1, 6, 12, 54][i] }))}
          />
        </Demo>
        <Demo name="Tabs · TabPanel" props="items: {id; label; count?}[]; value; onChange; ariaLabel">
          <Tabs
            ariaLabel="Research areas"
            value={tab}
            onChange={setTab}
            items={[{ id: 'model', label: 'Model', count: 6 }, { id: 'portfolio', label: 'Portfolio', count: 5 }, { id: 'events', label: 'Events', count: 3 }, { id: 'intraday', label: 'Intraday', count: 3 }]}
          >
            {['model', 'portfolio', 'events', 'intraday'].map((id) => (
              <TabPanel key={id} id={id}>
                <p className="text-small text-fg-2">Panel “{id}”. Arrow keys move between tabs; the underline slides.</p>
              </TabPanel>
            ))}
          </Tabs>
        </Demo>
        <Demo name="SearchInput · Tooltip · Popover · Sheet" props="value; onChange; placeholder; ariaLabel · content · trigger; title">
          <Row>
            <SearchInput value={q} onChange={setQ} placeholder="Search ticker…" ariaLabel="Search ticker" />
            <Tooltip content="Size-neutral z-score among the 100 most traded">
              <Button variant="ghost" icon={<Info {...ICON} />}>Tooltip</Button>
            </Tooltip>
            <Popover title="Sector" trigger={<Button icon={<ListFilter {...ICON} />}>Popover</Button>}>
              <p className="text-small text-fg-2">Popover body on surface-3. Esc closes it.</p>
            </Popover>
            <Sheet
              title="Why SONACOMS"
              description="Bottom sheet below 1024px, right drawer above."
              trigger={<Button icon={<ClipboardList {...ICON} />}>Sheet</Button>}
            >
              <p className="text-body text-fg-2">Sheet body. Focus is trapped; Esc or the scrim closes it.</p>
            </Sheet>
          </Row>
          <Row className="mt-3 text-small text-fg-2">
            <Kbd>Esc</Kbd> closes overlays
            <Divider vertical className="mx-1 h-4" />
            <ExternalLinkA href="https://www.nseindia.com/">ExternalLinkA</ExternalLinkA>
            <Divider vertical className="mx-1 h-4" />
            <ThemeToggle />
          </Row>
        </Demo>
      </div>
    </Section>
  )
}

// ---------------------------------------------------------------- numbers and states
function NumbersAndStates({ plan }: { plan: Plan | null }) {
  return (
    <Section title="Numbers, tiles and states" description="Numbers are the loudest thing on the page. Empty, loading and error states are designed, not afterthoughts.">
      <div className="flex flex-col gap-3 lg:gap-4">
        <StaggerGroup className="grid grid-cols-2 gap-3 lg:grid-cols-4 lg:gap-4">
          <KpiCard label="Account" value={fmtINR(plan?.nav ?? null)} sub={<>Cash {fmtINR(plan?.cash ?? null)}</>} caveat="Assumed" icon={<Wallet {...ICON} />} />
          <KpiCard label="Orders today" value={plan ? plan.orders.filter((o) => o.qty !== 0).length : '—'} sub="Links to the plan" to="/plan" />
          <KpiCard label="With delta" value="+20.0%" caveat="Backtest" delta={{ value: -0.0196, format: 'pts', label: 'vs Momentum 30' }} spark={[1, 1.2, 1.1, 1.5, 1.9, 1.7, 2.4, 2.9, 3.4]} />
          <KpiCard label="Guardrails" value="7 of 7" tone="pos" sub="All pass" icon={<ShieldCheck {...ICON} />} />
        </StaggerGroup>
        <div className="grid gap-3 lg:grid-cols-2 lg:gap-4">
          <Demo name="Money · Percent · Num · Delta" props="value: number | null; …">
            <dl className="grid grid-cols-[auto_1fr] items-baseline gap-x-6 gap-y-2 text-small">
              <dt className="text-fg-3">Money</dt>
              <dd className="flex flex-wrap gap-4"><Money value={500000} /><Money value={500000} compact /><Money value={12500000} compact /><Money value={1210.5} digits={2} /><Money value={null} /></dd>
              <dt className="text-fg-3">Percent</dt>
              <dd className="flex flex-wrap gap-4"><Percent value={0.2137} /><Percent value={0.2137} signed colored /><Percent value={-0.3707} signed colored /><Percent value={null} /></dd>
              <dt className="text-fg-3">Num</dt>
              <dd className="flex flex-wrap gap-4"><Num value={1.0887} /><Num value={2.331} signed /><Num value={1.768} digits={1} suffix="×" /><Num value={null} /></dd>
              <dt className="text-fg-3">Delta</dt>
              <dd className="flex flex-wrap gap-4"><Delta value={0.0858} /><Delta value={-0.0196} format="pts" /><Delta value={0.41} format="num" /><Delta value={0.05} neutral /><Delta value={null} /></dd>
            </dl>
          </Demo>
          <Demo name="Meter" props="value (0–1); label; valueLabel; marker?; tone?; bare?">
            <div className="flex flex-col gap-4">
              <Meter value={plan?.regime.vol_pctile_3y ?? 0} label="Volatility percentile (3 years)" valueLabel={fmtPct(plan?.regime.vol_pctile_3y ?? null, { digits: 0 })} tone="neutral" />
              <Meter value={plan?.regime.breadth_50d ?? 0} label="Stocks above 50-day average" valueLabel={fmtPct(plan?.regime.breadth_50d ?? null, { digits: 0 })} marker={0.5} />
              <Meter value={0.93} label="Warn tone" valueLabel="93%" tone="warn" />
            </div>
          </Demo>
          <Demo name="Callout" props="tone: 'info' | 'warn' | 'neutral'; title?; icon?">
            <div className="flex flex-col gap-2.5">
              <Callout tone="neutral">No holdings.json yet: an empty account of {fmtINR(plan?.nav ?? null)} is assumed.</Callout>
              <Callout tone="info" title="Tracked, not traded">The intraday signal is real but smaller than trading costs.</Callout>
              <Callout tone="warn" title="Survivorship" icon={<Flag {...ICON} />}>Backtests on today's stock list are flattered by about 9% a year (point-in-time check).</Callout>
            </div>
          </Demo>
          <Demo name="EmptyState · ErrorState" props="icon?; title; body?; action? · error; onRetry?; file?">
            <div className="flex flex-col gap-3">
              <EmptyState variant="card" icon={<ClipboardList {...ICON} size={18} />} title="No tax ideas today" body="Optional harvest ideas appear here when a position has a loss worth booking." action={<Button size="sm">Action</Button>} />
              <ErrorState error={new Error('plan.json: HTTP 404')} file="plan" onRetry={() => undefined} />
            </div>
          </Demo>
        </div>
        <Demo name="Skeleton · DataBoundary" props="variant: 'text' | 'kpi' | 'chart' | 'table' | 'block' · state; skeleton; file; children(data)" note="DataBoundary renders the skeleton while loading (with data-loading), ErrorState with Retry on failure, and children(data) when ready.">
          <div className="grid gap-3 lg:grid-cols-4 lg:gap-4">
            <Skeleton variant="kpi" />
            <Skeleton variant="chart" height={72} />
            <Skeleton variant="table" rows={2} />
            <div className="flex flex-col gap-3">
              <Skeleton variant="text" rows={3} />
              <Skeleton variant="block" height={44} />
            </div>
          </div>
        </Demo>
        <Reveal>
          <p className="text-[12.5px] leading-[18px] text-fg-3">
            Motion: wrap sections in <code className="font-mono">Reveal</code> or a grid in <code className="font-mono">StaggerGroup</code> (240ms, 30ms stagger, opacity only under reduced motion). Never import <code className="font-mono">motion</code> directly.
          </p>
        </Reveal>
      </div>
    </Section>
  )
}

// ---------------------------------------------------------------- tables
function TablesSection({ d, plan }: { d: AllData; plan: Plan | null }) {
  const inPlan = useMemo(() => new Set(plan ? plan.orders.filter((o) => o.target_qty > 0).map((o) => bare(o.ticker)) : []), [plan])

  const summaryCols: Column<StrategySummary>[] = [
    { id: 'strategy', header: 'Strategy', accessor: (r) => r.label, cell: (r) => <span className="inline-flex items-center gap-2.5"><StrategySwatch k={r.key} />{r.label}</span>, sticky: true },
    { id: 'pre', header: 'Before tax', accessor: (r) => r.cagr_pre_tax, cell: (r) => fmtPct(r.cagr_pre_tax, { signed: true }), align: 'right', sortDescFirst: true, hideBelow: 'sm' },
    { id: 'post', header: 'After tax', headerTitle: 'CAGR after capital-gains tax and costs', accessor: (r) => r.cagr_after_tax, cell: (r) => <span className="font-semibold text-fg-1">{fmtPct(r.cagr_after_tax, { signed: true })}</span>, align: 'right', sortDescFirst: true },
    { id: 'sharpe', header: 'Sharpe', accessor: (r) => r.sharpe, cell: (r) => fmtNum(r.sharpe), align: 'right', sortDescFirst: true, hideBelow: 'md' },
    { id: 'dd', header: 'Max drawdown', accessor: (r) => r.max_drawdown, cell: (r) => fmtPct(r.max_drawdown), align: 'right' },
    { id: 'turn', header: 'Turnover a year', accessor: (r) => r.turnover, cell: (r) => fmtX(r.turnover), align: 'right', sortDescFirst: true, hideBelow: 'md' },
  ]

  const stockCols: Column<Stock>[] = [
    { id: 'n', header: '#', accessor: () => null, cell: (_r, i) => <span className="text-fg-3">{i + 1}</span>, sortable: false, align: 'right', width: '44px' },
    { id: 'stock', header: 'Stock', accessor: (r) => r.ticker, cell: (r) => <TickerCell ticker={r.ticker} sector={r.sector} inPlan={inPlan.has(bare(r.ticker))} />, sticky: true },
    { id: 'tier', header: 'Tier', accessor: (r) => r.tier, cell: (r) => <TierBadge tier={r.tier} />, sortDescFirst: true, align: 'center' },
    { id: 'z', header: 'z', headerTitle: 'Size-neutral z-score among the 100 most traded', accessor: (r) => r.z, cell: (r) => fmtSignedNum(r.z), align: 'right', sortDescFirst: true },
    { id: 'r1m', header: '1M', accessor: (r) => r.ret_1m, cell: (r) => <BarCell value={r.ret_1m} max={0.25} format={(v) => fmtPct(v, { signed: true })} />, align: 'right', sortDescFirst: true },
    { id: 'r1y', header: '1Y', accessor: (r) => r.ret_1y, cell: (r) => <BarCell value={r.ret_1y} max={1} format={(v) => fmtPct(v, { signed: true })} />, align: 'right', sortDescFirst: true, hideBelow: 'lg' },
    { id: 'price', header: 'Price', accessor: (r) => r.price, cell: (r) => fmtINR(r.price, { digits: r.price < 1000 ? 2 : 0 }), align: 'right', sortDescFirst: true },
  ]
  // A mixed sample: the top five by score and the first three stocks outside the eligible 100.
  const sample = useMemo(() => {
    const ranked = [...d.universe.stocks].sort((a, b) => (b.score_pct ?? -1) - (a.score_pct ?? -1))
    return [...ranked.slice(0, 5), ...d.universe.stocks.filter((s) => !s.eligible).slice(0, 3)]
  }, [d.universe])

  return (
    <Section title="DataTable" description="Semantic sortable table: header buttons with aria-sort, nulls always last, stable sort, sticky header and first column, card list on mobile.">
      <div className="flex flex-col gap-3 lg:gap-4">
        <Card padding="none" className="overflow-hidden">
          <div className="px-4 pb-3 pt-4 sm:px-5">
            <h3 className="font-mono text-[13px] font-semibold text-fg-1">DataTable&lt;StrategySummary&gt;</h3>
            <p className="mt-0.5 text-[12.5px] text-fg-3">initialSort, rowTone="accent" on the plan, renderExpanded, hideBelow, footer. Turnover is null for funds.</p>
          </div>
          <DataTable
            columns={summaryCols}
            rows={d.performance.summary}
            rowKey={(r) => r.key}
            caption="Backtest summary by strategy"
            initialSort={{ id: 'post', dir: 'desc' }}
            rowTone={(r) => (r.key === 'plan' ? 'accent' : undefined)}
            renderExpanded={(r) => (
              <p className="text-small text-fg-2">
                Volatility <span className="text-mono text-fg-1">{fmtPct(r.volatility)}</span> · Sharpe <span className="text-mono text-fg-1">{fmtNum(r.sharpe)}</span> · Turnover <span className="text-mono text-fg-1">{fmtX(r.turnover)}</span>
              </p>
            )}
            footer="CAGR 2013–2026, backtest. Funds pay long-term tax at the end and an expense ratio."
          />
        </Card>
        <Card padding="none" className="overflow-hidden">
          <div className="px-4 pb-3 pt-4 sm:px-5">
            <h3 className="font-mono text-[13px] font-semibold text-fg-1">DataTable&lt;Stock&gt;</h3>
            <p className="mt-0.5 text-[12.5px] text-fg-3">dense, maxHeight, sticky column, rowMuted for non-eligible stocks, BarCell and TierBadge cells, mobileCard.</p>
          </div>
          <DataTable
            columns={stockCols}
            rows={sample}
            rowKey={(r) => r.ticker}
            caption="Sample of the universe"
            dense
            maxHeight="300px"
            initialSort={{ id: 'z', dir: 'desc' }}
            rowMuted={(r) => !r.eligible}
            mobileCard={(r) => (
              <div className="flex items-center justify-between gap-3">
                <TickerCell ticker={r.ticker} sector={r.sector} inPlan={inPlan.has(bare(r.ticker))} />
                <span className="flex items-center gap-3">
                  <TierBadge tier={r.tier} />
                  <span className="text-mono w-[7ch] text-right text-fg-1">{fmtSignedNum(r.z)}</span>
                </span>
              </div>
            )}
          />
        </Card>
      </div>
    </Section>
  )
}

// ---------------------------------------------------------------- pure SVG / HTML charts
function MicroCharts({ d, plan }: { d: AllData; plan: Plan | null }) {
  const perf = d.performance
  const present = STRATEGY_ORDER.filter((k) => Array.isArray(perf.yearly[k]))
  const years = perf.yearly.years.map(String)
  const ladder = d.research.ladder.filter((r) => r.horizon === '3m')
  const sectors = plan ? Object.entries(plan.sector_weights) : []
  const risk = plan
    ? plan.orders
        .filter((o) => o.target_qty > 0)
        .map((o) => ({ o, risk: plan.risk_contribution[o.ticker] ?? 0, weight: (o.target_qty * o.price) / plan.nav }))
        .sort((a, b) => b.risk - a.risk)
        .slice(0, 8)
    : []
  const planGrowth = perf.growth.plan ?? []

  return (
    <Section title="Charts: pure SVG and HTML" description="@/components/charts: safe to import anywhere (no Recharts). Every chart sits in a ChartCard with a summary sentence and a data table.">
      <div className="grid gap-3 lg:grid-cols-2 lg:gap-4">
        {plan ? (
          <ChartCard
            title="HBarList: sector weights"
            subtitle="rows; max?; refLine?; ariaLabel. One hue, ranked, with a labelled limit line."
            summary={`Largest sector ${sectorLabel(sectors[0]?.[0])} at ${fmtPct(sectors[0]?.[1] ?? null)}, under the 35% limit.`}
            caption="Share of the account after today's orders."
            table={{
              columns: [{ key: 'sector', label: 'Sector' }, { key: 'weight', label: 'Weight', format: (v) => fmtPct(v as number) }],
              rows: sectors.map(([s, w]) => ({ sector: sectorLabel(s), weight: w })),
            }}
          >
            <HBarList
              ariaLabel="Sector weights"
              max={0.4}
              refLine={{ value: 0.35, label: 'Limit 35%' }}
              rows={sectors.map(([s, w]) => ({ key: s, label: sectorLabel(s), value: w, valueLabel: fmtPct(w) }))}
            />
          </ChartCard>
        ) : null}
        {plan ? (
          <ChartCard
            title="HBarList: risk share vs weight"
            subtitle="marker + markerLabel add a tick on the same scale; emphasis takes the accent."
            summary={`${bare(risk[0]?.o.ticker ?? '')} carries the largest share of portfolio risk at ${fmtPct(risk[0]?.risk ?? null)}.`}
            caption="Bar: share of portfolio risk. Tick: share of the money."
            table={{
              columns: [{ key: 'stock', label: 'Stock' }, { key: 'risk', label: 'Risk share', format: (v) => fmtPct(v as number) }, { key: 'weight', label: 'Weight', format: (v) => fmtPct(v as number) }],
              rows: risk.map((r) => ({ stock: bare(r.o.ticker), risk: r.risk, weight: r.weight })),
            }}
          >
            <HBarList
              ariaLabel="Risk share and weight by stock"
              rows={risk.map((r, i) => ({
                key: r.o.ticker, label: bare(r.o.ticker), sub: sectorLabel(r.o.sector), value: r.risk, valueLabel: fmtPct(r.risk),
                marker: r.weight, markerLabel: 'Weight', emphasis: i === 0,
              }))}
            />
          </ChartCard>
        ) : null}
        <ChartCard
          className="lg:col-span-2"
          title="Dumbbell: variant ladder (3 months)"
          subtitle="rows {a, b}; aLabel; bLabel; format; domain; zeroLine. Hollow = raw, filled = size-neutral."
          summary="For each model variant, the raw top-fifth edge and the edge after removing the size tilt. v3 is the current model."
          table={{
            columns: [
              { key: 'variant', label: 'Variant' }, { key: 'description', label: 'Description' },
              { key: 'raw', label: 'Raw', format: (v) => fmtPct(v as number, { digits: 2 }) },
              { key: 'neutral', label: 'Size-neutral', format: (v) => fmtPct(v as number, { digits: 2 }) },
            ],
            rows: ladder.map((r) => ({ variant: r.variant, description: r.description, raw: r.top_vs_avg, neutral: r.size_neutral })),
          }}
        >
          <Dumbbell
            ariaLabel="Raw and size-neutral edge by variant"
            aLabel="Raw"
            bLabel="Size-neutral"
            domain={[0, 0.045]}
            zeroLine
            format={(v) => fmtPct(v, { digits: 2 })}
            rows={ladder.map((r) => ({ key: r.variant, label: r.variant, sub: r.description, a: r.top_vs_avg, b: r.size_neutral, emphasis: r.variant === 'v3' }))}
          />
        </ChartCard>
        <ChartCard
          className="lg:col-span-2"
          title="HeatGrid: year by year"
          subtitle="rowLabels; colLabels; values; format; maxAbs; colNotes. A real table; the signed value is always printed."
          honesty="backtest"
          summary="Calendar-year return before tax for each strategy, 2013 to 2026."
          caption={`* ${years[0]} starts ${fmtDateShort(perf.period[0])}; ${years[years.length - 1]} runs to ${fmtDateShort(perf.period[1])}.`}
        >
          <HeatGrid
            caption="Calendar-year return by strategy"
            rowLabels={present.map((k) => ({ key: k, text: STRATEGY_META[k].label, label: <StrategySwatch k={k} label /> }))}
            colLabels={years}
            values={present.map((k) => perf.yearly[k] as number[])}
            maxAbs={0.6}
            format={(v) => fmtPct(v, { digits: 0, signed: true })}
            colNotes={{ [years[0]]: `Starts ${fmtDate(perf.period[0])}`, [years[years.length - 1]]: `Runs to ${fmtDate(perf.period[1])}` }}
          />
        </ChartCard>
        <Demo name="MiniLine · Sparkline · ChartLegend" props="series; height?; log?; endLabels?; labels?; format?; baseline? · values · items; onToggle?">
          <ChartLegend
            className="mb-1"
            items={(['plan', 'niftybees'] as StrategyKey[]).map((k) => ({ key: k, label: STRATEGY_META[k].label, color: STRATEGY_META[k].color, emphasis: k === 'plan' }))}
          />
          <MiniLine
            ariaLabel="Growth of ₹1: the plan and NIFTYBEES"
            log
            endLabels
            baseline={1}
            height={120}
            labels={clampDates(perf.growth.dates, perf.period[1]).map(fmtDate)}
            format={(v) => `₹${fmtNum(v, 2)}`}
            series={(['plan', 'niftybees'] as StrategyKey[]).filter((k) => perf.growth[k]).map((k) => {
              const v = perf.growth[k] as number[]
              return { key: k, values: v, color: STRATEGY_META[k].color, emphasis: k === 'plan', label: STRATEGY_META[k].label, endLabel: `₹${fmtNum(v[v.length - 1], 2)}` }
            })}
          />
          <Row className="mt-4 gap-6 text-small text-fg-2">
            <span className="inline-flex items-center gap-2">Sparkline <Sparkline values={planGrowth.slice(-52)} /></span>
            <span className="inline-flex items-center gap-2">zero line <Sparkline values={(d.tracker.current.ic_roll20 ?? []).slice(-60)} zero width={96} /></span>
          </Row>
        </Demo>
        <Demo name="BarCell" props="value: number | null; max; format" note="Diverging from a centre zero line; clipped at max; the signed number is always printed.">
          <div className="flex flex-col items-end gap-1.5">
            {d.universe.stocks.slice(0, 5).map((s) => (
              <div key={s.ticker} className="flex w-full items-center justify-between gap-4">
                <span className="font-mono text-[13px] text-fg-1">{s.ticker}</span>
                <BarCell value={s.ret_3m} max={0.4} format={(v) => fmtPct(v, { signed: true })} />
              </div>
            ))}
            <div className="flex w-full items-center justify-between gap-4">
              <span className="font-mono text-[13px] text-fg-3">null</span>
              <BarCell value={null} max={0.4} format={(v) => fmtPct(v)} />
            </div>
          </div>
        </Demo>
      </div>
    </Section>
  )
}

// ---------------------------------------------------------------- Recharts wrappers
function RechartsSection({ d }: { d: AllData }) {
  const perf = d.performance
  const presentKeys = STRATEGY_ORDER.filter((k) => Array.isArray(perf.growth[k]))
  const [visible, setVisible] = useState<StrategyKey[]>(DEFAULT_VISIBLE.filter((k) => presentKeys.includes(k)))
  const [range, setRange] = useState<Range>('all')
  const [scale, setScale] = useState<'log' | 'linear'>('log')

  const growthAll = useMemo(() => toRows(clampDates(perf.growth.dates, perf.period[1]), perf.growth), [perf])
  const growth = useMemo(() => {
    const last = growthAll.length ? growthAll[growthAll.length - 1].t : 0
    // 'All' is already based at ₹1 on the first day of the backtest: rebase only the shorter ranges.
    return range === 'all' ? growthAll : rebase(sliceFrom(growthAll, rangeStart(last, range)), presentKeys)
  }, [growthAll, range, presentKeys])
  const shown = presentKeys.filter((k) => visible.includes(k))
  const toggle = (key: string) => {
    const k = key as StrategyKey
    setVisible((v) => (v.includes(k) ? (v.length > 1 ? v.filter((x) => x !== k) : v) : [...v, k]))
  }
  const endOf = (k: StrategyKey) => lastValue(growth, k)?.v ?? null
  const yearEnd = useMemo(() => {
    const byYear = new Map<number, (typeof growth)[number]>()
    for (const r of growth) byYear.set(new Date(r.t).getUTCFullYear(), r)
    return [...byYear.entries()].map(([year, r]) => ({ year, ...Object.fromEntries(shown.map((k) => [k, r[k] ?? null])) }))
  }, [growth, shown])

  const dd = useMemo(() => toRows(clampDates(perf.drawdown.dates, perf.period[1]), perf.drawdown), [perf])
  const ddMin = useMemo(() => {
    let best: { t: number; v: number } | null = null
    for (const r of dd) {
      const v = r.plan
      if (typeof v === 'number' && (best === null || v < best.v)) best = { t: r.t, v }
    }
    return best
  }, [dd])

  const cur = d.tracker.current
  const tracker = useMemo(
    () =>
      (cur.dates ?? []).map((date, i) => ({
        t: isoToT(date),
        tmb: cur.tmb_cum?.[i] ?? null,
        cost: d.tracker.cost_floor * (i + 1),
        ic: cur.ic?.[i] ?? null,
        roll: cur.ic_roll20?.[i] ?? null,
      })),
    [cur, d.tracker.cost_floor],
  )

  const surv = d.research.survivorship
  const monthly = d.news.monthly.map((m) => ({
    month: m.month, MATERIAL: m.MATERIAL ?? 0, EARNINGS: m.EARNINGS ?? 0, CATALYST_POS: m.CATALYST_POS ?? 0,
  }))
  const lastMonth = monthly.length ? monthly[monthly.length - 1].month : undefined

  return (
    <Section title="Charts: Recharts wrappers" description="@/components/charts/recharts: TimeSeriesChart and ColumnChart. Import only from chart pages, never from the shell or Overview.">
      <div className="flex flex-col gap-3 lg:gap-4">
        <ChartCard
          title="TimeSeriesChart: growth of ₹1"
          subtitle="Before tax, after costs. Log scale: equal distances are equal percentage moves."
          honesty="backtest"
          height={360}
          actions={
            <>
              <Segmented size="sm" ariaLabel="Range" value={range} onChange={setRange} options={RANGES} />
              <Segmented size="sm" ariaLabel="Scale" value={scale} onChange={setScale} options={[{ value: 'log', label: 'Log' }, { value: 'linear', label: 'Linear' }]} />
            </>
          }
          legend={
            <ChartLegend
              onToggle={toggle}
              items={presentKeys.map((k) => ({ key: k, label: STRATEGY_META[k].label, color: STRATEGY_META[k].color, emphasis: k === 'plan', hidden: !visible.includes(k) }))}
            />
          }
          summary={`From ${fmtDate(growth[0] ? tToIso(growth[0].t) : perf.period[0])} to ${fmtDate(perf.period[1])}, ₹1 grew to ${shown.map((k) => `₹${fmtNum(endOf(k), 2)} in ${STRATEGY_META[k].label}`).join(', ')}.`}
          caption="Weekly closes. Every line except NIFTYBEES uses today's stock list (survivorship). Legend chips toggle series without recolouring the rest."
          table={{
            columns: [{ key: 'year', label: 'Year end' }, ...shown.map((k) => ({ key: k, label: STRATEGY_META[k].label, format: (v: string | number | null) => `₹${fmtNum(v as number, 2)}` }))],
            rows: yearEnd,
          }}
        >
          <TimeSeriesChart
            data={growth}
            series={shown.map((k) => ({ key: k, label: STRATEGY_META[k].label, color: STRATEGY_META[k].color, emphasis: k === 'plan' }))}
            yScale={scale}
            yFormat={fmtAxisRupee}
            tooltipFormat={(v) => `₹${fmtNum(v, 2)}`}
            refLines={[{ y: 1, label: 'Start: ₹1' }]}
            endLabels
            endLabelFormat={(v) => `₹${fmtNum(v, 2)}`}
          />
        </ChartCard>

        <div className="grid gap-3 lg:grid-cols-2 lg:gap-4">
          <ChartCard
            title="TimeSeriesChart: area + annotated point"
            subtitle="series.area adds a 10% wash; points adds a labelled dot; yDomain pins the axis."
            honesty="backtest"
            height={220}
            summary={`The plan's deepest weekly drawdown was ${fmtPct(ddMin?.v ?? null)} on ${ddMin ? fmtDate(tToIso(ddMin.t)) : '—'}.`}
            caption="Weekly closes, so shallower than the daily worst."
          >
            <TimeSeriesChart
              height={220}
              data={dd}
              series={[
                { key: 'niftybees', label: STRATEGY_META.niftybees.label, color: STRATEGY_META.niftybees.color },
                { key: 'plan', label: STRATEGY_META.plan.label, color: STRATEGY_META.plan.color, emphasis: true, area: true },
              ]}
              yFormat={fmtAxisPct}
              tooltipFormat={(v) => fmtPct(v)}
              yDomain={[-0.4, 0]}
              yTicks={[-0.4, -0.3, -0.2, -0.1, 0]}
              refLines={[{ y: 0 }]}
              points={ddMin ? [{ t: ddMin.t, y: ddMin.v, label: `${fmtPct(ddMin.v)} · ${fmtDate(tToIso(ddMin.t))}`, color: STRATEGY_META.plan.color, position: 'right' }] : []}
            />
          </ChartCard>
          <ChartCard
            title="TimeSeriesChart: threshold line + end labels"
            subtitle="series.dashed is for thresholds only: here, the cost of one round trip a day."
            height={220}
            legend={
              <ChartLegend
                items={[
                  { key: 'tmb', label: 'Top fifth minus bottom fifth, before costs', color: 'var(--accent)', emphasis: true },
                  { key: 'cost', label: 'Cost of one round trip a day', color: 'var(--chart-muted)', shape: 'dash' },
                ]}
              />
            }
            summary={`Over ${tracker.length} sessions the summed daily spread reached ${fmtPct(tracker[tracker.length - 1]?.tmb ?? null)}, below the ${fmtPct(tracker[tracker.length - 1]?.cost ?? null)} it would have cost to trade.`}
            caption="A sum of daily average spreads, not a tradable return."
          >
            <TimeSeriesChart
              height={220}
              data={tracker}
              series={[
                { key: 'cost', label: 'Cost floor', color: 'var(--chart-muted)', dashed: true },
                { key: 'tmb', label: 'Spread', color: 'var(--accent)', emphasis: true },
              ]}
              yFormat={fmtAxisPct}
              tooltipFormat={(v) => fmtPct(v, { signed: true })}
              refLines={[{ y: 0 }]}
              endLabels
              endLabelFormat={(v) => fmtPct(v, { signed: true })}
            />
          </ChartCard>
          <ChartCard
            title="TimeSeriesChart: bars behind a line"
            subtitle="bars draws thin columns from zero (daily IC) under the 20-day average; nulls break the line."
            height={220}
            legend={
              <ChartLegend
                items={[
                  { key: 'roll', label: '20-day average', color: 'var(--accent)', emphasis: true },
                  { key: 'ic', label: 'Daily IC', color: 'var(--chart-muted)', shape: 'rect' },
                ]}
              />
            }
            summary="Daily rank correlation of intraday predictions with the close, and its 20-day average."
          >
            <TimeSeriesChart
              height={220}
              data={tracker}
              series={[{ key: 'roll', label: '20-day average', color: 'var(--accent)', emphasis: true }]}
              bars={{ key: 'ic', color: 'var(--chart-muted)', label: 'Daily IC' }}
              yFormat={(v) => fmtNum(v, 2)}
              tooltipFormat={(v) => fmtSignedNum(v, 3)}
              refLines={[{ y: 0 }]}
            />
          </ChartCard>
          <ChartCard
            title="ColumnChart: last and extremes labelled"
            subtitle="labelLastAndExtremes prints three values only; tooltipFooter adds context from the row."
            height={220}
            summary={`The share of each year's 100 most traded stocks missing from today's list ranges from ${fmtPct(Math.min(...surv.map((s) => s.share_missing)), { digits: 0 })} to ${fmtPct(Math.max(...surv.map((s) => s.share_missing)), { digits: 0 })}.`}
            caption="Missing stocks include delisted and merged names."
            table={{
              columns: [{ key: 'year', label: 'Year' }, { key: 'missing', label: 'Missing' }, { key: 'top100_ever', label: 'In top 100 that year' }, { key: 'share_missing', label: 'Share', format: (v) => fmtPct(v as number, { digits: 0 }) }],
              rows: surv.map((s) => ({ year: s.year, missing: s.missing, top100_ever: s.top100_ever, share_missing: s.share_missing })),
            }}
          >
            <ColumnChart
              height={220}
              data={surv.map((s) => ({ ...s, year: String(s.year) }))}
              xKey="year"
              series={[{ key: 'share_missing', label: 'Share missing', color: 'var(--chart-muted)' }]}
              yFormat={fmtAxisPct}
              yDomain={[0, 0.5]}
              labelLastAndExtremes
              tooltipFooter={(row) => (
                <>
                  {String(row.missing)} of {String(row.top100_ever)} are not in today's list
                  <br />
                  <span className="text-fg-3">e.g. {String(row.examples)}</span>
                </>
              )}
            />
          </ChartCard>
        </div>

        <ChartCard
          title="ColumnChart: stacked, with a month in progress"
          subtitle="stacked puts a 2px surface gap between segments; highlightX dims the unfinished month and labels it."
          height={260}
          legend={
            <ChartLegend
              items={(['CATALYST_POS', 'EARNINGS', 'MATERIAL'] as const).map((c) => ({ key: c, label: EVENT_CLASS_META[c].label, color: EVENT_CLASS_META[c].color, shape: 'rect' as const }))}
            />
          }
          summary={`Material filings per month from ${fmtMonth(monthly[0]?.month)} to ${fmtMonth(lastMonth)}; earnings seasons are the quarterly peaks.`}
          table={{
            columns: [{ key: 'month', label: 'Month', format: (v) => fmtMonth(String(v)) }, { key: 'MATERIAL', label: 'Material' }, { key: 'EARNINGS', label: 'Earnings' }, { key: 'CATALYST_POS', label: 'Positive catalyst' }],
            rows: monthly,
          }}
        >
          <ColumnChart
            height={260}
            data={monthly}
            xKey="month"
            stacked
            series={[
              { key: 'MATERIAL', label: EVENT_CLASS_META.MATERIAL.label, color: EVENT_CLASS_META.MATERIAL.color },
              { key: 'EARNINGS', label: EVENT_CLASS_META.EARNINGS.label, color: EVENT_CLASS_META.EARNINGS.color },
              { key: 'CATALYST_POS', label: EVENT_CLASS_META.CATALYST_POS.label, color: EVENT_CLASS_META.CATALYST_POS.color },
            ]}
            yFormat={(v) => fmtInt(v)}
            xTicks={monthly.filter((m) => m.month.endsWith('-01')).map((m) => m.month)}
            xFormat={(m) => m.slice(0, 4)}
            tooltipLabelFormat={fmtMonth}
            highlightX={lastMonth}
            highlightLabel={lastMonth ? `${fmtMonth(lastMonth).slice(0, 3)} to date` : undefined}
          />
        </ChartCard>
      </div>
    </Section>
  )
}
