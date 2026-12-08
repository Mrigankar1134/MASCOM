export type SortValue = string | number | boolean | null | undefined

/** Compares two values in the given direction; null / undefined / NaN always sort last. */
export function compareNullable(a: SortValue, b: SortValue, dir: 'asc' | 'desc' = 'asc'): number {
  const an = a === null || a === undefined || (typeof a === 'number' && Number.isNaN(a))
  const bn = b === null || b === undefined || (typeof b === 'number' && Number.isNaN(b))
  if (an && bn) return 0
  if (an) return 1
  if (bn) return -1
  let c: number
  if (typeof a === 'number' && typeof b === 'number') c = a - b
  else if (typeof a === 'boolean' && typeof b === 'boolean') c = Number(a) - Number(b)
  else c = String(a).localeCompare(String(b), 'en', { numeric: true, sensitivity: 'base' })
  return dir === 'asc' ? c : -c
}

/** Stable sort by an accessor; nulls last in both directions. */
export function sortBy<T>(rows: readonly T[], get: (row: T) => SortValue, dir: 'asc' | 'desc' = 'asc'): T[] {
  return rows
    .map((row, i) => ({ row, i }))
    .sort((x, y) => compareNullable(get(x.row), get(y.row), dir) || x.i - y.i)
    .map((x) => x.row)
}
