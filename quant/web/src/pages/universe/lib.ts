// Filters, joins and derived tables for the screener. Everything is computed from universe.json (+ plan.json for the join).
import { compareNullable } from '@/lib/sort'
import { countBy } from '@/lib/stats'
import { bare } from '@/lib/ticker'
import { hasPlan, type PlanFile, type Stock } from '@/data/types'

export type Eligibility = 'all' | 'eligible' | 'others'

export interface Filters {
  q: string
  eligibility: Eligibility
  /** Tiers 8–10 only. */
  top: boolean
  inPlan: boolean
  /** Sector codes; empty means every sector. */
  sectors: string[]
}

export const NO_FILTERS: Filters = { q: '', eligibility: 'all', top: false, inPlan: false, sectors: [] }

export const TOP_TIER = 8

export function isFiltered(f: Filters): boolean {
  return f.q.trim() !== '' || f.eligibility !== 'all' || f.top || f.inPlan || f.sectors.length > 0
}

/** Bare tickers held after today's orders, or null when plan.json is not available (the page works without it). */
export function planTickers(plan: PlanFile | undefined): Set<string> | null {
  if (!plan || !hasPlan(plan)) return null
  return new Set(plan.orders.filter((o) => o.target_qty > 0).map((o) => bare(o.ticker)))
}

/** Filing and surveillance flags from the sheet by bare ticker (they cover stocks outside the plan too). */
export function planFlags(plan: PlanFile | undefined): Map<string, string> | null {
  if (!plan || !hasPlan(plan)) return null
  const out = new Map<string, string>()
  for (const [t, flag] of Object.entries(plan.flags ?? {})) if (flag) out.set(bare(t), flag)
  for (const o of plan.orders) if (o.flag) out.set(bare(o.ticker), o.flag)
  return out
}

export function applyFilters(stocks: Stock[], f: Filters, inPlan: Set<string> | null): Stock[] {
  const q = f.q.trim().toLowerCase()
  const sectors = f.sectors.length > 0 ? new Set(f.sectors) : null
  return stocks.filter((s) => {
    if (q && !bare(s.ticker).toLowerCase().includes(q)) return false
    if (f.eligibility === 'eligible' && !s.eligible) return false
    if (f.eligibility === 'others' && s.eligible) return false
    if (f.top && !(s.tier !== null && s.tier >= TOP_TIER)) return false
    if (f.inPlan && !(inPlan?.has(bare(s.ticker)) ?? false)) return false
    if (sectors && !sectors.has(s.sector)) return false
    return true
  })
}

/** Sectors present in the data with their stock counts, largest first. */
export function sectorCounts(stocks: Stock[]): { sector: string; count: number }[] {
  return [...countBy(stocks, (s) => s.sector)]
    .map(([sector, count]) => ({ sector, count }))
    .sort((a, b) => b.count - a.count || a.sector.localeCompare(b.sector))
}

export interface SectorTilt { sector: string; top: number; eligible: number; share: number }

/** Per sector: how many of its eligible stocks sit in tiers 8–10. Sectors with no eligible stock are left out. */
export function sectorTilts(stocks: Stock[]): SectorTilt[] {
  const by = new Map<string, { top: number; eligible: number }>()
  for (const s of stocks) {
    if (!s.eligible) continue
    const e = by.get(s.sector) ?? { top: 0, eligible: 0 }
    e.eligible += 1
    if (s.tier !== null && s.tier >= TOP_TIER) e.top += 1
    by.set(s.sector, e)
  }
  return [...by]
    .map(([sector, e]) => ({ sector, ...e, share: e.eligible > 0 ? e.top / e.eligible : 0 }))
    .sort((a, b) => b.share - a.share || b.top - a.top || a.sector.localeCompare(b.sector))
}

// ---- Sorting for the card view (the table sorts by its own headers)
export type SortKey = 'score' | 'ret_1m' | 'ret_3m' | 'ret_1y' | 'vol' | 'liq' | 'price' | 'ticker'

export const SORTS: { key: SortKey; label: string; get: (s: Stock) => string | number | null; dir: 'asc' | 'desc' }[] = [
  { key: 'score', label: 'Model score, best first', get: (s) => s.score_pct, dir: 'desc' },
  { key: 'ret_1m', label: '1-month return', get: (s) => s.ret_1m, dir: 'desc' },
  { key: 'ret_3m', label: '3-month return', get: (s) => s.ret_3m, dir: 'desc' },
  { key: 'ret_1y', label: '1-year return', get: (s) => s.ret_1y, dir: 'desc' },
  { key: 'vol', label: 'Volatility, calmest first', get: (s) => s.vol, dir: 'asc' },
  { key: 'liq', label: 'Most traded first', get: (s) => s.liquidity_rank, dir: 'asc' },
  { key: 'price', label: 'Price, highest first', get: (s) => s.price, dir: 'desc' },
  { key: 'ticker', label: 'Ticker, A to Z', get: (s) => bare(s.ticker), dir: 'asc' },
]

export function sortStocks(stocks: Stock[], key: SortKey): Stock[] {
  const s = SORTS.find((x) => x.key === key) ?? SORTS[0]
  return stocks
    .map((row, i) => ({ row, i }))
    .sort((a, b) => compareNullable(s.get(a.row), s.get(b.row), s.dir) || a.i - b.i)
    .map((x) => x.row)
}
