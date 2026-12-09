// Derivations shared by the Performance sections. Everything here is computed from performance.json;
// nothing is assumed about which strategies an export contains (a --fast export omits two of them).
import { isoToT, tToIso } from '@/lib/dates'
import { fmtNum } from '@/lib/format'
import { rangeStart, rebase, sliceFrom, type Row } from '@/lib/series'
import { STRATEGY_META, STRATEGY_ORDER } from '@/data/constants'
import type { Performance, PerformanceView, StrategyKey, StrategySummary } from '@/data/types'

export type PerfRange = 'all' | '10y' | '5y' | '3y' | 'etf'

/**
 * Which universe a view was measured on. `pit`: NSE's point-in-time universe, delisted companies
 * included (the honest one). `legacy`: today's stock list, flattered by survivorship.
 */
export type Basis = 'pit' | 'legacy'

/** The point-in-time view when the export carries one; otherwise only the legacy view exists. */
export function hasPit(perf: Performance): perf is Performance & { pit: PerformanceView } {
  return !!perf.pit && perf.pit.summary.length > 0 && perf.pit.growth.dates.length > 0
}

/** The view to open first: point-in-time whenever it is there. */
export function defaultBasis(perf: Performance): Basis {
  return hasPit(perf) ? 'pit' : 'legacy'
}

export function viewOf(perf: Performance, basis: Basis): PerformanceView {
  return basis === 'pit' && hasPit(perf) ? perf.pit : perf
}

/** Ranges shorter than the data: a "10Y" button over eight years of data would only repeat "All". */
export function rangesFor(firstT: number, lastT: number, etfStartT: number): PerfRange[] {
  const out: PerfRange[] = ['all']
  for (const r of ['10y', '5y', '3y'] as const) if (rangeStart(lastT, r) > firstT) out.push(r)
  if (Number.isFinite(etfStartT) && etfStartT > firstT && etfStartT < lastT) out.push('etf')
  return out
}

/** "₹14.54": growth-of-₹1 values, two decimals. */
export const rupee = (v: number | null | undefined): string => `₹${fmtNum(v, 2)}`

/** NIFTYBEES is the one real fund among the full-period rows; every other row uses today's stock list. */
export const isRealFund = (k: string): boolean => k === 'niftybees'

/** Strategies that are in the summary and have a known colour, in the fixed legend order. */
export function summaryKeys(perf: PerformanceView): StrategyKey[] {
  const inSummary = new Set(perf.summary.map((s) => s.key))
  return STRATEGY_ORDER.filter((k) => inSummary.has(k) && STRATEGY_META[k] !== undefined)
}

/** Of those, the ones a series block can actually draw (column present and as long as the dates). */
export function seriesKeys(perf: PerformanceView, block: { dates: string[] } & Partial<Record<StrategyKey, number[]>>): StrategyKey[] {
  return summaryKeys(perf).filter((k) => {
    const col = block[k]
    return Array.isArray(col) && col.length > 0 && col.length === block.dates.length
  })
}

export function summaryOf(perf: PerformanceView, k: StrategyKey): StrategySummary | undefined {
  return perf.summary.find((s) => s.key === k)
}

/** Epoch ms where a range starts; null when the range is not available in this export. */
export function startOfRange(range: PerfRange, lastT: number, etfStart: string): number | null {
  if (range === 'etf') {
    const t = isoToT(etfStart)
    return Number.isFinite(t) ? t : null
  }
  return rangeStart(lastT, range)
}

/**
 * Rows for a range. "All" is left as exported: it is already based at ₹1 on the first day of the
 * backtest (the first weekly close is not exactly 1). Shorter ranges are rebased to ₹1 at their start.
 */
export function growthForRange(all: Row[], range: PerfRange, keys: string[], etfStart: string): Row[] {
  if (range === 'all' || all.length === 0) return all
  const start = startOfRange(range, all[all.length - 1].t, etfStart)
  if (start === null) return all
  return rebase(sliceFrom(all, start), keys)
}

/** The last row of each calendar year in the rows (the final one may be a part year). */
export function yearEndRows(rows: Row[]): Row[] {
  const byYear = new Map<number, Row>()
  for (const r of rows) byYear.set(new Date(r.t).getUTCFullYear(), r)
  return [...byYear.values()]
}

/** The last row of each calendar quarter. */
export function quarterEndRows(rows: Row[]): Row[] {
  const byQuarter = new Map<string, Row>()
  for (const r of rows) {
    const d = new Date(r.t)
    byQuarter.set(`${d.getUTCFullYear()}-${Math.floor(d.getUTCMonth() / 3)}`, r)
  }
  return [...byQuarter.values()]
}

/** The lowest value of a key, with its date. */
export function minPoint(rows: Row[], key: string): { t: number; v: number } | null {
  let best: { t: number; v: number } | null = null
  for (const r of rows) {
    const v = r[key]
    if (typeof v === 'number' && (best === null || v < best.v)) best = { t: r.t, v }
  }
  return best
}

/** "a", "a and b", "a, b and c". */
export function listAnd(parts: string[]): string {
  if (parts.length <= 1) return parts.join('')
  return `${parts.slice(0, -1).join(', ')} and ${parts[parts.length - 1]}`
}

export const isoOf = (t: number): string => tToIso(t)
