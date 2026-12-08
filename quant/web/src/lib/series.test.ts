import { describe, expect, it } from 'vitest'
import { isoToT } from './dates'
import { clampDates, downsample, lastValue, rangeStart, rebase, sliceFrom, toRows } from './series'
import { compareNullable, sortBy } from './sort'

describe('clampDates', () => {
  it('caps week-ending labels at the last real session', () => {
    const out = clampDates(['2026-11-27', '2026-12-04', '2026-12-11'], '2026-12-08')
    expect(out.at(-1)).toBe('2026-12-08')
    expect(out[1]).toBe('2026-12-04')
  })
})

describe('toRows', () => {
  it('builds rows and skips non-series keys', () => {
    const rows = toRows(['2026-12-04', '2026-12-08'], {
      dates: ['2026-12-04', '2026-12-08'], plan: [1, 2], niftybees: [3, null], start: '2022-09-01', labels: {},
    })
    expect(rows).toEqual([
      { t: isoToT('2026-12-04'), plan: 1, niftybees: 3 },
      { t: isoToT('2026-12-08'), plan: 2, niftybees: null },
    ])
  })
})

describe('sliceFrom / rebase / rangeStart', () => {
  const rows = toRows(['2024-12-06', '2025-12-05', '2026-12-08'], { plan: [2, 4, 5], ew100: [null, 10, 15] })
  it('slices from a start and rebases to 1', () => {
    const from = rangeStart(rows.at(-1)!.t, '1y')
    const cut = sliceFrom(rows, from)
    expect(cut).toHaveLength(1)
    const three = sliceFrom(rows, rangeStart(rows.at(-1)!.t, '3y'))
    expect(three).toHaveLength(3)
    const rb = rebase(three, ['plan', 'ew100'])
    expect(rb[0].plan).toBe(1)
    expect(rb[2].plan).toBe(2.5)
    expect(rb[0].ew100).toBeNull()
    expect(rb[1].ew100).toBe(1)
    expect(rb[2].ew100).toBe(1.5)
  })
  it('returns everything for "all"', () => {
    expect(sliceFrom(rows, rangeStart(rows.at(-1)!.t, 'all'))).toHaveLength(3)
  })
  it('finds the last value and downsamples keeping the end', () => {
    expect(lastValue(rows, 'ew100')).toEqual({ t: isoToT('2026-12-08'), v: 15 })
    const ds = downsample([0, 1, 2, 3, 4, 5, 6, 7, 8, 9], 4)
    expect(ds).toHaveLength(4)
    expect(ds[0]).toBe(0)
    expect(ds.at(-1)).toBe(9)
  })
})

describe('sorting', () => {
  it('puts nulls last in both directions', () => {
    expect(sortBy([3, null, 1, 2], (v) => v, 'asc')).toEqual([1, 2, 3, null])
    expect(sortBy([3, null, 1, 2], (v) => v, 'desc')).toEqual([3, 2, 1, null])
    expect(compareNullable(null, 1, 'desc')).toBe(1)
  })
  it('is stable', () => {
    const rows = [{ k: 1, n: 'a' }, { k: 1, n: 'b' }, { k: 0, n: 'c' }]
    expect(sortBy(rows, (r) => r.k, 'desc').map((r) => r.n)).toEqual(['a', 'b', 'c'])
  })
})
