import { describe, expect, it } from 'vitest'
import type { Filing, News } from '@/data/types'
import { groupFilings, isActionableClass, toFeed } from './lib'

const f = (ticker: string, time: string, extra: Partial<Filing> = {}): Filing => ({
  time, ticker, class: 'MATERIAL', summary: `General Updates: ${ticker} at ${time}`, link: '-', ...extra,
})

describe('groupFilings', () => {
  it('shows one row per disclosure and folds the repeats under it', () => {
    const rows = [
      f('ZYDUSLIFE', '2026-12-09 09:46:39', { group: 0, primary: true, related: 0 }),
      f('ADANIENT', '2026-12-08 20:10:00', { group: 5, primary: true, related: 3 }),
      f('ADANIENT', '2026-12-08 20:09:00', { group: 5, primary: false, related: 3 }),
      f('UPL', '2026-12-08 19:00:00', { group: 11, primary: true, related: 1 }),
      f('ADANIENT', '2026-12-08 18:00:00', { group: 5, primary: false, related: 3 }),
      f('UPL', '2026-12-08 17:00:00', { group: 11, primary: false, related: 1 }),
      f('ADANIENT', '2026-12-08 16:00:00', { group: 5, primary: false, related: 3 }),
    ]
    const groups = groupFilings(rows)
    expect(groups.map((g) => g.primary.ticker)).toEqual(['ZYDUSLIFE', 'ADANIENT', 'UPL'])
    expect(groups.map((g) => g.related.length)).toEqual([0, 3, 1])
    expect(groups.every((g) => g.primary.primary === true)).toBe(true)
    expect(groups[1].related.map((r) => r.time)).toEqual(['2026-12-08 20:09:00', '2026-12-08 18:00:00', '2026-12-08 16:00:00'])
  })

  it('lets the marked row lead even when it is not the first of its group', () => {
    const groups = groupFilings([
      f('LT', '2026-12-08 12:00:00', { group: 18, primary: false }),
      f('LT', '2026-12-08 11:00:00', { group: 18, primary: true }),
    ])
    expect(groups).toHaveLength(1)
    expect(groups[0].primary.time).toBe('2026-12-08 11:00:00')
    expect(groups[0].related.map((r) => r.time)).toEqual(['2026-12-08 12:00:00'])
  })

  it('never drops a disclosure whose primary row is missing', () => {
    const groups = groupFilings([
      f('SAIL', '2026-12-01 10:00:00', { group: 40, primary: false }),
      f('SAIL', '2026-12-01 09:00:00', { group: 40, primary: false }),
    ])
    expect(groups).toHaveLength(1)
    expect(groups[0].primary.time).toBe('2026-12-01 10:00:00')
    expect(groups[0].related).toHaveLength(1)
  })

  it('reads a file without groups exactly as before: every row stands alone', () => {
    const rows = [f('A', '2026-12-09 10:00:00'), f('A', '2026-12-09 09:00:00'), f('B', '2026-12-08 09:00:00')]
    const groups = groupFilings(rows)
    expect(groups).toHaveLength(3)
    expect(groups.every((g) => g.related.length === 0)).toBe(true)
  })
})

describe('toFeed', () => {
  const news: News = {
    generated_at: '2026-12-09 13:55:47+05:30',
    monthly: [],
    recent: [
      f('TECHM.NS', '2026-12-09 10:00:00', { group: 1, primary: true }),
      f('TECHM.NS', '2026-12-09 09:59:00', { group: 1, primary: false, summary: 'Amalgamation/Merger: the scheme document' }),
      f('RELIANCE', '2026-12-09 09:00:00', { class: 'HARD_VETO', group: 2, primary: true }),
      f('LT', '2026-12-08 09:00:00', { class: 'CATALYST_POS', group: 3, primary: true }),
      f('VBL', '2026-12-08 08:00:00', { class: 'EARNINGS', group: 4, primary: true }),
    ],
  }

  it('marks plan stocks, hard vetoes and catalysts as actionable', () => {
    const items = toFeed(news, new Set(['TECHM']))
    expect(items.map((i) => [i.ticker, i.inPlan, i.actionable])).toEqual([
      ['TECHM', true, true],
      ['RELIANCE', false, true],
      ['LT', false, true],
      ['VBL', false, false],
    ])
    expect(isActionableClass('CATALYST_NEG')).toBe(true)
    expect(isActionableClass('MATERIAL')).toBe(false)
  })

  it('carries the related rows and lets the search reach them', () => {
    const [techm] = toFeed(news, null)
    expect(techm.related).toHaveLength(1)
    expect(techm.related[0]).toMatchObject({ subject: 'Amalgamation/Merger', body: 'the scheme document' })
    expect(techm.haystack).toContain('scheme document')
    expect(techm.inPlan).toBe(false)
    expect(techm.actionable).toBe(false)
  })
})
