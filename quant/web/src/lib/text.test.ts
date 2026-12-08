import { describe, expect, it } from 'vitest'
import { splitSummary, tidy } from './text'

describe('tidy', () => {
  it('uses a true minus, an en dash in ranges and a multiplication sign', () => {
    expect(tidy('Max drawdown -37.1% vs -39.6%')).toBe('Max drawdown −37.1% vs −39.6%')
    expect(tidy('Deflated Sharpe (46-200 trials)')).toBe('Deflated Sharpe (46–200 trials)')
    expect(tidy('turnover 2.4x vs 5.8x')).toBe('turnover 2.4× vs 5.8×')
    expect(tidy('VWAP x volume')).toBe('VWAP × volume')
    expect(tidy('No drift (t -0.5)')).toBe('No drift (t −0.5)')
  })
  it('leaves hyphenated words alone', () => {
    expect(tidy('Size-neutral, tax-aware')).toBe('Size-neutral, tax-aware')
  })
  it('spells the class constant as words', () => {
    expect(tidy('HARD_VETO filings (37 since 2023)')).toBe('Hard-veto filings (37 since 2023)')
  })
})

describe('splitSummary', () => {
  it('splits a leading subject', () => {
    expect(splitSummary('Acquisition: Intimation regarding incorporation.')).toEqual({
      subject: 'Acquisition', body: 'Intimation regarding incorporation.',
    })
  })
  it('splits a trailing |SUBJECT: marker and drops the XBRL suffix', () => {
    expect(splitSummary('ACME has informed the Exchange regarding a sale |SUBJECT: Update-Sale or disposal-XBRL')).toEqual({
      subject: 'Update-Sale or disposal', body: 'ACME has informed the Exchange regarding a sale',
    })
  })
  it('keeps plain text and marks a cut summary', () => {
    expect(splitSummary('plain text.')).toEqual({ subject: null, body: 'plain text.' })
    const long = `${'word '.repeat(48)}`.slice(0, 239) + 'x' // 240 characters, no full stop: cut by the producer
    expect(splitSummary(long).body.endsWith('…')).toBe(true)
  })
})
