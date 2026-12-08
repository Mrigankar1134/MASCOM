import { isoToT } from './dates'

export type Row = { t: number; [key: string]: number | null }
export type Range = 'all' | '10y' | '5y' | '3y' | '1y'

/** Column-oriented block → row-oriented chart data. Non-array and missing columns are skipped. */
export function toRows(dates: string[], cols: object): Row[] {
  const keys = Object.entries(cols as Record<string, unknown>)
    .filter(([k, v]) => k !== 'dates' && Array.isArray(v) && (v as unknown[]).length === dates.length)
    .map(([k]) => k)
  const src = cols as Record<string, (number | null)[]>
  return dates.map((d, i) => {
    const row: Row = { t: isoToT(d) }
    for (const k of keys) {
      const v = src[k][i]
      row[k] = typeof v === 'number' && Number.isFinite(v) ? v : null
    }
    return row
  })
}

/** Week-ending labels can run past the last real session (G4): cap them at `maxIso`. */
export function clampDates(dates: string[], maxIso: string): string[] {
  if (!maxIso) return dates
  return dates.map((d) => (d > maxIso ? maxIso : d))
}

export function sliceFrom<T extends { t: number }>(rows: T[], fromT: number): T[] {
  const i = rows.findIndex((r) => r.t >= fromT)
  return i <= 0 ? (i === 0 ? rows : []) : rows.slice(i)
}

/** Divides each key by its first non-null value in the range, so every line starts at 1. */
export function rebase(rows: Row[], keys: string[]): Row[] {
  const base: Record<string, number> = {}
  for (const k of keys) {
    const first = rows.find((r) => typeof r[k] === 'number' && r[k] !== 0)
    if (first) base[k] = first[k] as number
  }
  return rows.map((r) => {
    const out: Row = { ...r }
    for (const k of keys) {
      const v = r[k]
      out[k] = typeof v === 'number' && base[k] ? v / base[k] : null
    }
    return out
  })
}

const YEARS: Record<Exclude<Range, 'all'>, number> = { '10y': 10, '5y': 5, '3y': 3, '1y': 1 }

/** Epoch ms where a range starts, counted back from the last point. */
export function rangeStart(lastT: number, range: Range): number {
  if (range === 'all') return -Infinity
  const d = new Date(lastT)
  return Date.UTC(d.getUTCFullYear() - YEARS[range], d.getUTCMonth(), d.getUTCDate())
}

/** Last non-null value of a key, with its row. */
export function lastValue(rows: Row[], key: string): { t: number; v: number } | null {
  for (let i = rows.length - 1; i >= 0; i--) {
    const v = rows[i][key]
    if (typeof v === 'number') return { t: rows[i].t, v }
  }
  return null
}

/** Thins a series to at most `n` evenly spaced points, always keeping the last one. */
export function downsample<T>(values: T[], n: number): T[] {
  if (values.length <= n || n < 2) return values
  const out: T[] = []
  const step = (values.length - 1) / (n - 1)
  for (let i = 0; i < n; i++) out.push(values[Math.round(i * step)])
  return out
}
