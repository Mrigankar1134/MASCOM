import { describe, expect, it } from 'vitest'
import type { Stock } from '@/data/types'
import { bandRange, bandWords, decileOf, rankLabel, rankMap } from './lib'

const stock = (ticker: string, score_pct: number | null, z: number | null = null, tier: number | null = null): Stock => ({
  ticker, sector: 'Tech', price: 100, ret_1m: 0, ret_3m: 0, ret_1y: 0, vol: 0.2, liquidity_rank: 1, eligible: score_pct !== null, score_pct, tier, z,
})

describe('rank', () => {
  it('ranks by score, best first, and leaves unranked stocks out', () => {
    const ranks = rankMap([stock('A', 0.5), stock('B', 0.99), stock('C', null), stock('D', 0.75)])
    expect([...ranks]).toEqual([['B', 1], ['D', 2], ['A', 3]])
    expect(ranks.get('C')).toBeUndefined()
  })

  it('breaks a tie on the score with z', () => {
    const ranks = rankMap([stock('A', 0.9, 1.0), stock('B', 0.9, 2.0)])
    expect(ranks.get('B')).toBe(1)
    expect(ranks.get('A')).toBe(2)
  })

  it('says which tenth a stock is in, from the top or from the bottom', () => {
    expect(bandWords(10)).toBe('top 10%')
    expect(bandWords(8)).toBe('top 30%')
    expect(bandWords(6)).toBe('top 50%')
    expect(bandWords(5)).toBe('bottom 50%')
    expect(bandWords(1)).toBe('bottom 10%')
    expect(bandWords(null)).toBeNull()
  })

  it("uses the file's tier, and falls back to the rank when there is none", () => {
    expect(decileOf(9, 55, 100)).toBe(9)
    expect(decileOf(null, 1, 100)).toBe(10)
    expect(decileOf(null, 10, 100)).toBe(10)
    expect(decileOf(null, 11, 100)).toBe(9)
    expect(decileOf(null, 100, 100)).toBe(1)
    expect(decileOf(null, null, 100)).toBeNull()
  })

  it('writes the one rank column', () => {
    expect(rankLabel(3, 10)).toBe('#3 · top 10%')
    expect(rankLabel(97, 1)).toBe('#97 · bottom 10%')
    expect(rankLabel(null, null)).toBeNull()
    expect(bandRange(10)).toBe('Top 10%')
    expect(bandRange(9)).toBe('10–20%')
    expect(bandRange(1)).toBe('Bottom 10%')
  })
})
