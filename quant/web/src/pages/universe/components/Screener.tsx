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
import { parseFlag } from '@/lib/ticker'
import { Button, Card, ChipToggleGroup, DataTable, EmptyState, SearchInput, Segmented, type Column } from '@/components/ui'
import { ICON, ICON_SM, Search, X } from '@/components/ui/icons'
import {
  NO_FILTERS, SORTS, TOP_TIER, applyFilters, bandWords, decileOf, isFiltered, rankMap, sectorCounts, sortStocks,
  type Eligibility, type Filters, type SortKey,
} from '../lib'
import { SectorFilter } from './SectorFilter'

type MobileView = 'signal' | 'returns' | 'risk' | 'cards'

// Below these card widths (measured with today's widest values) the return bars become plain signed
// numbers, then the liquidity column leaves, then volatility.
const SHOW_BARS = 1010
const SHOW_ALL_COLUMNS = 820
const SHOW_VOL = 720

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

/** Where a stock stands: its position and which tenth that is. Tier and z are one hover (or one row-expand) away. */
function RankCell({ s, rank, total }: { s: Stock; rank: number | null; total: number }) {
  if (rank === null) {
    return (
      <span className="font-sans text-fg-3" title="Not ranked: not among the most traded stocks">
        {DASH}<span className="sr-only">Not ranked</span>
      </span>
    )
  }
  const decile = decileOf(s.tier, rank, total)
  return (
    <span
      className="inline-flex items-baseline gap-1.5 whitespace-nowrap"
      title={`Rank ${rank} of ${total}${s.tier !== null ? ` · tier ${s.tier} of 10` : ''}${s.z !== null ? ` · z ${fmtSignedNum(s.z, 2)}` : ''}`}
    >
      <span className="font-mono text-[13px] font-medium text-fg-1">#{rank}</span>
      <span className="font-sans text-[12.5px] text-fg-2">· {bandWords(decile)}</span>
    </span>
  )
}

/** The detail behind a row: the model's own numbers, and the rest of what the file says about the stock. */
function StockDetail({ s, rank, total, flag }: { s: Stock; rank: number | null; total: number; flag?: string }) {
  const info = flag && flag.trim() ? parseFlag(flag) : null
  const item = (label: string, value: React.ReactNode) => (
    <div className="min-w-0">
      <dt className="text-[11.5px] leading-4 text-fg-3">{label}</dt>
      <dd className="text-mono mt-0.5 text-fg-1">{value}</dd>
    </div>
  )
  return (
    <div className="flex flex-col gap-2 whitespace-normal font-sans">
      <dl className="grid grid-cols-3 gap-x-6 gap-y-2 sm:grid-cols-6">
        {item('Rank', rank === null ? 'Not ranked' : `${rank} of ${total}`)}
        {item('Tier', <span className="inline-flex items-center gap-1.5"><TierBadge tier={s.tier} />{s.tier !== null ? <span className="font-sans text-[12px] text-fg-3">of 10</span> : null}</span>)}
        {item('Size-neutral z', s.z === null ? DASH : fmtSignedNum(s.z, 2))}
        {item('Score percentile', fmtScore(s.score_pct))}
        {item('Liquidity rank', fmtInt(s.liquidity_rank))}
        {item('Volatility', fmtPct(s.vol, { digits: 0 }))}
      </dl>
      <p className="max-w-[92ch] text-[12.5px] leading-[18px] text-fg-3">
        {s.eligible
          ? 'Tier is the tenth of the most traded stocks the score falls in (10 = best). z is the same score in standard deviations from their average, after size is taken out.'
          : 'Not among the most traded stocks, so it is tracked but not ranked and cannot enter the plan.'}
        {info ? <span className="text-fg-2"> Flag: {info.text}</span> : null}
      </p>
    </div>
  )
}

function StockCard({ s, inPlan, flag, rank, total }: { s: Stock; inPlan: boolean; flag?: string; rank: number | null; total: number }) {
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
        <span className="shrink-0 text-right">
          <RankCell s={s} rank={rank} total={total} />
          {rank === null ? <span className="block text-[11.5px] leading-4 text-fg-3">Not ranked</span> : null}
        </span>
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
  const ranks = useMemo(() => rankMap(stocks), [stocks])
  const rankOf = (s: Stock) => ranks.get(s.ticker) ?? null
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
      stock: {
        id: 'stock', header: 'Stock', accessor: (s) => bare(s.ticker), sticky: true,
        // The flag mark needs room: the narrow phone column sets leave it to the Cards view.
        cell: (s) => <TickerCell ticker={s.ticker} sector={s.sector} inPlan={held(s)} flag={isMd ? flagOf(s) : undefined} className={isMd ? undefined : 'max-w-[7rem]'} />,
      },
      rank: {
        id: 'rank', header: 'Rank',
        headerTitle: `Position among the ${ranks.size} most traded stocks by the model's score: 1 is best. The phrase says which tenth that is`,
        accessor: (s) => rankOf(s), cell: (s) => <RankCell s={s} rank={rankOf(s)} total={ranks.size} />,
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
      return pick(['stock', 'rank', 'ret_3m'])
    }
    return pick(
      roomy
        ? ['stock', 'rank', 'ret_1m', 'ret_3m', 'ret_1y', 'vol', 'liq', 'price']
        : w >= SHOW_VOL
          ? ['stock', 'rank', 'ret_1m', 'ret_3m', 'ret_1y', 'vol', 'price']
          : ['stock', 'rank', 'ret_1m', 'ret_3m', 'ret_1y', 'price'],
    )
    // `held` reads inPlan only, `flagOf` reads flags only, `rankOf` reads ranks only.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [width, isMd, view, inPlan, flags, ranks])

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
    <p className="max-w-[100ch] py-1 text-[12.5px] leading-[18px] text-fg-3">
      Rank is the model's order among the {eligibleCount} most traded stocks: 1 is its favourite. The other {stocks.length - eligibleCount}{' '}
      stocks are tracked but not ranked, and cannot enter the plan. {isMd ? 'Open a row for its tier and z-score.' : 'The Cards view shows every number for a stock.'}
    </p>
  )

  const chips = [
    { value: 'top', label: `Top ${(11 - TOP_TIER) * 10}%`, count: topCount },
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
            caption="Universe: every tracked stock with its rank, returns, volatility, liquidity and price"
            mobileCard={(s) => <StockCard s={s} inPlan={held(s)} flag={flagOf(s)} rank={rankOf(s)} total={ranks.size} />}
            empty={empty}
            footer={footer}
          />
        ) : (
          <DataTable<Stock>
            key={isMd ? 'table' : `table-${view}`}
            columns={columns}
            rows={rows}
            rowKey={(s) => s.ticker}
            caption="Universe: every tracked stock with its rank, returns, volatility, liquidity and price"
            initialSort={{ id: 'rank', dir: 'asc' }}
            renderExpanded={isMd ? (s) => <StockDetail s={s} rank={rankOf(s)} total={ranks.size} flag={flagOf(s)} /> : undefined}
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
