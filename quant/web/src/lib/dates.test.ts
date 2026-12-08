import { describe, expect, it } from 'vitest'
import {
  ageHours, dayKeyIST, fmtAge, fmtDate, fmtDateLong, fmtDateShort, fmtMonth, fmtStampIST, fmtTimeIST,
  isoToT, labelDay, nowIST, parseStamp, tToIso,
} from './dates'

const STAMP = '2026-12-09 02:28:38+05:30'

describe('parseStamp', () => {
  it('parses the producer stamp with a space and an offset', () => {
    expect(parseStamp(STAMP).toISOString()).toBe('2026-12-08T20:58:38.000Z')
  })
  it('treats naive stamps as IST wall-clock', () => {
    expect(parseStamp('2026-12-08 20:09:50').toISOString()).toBe('2026-12-08T14:39:50.000Z')
  })
  it('accepts T separators, Z and date-only strings', () => {
    expect(parseStamp('2026-12-08T20:58:38Z').toISOString()).toBe('2026-12-08T20:58:38.000Z')
    expect(parseStamp('2026-12-08').toISOString()).toBe('2026-12-07T18:30:00.000Z')
  })
  it('returns an invalid date for junk', () => {
    expect(Number.isNaN(parseStamp('yesterday').getTime())).toBe(true)
    expect(Number.isNaN(parseStamp(null).getTime())).toBe(true)
  })
})

describe('formatting', () => {
  it('formats stamps in IST regardless of the machine time zone', () => {
    expect(fmtStampIST(STAMP)).toBe('9 Dec 2026, 02:28 IST')
    expect(fmtTimeIST('2026-12-08 20:09:50')).toBe('20:09')
    expect(fmtStampIST('nope')).toBe('—')
  })
  it('formats ISO dates without time-zone drift', () => {
    expect(fmtDate('2026-12-08')).toBe('8 Dec 2026')
    expect(fmtDateShort('2026-12-08')).toBe('8 Dec')
    expect(fmtDateLong('2020-03-13')).toBe('Fri 13 Mar 2020')
    expect(fmtMonth('2023-01')).toBe('Jan 2023')
    expect(fmtDate(null)).toBe('—')
  })
})

describe('age and day labels', () => {
  const now = parseStamp('2026-12-09 05:28:38+05:30')
  it('computes age in hours', () => {
    expect(ageHours(STAMP, now)).toBeCloseTo(3, 5)
    expect(fmtAge(STAMP, now)).toBe('3 h ago')
    expect(fmtAge(STAMP, parseStamp('2026-12-11 03:00:00+05:30'))).toBe('2 days ago')
    expect(fmtAge(STAMP, parseStamp('2026-12-09 02:40:38+05:30'))).toBe('12 min ago')
  })
  it('groups by IST day and labels relative days', () => {
    expect(dayKeyIST('2026-12-08 20:09:50')).toBe('2026-12-08')
    expect(dayKeyIST('2026-12-08T20:58:38Z')).toBe('2026-12-09')
    expect(labelDay('2026-12-09', now)).toBe('Today')
    expect(labelDay('2026-12-08', now)).toBe('Yesterday')
    expect(labelDay('2026-12-06', now)).toBe('6 Dec')
    expect(labelDay('2025-12-06', now)).toBe('6 Dec 2025')
  })
  it('reads the IST clock', () => {
    expect(nowIST(parseStamp('2026-12-09 09:15:00+05:30'))).toEqual({ h: 9, m: 15 })
  })
  it('round-trips chart x values', () => {
    expect(tToIso(isoToT('2026-12-08'))).toBe('2026-12-08')
  })
})
