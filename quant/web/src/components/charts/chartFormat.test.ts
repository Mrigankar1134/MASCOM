import { describe, expect, it } from 'vitest'
import { fmtAxisDate, fmtAxisPct, logTicks, niceTicks, timeTicks } from './chartFormat'
import { layoutLabels } from './layoutLabels'

describe('niceTicks', () => {
  it('snaps a tiny negative bound to zero', () => {
    expect(niceTicks(-0.00035, 0.375)).toEqual([0, 0.1, 0.2, 0.3, 0.4])
  })
  it('keeps real negative ranges', () => {
    expect(niceTicks(-0.22, 0.38)).toEqual([-0.4, -0.2, 0, 0.2, 0.4])
  })
  it('lands exactly on a pinned domain', () => {
    expect(niceTicks(0, 0.5, 5, true)).toEqual([0, 0.1, 0.2, 0.3, 0.4, 0.5])
    expect(niceTicks(-0.4, 0, 5, true)).toEqual([-0.4, -0.3, -0.2, -0.1, 0])
  })
  it('handles counts', () => {
    expect(niceTicks(0, 440)).toEqual([0, 100, 200, 300, 400, 500])
  })
})

describe('log and time ticks', () => {
  it('uses the 1-2-5 ladder inside the domain', () => {
    expect(logTicks(0.9, 18.7)).toEqual([1, 2, 5, 10])
    expect(logTicks(0.9, 21)).toEqual([1, 2, 5, 10, 20])
  })
  it('falls back to a finer ladder on narrow ranges', () => {
    expect(logTicks(0.93, 1.12)).toEqual([1, 1.1])
  })
  it('puts ticks on year starts for long ranges', () => {
    const t = timeTicks(Date.UTC(2013, 1, 15), Date.UTC(2026, 11, 8), 8)
    expect(t.map((v) => new Date(v).getUTCFullYear())).toEqual([2014, 2016, 2018, 2020, 2022, 2024, 2026])
    expect(fmtAxisDate(t[0], Date.UTC(2026, 11, 8) - Date.UTC(2013, 1, 15))).toBe('2014')
  })
  it('puts ticks on month starts for short ranges', () => {
    const t0 = Date.UTC(2025, 11, 3)
    const t1 = Date.UTC(2026, 11, 8)
    const t = timeTicks(t0, t1, 6)
    expect(fmtAxisDate(t[0], t1 - t0)).toBe("Jan '26")
    expect(t.length).toBeLessThanOrEqual(6)
  })
  it('formats axis percentages', () => {
    expect(fmtAxisPct(0.2)).toBe('20%')
    expect(fmtAxisPct(-0.05)).toBe('−5%')
    expect(fmtAxisPct(0.125)).toBe('12.5%')
    expect(fmtAxisPct(0)).toBe('0%')
  })
})

describe('layoutLabels', () => {
  it('leaves separated labels alone', () => {
    const out = layoutLabels([{ key: 'a', y: 10 }, { key: 'b', y: 60 }], 14, 0, 100)
    expect(out.map((o) => o.labelY)).toEqual([10, 60])
  })
  it('spreads colliding labels around their mean, keeping order and the gap', () => {
    const out = layoutLabels([{ key: 'a', y: 50 }, { key: 'b', y: 53 }, { key: 'c', y: 55 }], 14, 0, 200)
    expect(out.map((o) => o.key)).toEqual(['a', 'b', 'c'])
    expect(out[1].labelY - out[0].labelY).toBeCloseTo(14)
    expect(out[2].labelY - out[1].labelY).toBeCloseTo(14)
    expect((out[0].labelY + out[2].labelY) / 2).toBeCloseTo((50 + 53 + 55) / 3)
  })
  it('stays inside the bounds', () => {
    const out = layoutLabels([{ key: 'a', y: 98 }, { key: 'b', y: 99 }], 14, 0, 100)
    expect(out[1].labelY).toBeLessThanOrEqual(100)
    expect(out[0].labelY).toBeCloseTo(86)
  })
})
