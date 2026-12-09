import { describe, expect, it } from 'vitest'
import { tally, timingTag } from './lib'

describe('timingTag', () => {
  it('names the default: place at the open', () => {
    const t = timingTag({ advice: 'Place at the open, limit ₹1,206.87-1,214.13; the tracker re-checks from 09:46', at: null, source: 'default' })
    expect(t).toMatchObject({ tag: 'At the open', tracker: false, time: null })
    expect(t!.full).toBe('Place at the open, limit ₹1,206.87–1,214.13; the tracker re-checks from 09:46')
  })

  it("names the tracker's revisions and carries their time", () => {
    expect(timingTag({ advice: 'stretched >1.5 ATR above VWAP: wait for the afternoon (13:46-14:46)', at: '2026-12-09 10:16', source: 'intraday tracker' }))
      .toMatchObject({ tag: 'Wait for the afternoon', tracker: true, time: '10:16' })
    expect(timingTag({ advice: 'gap-up: capped limit at prev close + 0.5 ATR (fills only if the gap fades)', at: '2026-12-09 09:46', source: 'intraday tracker' }))
      .toMatchObject({ tag: 'Gap-up: limit capped', tracker: true, time: '09:46' })
  })

  it('falls back to the first clause of wording it has not seen, kept short', () => {
    expect(timingTag({ advice: 'hold off: results due after the close', at: null, source: 'default' })!.tag).toBe('Hold off')
    const long = timingTag({ advice: 'an unusually long first clause with no punctuation at all in it', at: null, source: 'default' })!
    expect(long.tag.length).toBeLessThanOrEqual(28)
    expect(long.tag.endsWith('…')).toBe(true)
  })

  it('is null when the sheet gives no advice', () => {
    expect(timingTag(undefined)).toBeNull()
    expect(timingTag(null)).toBeNull()
    expect(timingTag({ advice: '  ', at: null, source: 'default' })).toBeNull()
  })
})

describe('tally', () => {
  it('counts passes and reports the worst tone', () => {
    expect(tally([{ tone: 'pos' }, { tone: 'pos' }])).toEqual({ pass: 2, total: 2, tone: 'pos' })
    expect(tally([{ tone: 'pos' }, { tone: 'neutral' }])).toEqual({ pass: 1, total: 2, tone: 'pos' })
    expect(tally([{ tone: 'pos' }, { tone: 'warn' }, { tone: 'neg' }])).toEqual({ pass: 1, total: 3, tone: 'neg' })
    expect(tally([])).toEqual({ pass: 0, total: 0, tone: 'neutral' })
  })
})
