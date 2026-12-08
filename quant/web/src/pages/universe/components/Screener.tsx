import { useMemo, useState } from 'react'
import { cn } from '@/lib/cn'
import { DASH, fmtINR, fmtInt, fmtPct, fmtSignedNum } from '@/lib/format'
import { bare } from '@/lib/ticker'
import { useElementSize } from '@/lib/useElementSize'
import { useIsMd } from '@/lib/useMediaQuery'
import { sectorLabel } from '@/data/constants'
import type { Stock } from '@/data/types'
import { BarCell } from '@/components/charts'
import { TickerCell, TierBadge } from '@/components/domain'
import { Button, Card, ChipToggleGroup, DataTable, EmptyState, SearchInput, Segmented, type Column } from '@/components/ui'
import { ICON, ICON_SM, Search, X } from '@/components/ui/icons'
import {
  NO_FILTERS, SORTS, TOP_TIER, applyFilters, isFiltered, sectorCounts, sortStocks,
  type Eligibility, type Filters, type SortKey,
} from '../lib'
import { SectorFilter } from './SectorFilter'

type MobileView = 'signal' | 'returns' | 'risk' | 'cards'

// Below these card widths (measured with today's widest values) the return bars become plain signed
// numbers, then the rank and liquidity columns leave, then volatility.
const SHOW_BARS = 1066
const SHOW_ALL_COLUMNS = 856
const SHOW_VOL = 752

const fmtPrice = (v: number | null) => fmtINR(v, { digits: v !== null && v < 1000 ? 2 : 0 })
const fmtRet = (v: number) => fmtPct(v, { signed: true })
const fmtScore = (v: number | null) => (v === null ? DASH : fmtInt(Math.round(v * 100)))

/** A signed return as coloured mono text: the sign carries the direction, the colour repeats it. */
function Ret({ value }: { value: number | null }) {
  if (value === null || !Number.isFinite(value)) return <span className="text-mono text-fg-3">{DASH}</span>
  const zero = Number((value * 100).toFixed(1)) === 0
  return <span className={cn('text-mono', zero ? 'text-fg-2' : value > 0 ? 'text-pos' : 'text-neg')}>{fmtRet(value)}</span>
}

function Dim({ children }: { children: string }) {
  return children === DASH ? <span className="text-fg-3">{DASH}</span> : <>{children}</>
}

function StockCard({ s, inPlan, flag }: { s: Stock; inPlan: boolean; flag?: string }) {
  const stat = (label: string, value: React.ReactNode) => (
    <div className="min-w-0">
      <dt className="text-[11.5px] leading-4 text-fg-3">{label}</dt>
      <dd className="text-mono mt-0.5 text-fg-1">{value}</dd>
    </div>
  )
  return (
    <div className={cn('flex flex-col gap-2.5', !s.eligible && 'text-fg-2')}>
      <div className="flex items-start justify-between gap-3">
        <TickerCell ticker={s.ticker} sector={s.sector} inPlan={inPlan} flag={flag} />
        <div className="flex shrink-0 items-center gap-2.5">
          <span className="text-right">
            <span className="text-mono block text-fg-1">{s.z === null ? DASH : `z ${fmtSignedNum(s.z, 2)}`}</span>
            <span className="block text-[11.5px] leading-4 text-fg-3">{s.score_pct === null ? 'Not ranked' : `Score ${fmtScore(s.score_pct)}`}</span>
          </span>
          <TierBadge tier={s.tier} className="h-7 w-8 text-[13px]" />
        </div>
      </div>
      <dl className="grid grid-cols-3 gap-x-3 gap-y-2">
        {stat('1 month', <Ret value={s.ret_1m} />)}
        {stat('3 months', <Ret value={s.ret_3m} />)}
        {stat('1 year', <Ret value={s.ret_1y} />)}
        {stat('Volatility', fmtPct(s.vol, { digits: 0 }))}
        {stat('Liquidity rank', fmtInt(s.liquidity_rank))}
        {stat('Price', fmtPrice(s.price))}
      </dl>
    </div>
  )
}

export interface ScreenerProps {
  stocks: Stock[]
  /** Bare tickers held after today's orders; null when plan.json is unavailable. */
  inPlan: Set<string> | null
  /** Flags the sheet carries, by bare ticker; null when plan.json is unavailable. */
  flags?: Map<string, string> | null
}

