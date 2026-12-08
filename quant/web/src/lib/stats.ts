export function sum(values: readonly (number | null | undefined)[]): number {
  let s = 0
  for (const v of values) if (typeof v === 'number' && Number.isFinite(v)) s += v
  return s
}

export function max(values: readonly (number | null | undefined)[]): number | null {
  let m: number | null = null
  for (const v of values) if (typeof v === 'number' && Number.isFinite(v) && (m === null || v > m)) m = v
  return m
}

export function min(values: readonly (number | null | undefined)[]): number | null {
  let m: number | null = null
  for (const v of values) if (typeof v === 'number' && Number.isFinite(v) && (m === null || v < m)) m = v
  return m
}

export function groupBy<T, K extends string | number>(rows: readonly T[], key: (row: T) => K): Map<K, T[]> {
  const out = new Map<K, T[]>()
  for (const r of rows) {
    const k = key(r)
    const g = out.get(k)
    if (g) g.push(r)
    else out.set(k, [r])
  }
  return out
}

export function countBy<T, K extends string | number>(rows: readonly T[], key: (row: T) => K): Map<K, number> {
  const out = new Map<K, number>()
  for (const r of rows) {
    const k = key(r)
    out.set(k, (out.get(k) ?? 0) + 1)
  }
  return out
}