export function Screener({ stocks, inPlan, flags = null }: ScreenerProps) {
  const [filters, setFilters] = useState<Filters>(NO_FILTERS)
  const [view, setView] = useState<MobileView>('signal')
  const [sortKey, setSortKey] = useState<SortKey>('score')
  const isMd = useIsMd()
  const [ref, { width }] = useElementSize<HTMLDivElement>()

  const set = (patch: Partial<Filters>) => setFilters((f) => ({ ...f, ...patch }))
  const sectors = useMemo(() => sectorCounts(stocks), [stocks])
  const eligibleCount = useMemo(() => stocks.filter((s) => s.eligible).length, [stocks])
  const topCount = useMemo(() => stocks.filter((s) => s.tier !== null && s.tier >= TOP_TIER).length, [stocks])
  const rows = useMemo(() => applyFilters(stocks, filters, inPlan), [stocks, filters, inPlan])
  const held = (s: Stock) => inPlan?.has(bare(s.ticker)) ?? false
  const flagOf = (s: Stock) => flags?.get(bare(s.ticker))
  const filtered = isFiltered(filters)
  const cards = !isMd && view === 'cards'
  const cardRows = useMemo(() => (cards ? sortStocks(rows, sortKey) : rows), [cards, rows, sortKey])

  const columns = useMemo(() => {
    const w = width || 1200
    const bars = isMd && w >= SHOW_BARS
    const roomy = isMd && w >= SHOW_ALL_COLUMNS
    const ret = (id: 'ret_1m' | 'ret_3m' | 'ret_1y', header: string, title: string, max: number): Column<Stock> => ({
      id,
      header,
      headerTitle: title,
      accessor: (s) => s[id],
      cell: (s) => (bars ? <BarCell value={s[id]} max={max} format={fmtRet} /> : <Ret value={s[id]} />),
      align: 'right',
      sortDescFirst: true,
    })
    const all: Record<string, Column<Stock>> = {
      rank: {
        id: 'rank', header: '#', accessor: () => null, sortable: false, align: 'right',
        cell: (_s, i) => <span className="text-fg-3">{i + 1}</span>,
      },
      stock: {
        id: 'stock', header: 'Stock', accessor: (s) => bare(s.ticker), sticky: true,
        // The flag mark needs room: the narrow phone column sets leave it to the Cards view.
        cell: (s) => <TickerCell ticker={s.ticker} sector={s.sector} inPlan={held(s)} flag={isMd ? flagOf(s) : undefined} className={isMd ? undefined : 'max-w-[7rem]'} />,
      },
      tier: {
        id: 'tier', header: 'Tier', headerTitle: 'Decile of the model score among the 100 most traded (10 = best)',
        accessor: (s) => s.tier, cell: (s) => <TierBadge tier={s.tier} />, align: 'center', sortDescFirst: true,
      },
      z: {
        id: 'z', header: 'z', headerTitle: 'Size-neutral z-score among the 100 most traded',
        accessor: (s) => s.z, cell: (s) => <Dim>{fmtSignedNum(s.z, 2)}</Dim>, align: 'right', sortDescFirst: true,
      },
      score: {
        id: 'score', header: 'Score', headerTitle: 'Percentile among the 100 most traded',
        accessor: (s) => s.score_pct, cell: (s) => <Dim>{fmtScore(s.score_pct)}</Dim>, align: 'right', sortDescFirst: true,
      },
      ret_1m: ret('ret_1m', '1M', 'Return over 1 month', 0.25),
      ret_3m: ret('ret_3m', '3M', 'Return over 3 months', 0.4),
      ret_1y: ret('ret_1y', '1Y', 'Return over 1 year', 1),
      vol: {
        id: 'vol', header: 'Vol', headerTitle: '63-day volatility, annualised',
        accessor: (s) => s.vol, cell: (s) => <Dim>{fmtPct(s.vol, { digits: 0 })}</Dim>, align: 'right', sortDescFirst: true,
      },
      liq: {
        id: 'liq', header: 'Liq', headerTitle: 'Liquidity rank: 1 = most traded',
        accessor: (s) => s.liquidity_rank, cell: (s) => <Dim>{fmtInt(s.liquidity_rank)}</Dim>, align: 'right',
      },
      price: {
        id: 'price', header: 'Price', headerTitle: 'Last close',
        accessor: (s) => s.price, cell: (s) => fmtPrice(s.price), align: 'right', sortDescFirst: true,
      },
    }
    const pick = (ids: string[]) => ids.map((id) => all[id])
    if (!isMd) {
      if (view === 'returns') return pick(['stock', 'ret_1m', 'ret_3m', 'ret_1y'])
      if (view === 'risk') return pick(['stock', 'vol', 'liq', 'price'])
      return pick(['stock', 'tier', 'z', 'score'])
    }
    return pick(
      roomy
        ? ['rank', 'stock', 'tier', 'z', 'score', 'ret_1m', 'ret_3m', 'ret_1y', 'vol', 'liq', 'price']
        : w >= SHOW_VOL
          ? ['stock', 'tier', 'z', 'score', 'ret_1m', 'ret_3m', 'ret_1y', 'vol', 'price']
          : ['stock', 'tier', 'z', 'score', 'ret_1m', 'ret_3m', 'ret_1y', 'price'],
    )
    // `held` reads inPlan only, `flagOf` reads flags only.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [width, isMd, view, inPlan, flags])

  const empty = (
    <EmptyState
      icon={<Search {...ICON} size={18} />}
      title="No stocks match these filters"
      body={filters.q.trim() ? `Nothing in the universe has “${filters.q.trim()}” in its ticker with the other filters on.` : 'Loosen a filter to see more of the universe.'}
      action={
        <Button variant="soft" size="sm" onClick={() => setFilters(NO_FILTERS)}>
          Clear filters
        </Button>
      }
    />
  )

  const footer = (
    <div className="flex flex-col gap-2 py-1 lg:flex-row lg:items-center lg:justify-between lg:gap-6">
      <p className="max-w-[84ch] text-[12.5px] leading-[18px] text-fg-3">
        Tiers are deciles of the model's score among the {eligibleCount} most traded stocks (10 = best). The other{' '}
        {stocks.length - eligibleCount} stocks are tracked but cannot enter the plan.
      </p>
      <div className="flex shrink-0 items-center gap-2 text-[12px] text-fg-3" aria-hidden>
        <span>Tier 1</span>
        <span className="flex gap-0.5">
          {Array.from({ length: 10 }, (_, i) => (
            <span
              key={i}
              className="h-3 w-3.5 rounded-[2px]"
              style={{ background: `color-mix(in oklab, var(--accent) ${4 + (i + 1) * 4}%, var(--surface-2))` }}
            />
          ))}
        </span>
        <span>10</span>
      </div>
    </div>
  )

  const chips = [
    { value: 'top', label: `Top tiers ${TOP_TIER}–10`, count: topCount },
    ...(inPlan ? [{ value: 'plan', label: 'In plan', count: stocks.filter(held).length }] : []),
  ]
  const chipValues = [...(filters.top ? ['top'] : []), ...(filters.inPlan ? ['plan'] : [])]

  return (
    <div ref={ref} className="min-w-0">
      <div className="mb-3 flex flex-col gap-3">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-2.5">
          <SearchInput
            value={filters.q}
            onChange={(q) => set({ q })}
            placeholder="Search ticker…"
            ariaLabel="Search by ticker"
            className="sm:w-52"
          />
          <Segmented<Eligibility>
            ariaLabel="Eligibility"
            value={filters.eligibility}
            onChange={(eligibility) => set({ eligibility })}
            options={[
              { value: 'all', label: 'All' },
              { value: 'eligible', label: `${eligibleCount} most traded` },
              { value: 'others', label: 'Others' },
            ]}
          />
          <ChipToggleGroup
            ariaLabel="Quick filters"
            options={chips}
            values={chipValues}
            onChange={(v) => set({ top: v.includes('top'), inPlan: v.includes('plan') })}
          />
          <SectorFilter sectors={sectors} values={filters.sectors} onChange={(v) => set({ sectors: v })} />
        </div>
        <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
          <div className="flex min-h-8 items-center gap-2">
            <p className="text-small text-fg-2" aria-live="polite" aria-atomic="true">
              Showing <span className="tnum font-medium text-fg-1">{rows.length}</span> of{' '}
              <span className="tnum">{stocks.length}</span>
            </p>
            {filtered ? (
              <Button variant="ghost" size="sm" onClick={() => setFilters(NO_FILTERS)} icon={<X {...ICON_SM} />} className="h-7 px-2 max-lg:h-9">
                Clear filters
              </Button>
            ) : null}
          </div>
          {isMd ? null : (
            <Segmented<MobileView>
              ariaLabel="Columns to show"
              size="sm"
              value={view}
              onChange={setView}
              options={[
                { value: 'signal', label: 'Signal' },
                { value: 'returns', label: 'Returns' },
                { value: 'risk', label: 'Risk' },
                { value: 'cards', label: 'Cards' },
              ]}
            />
          )}
        </div>
        {cards ? (
          <label className="flex items-center justify-between gap-3 text-small text-fg-2">
            <span>Sort by</span>
            <select
              value={sortKey}
              onChange={(e) => setSortKey(e.target.value as SortKey)}
              className="h-10 min-w-0 flex-1 rounded-sm border border-line bg-surface-1 px-2.5 text-fg-1"
            >
              {SORTS.map((s) => (
                <option key={s.key} value={s.key}>
                  {s.label}
                </option>
              ))}
            </select>
          </label>
        ) : null}
      </div>

      <Card padding="none" className="overflow-hidden">
        {cards ? (
          <DataTable<Stock>
            key="cards"
            columns={columns}
            rows={cardRows}
            rowKey={(s) => s.ticker}
            caption="Universe: every tracked stock with its tier, score, returns, volatility, liquidity and price"
            mobileCard={(s) => <StockCard s={s} inPlan={held(s)} flag={flagOf(s)} />}
            empty={empty}
            footer={footer}
          />
        ) : (
          <DataTable<Stock>
            key={isMd ? 'table' : `table-${view}`}
            columns={columns}
            rows={rows}
            rowKey={(s) => s.ticker}
            caption="Universe: every tracked stock with its tier, score, returns, volatility, liquidity and price"
            initialSort={{ id: 'score', dir: 'desc' }}
            maxHeight={isMd ? 'max(480px, calc(100dvh - 260px))' : 'max(420px, calc(100dvh - 200px))'}
            dense
            rowMuted={(s) => !s.eligible}
            empty={empty}
            footer={footer}
          />
        )}
      </Card>
      <p className="sr-only">
        {sectors.length} sectors: {sectors.map((s) => `${sectorLabel(s.sector)} ${s.count}`).join(', ')}.
      </p>
    </div>
  )
}
