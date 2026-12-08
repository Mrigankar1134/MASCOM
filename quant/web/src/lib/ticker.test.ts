import { describe, expect, it } from 'vitest'
import { bare, parseFlag, readFlag } from './ticker'

describe('bare', () => {
  it('strips the exchange suffix', () => {
    expect(bare('ADANIGREEN.NS')).toBe('ADANIGREEN')
    expect(bare('BAJAJ-AUTO.NS')).toBe('BAJAJ-AUTO')
    expect(bare('TCS')).toBe('TCS')
  })
})

describe('parseFlag', () => {
  it('reads "CLASS: text"', () => {
    expect(parseFlag('MATERIAL: Acquisition: something happened.')).toEqual({
      cls: 'MATERIAL', text: 'Acquisition: something happened.', raw: 'MATERIAL: Acquisition: something happened.',
    })
    expect(parseFlag('CATALYST_POS: Order win.').cls).toBe('CATALYST_POS')
    expect(parseFlag('EARNINGS: Results.').cls).toBe('EARNINGS')
  })

  it('reads the hard-veto format with a comma', () => {
    const f = parseFlag('HARD_VETO, review before holding: Resignation of statutory auditor.')
    expect(f.cls).toBe('HARD_VETO')
    expect(f.text).toBe('Resignation of statutory auditor.')
  })

  it('reads "Negative filing (flag only): …" as a negative catalyst', () => {
    const f = parseFlag('Negative filing (flag only): USFDA warning letter received.')
    expect(f.cls).toBe('CATALYST_NEG')
    expect(f.text).toBe('USFDA warning letter received.')
  })

  it('keeps notes the sheet appends', () => {
    const f = parseFlag('HARD_VETO, review before holding: SEBI order. 5% price band')
    expect(f.cls).toBe('HARD_VETO')
    expect(f.text).toBe('SEBI order. 5% price band')
  })

  it('leaves unknown text neutral', () => {
    const deal = 'Institutional sale overhang: 0.62% of market cap at a 3.1% discount (flag only)'
    expect(parseFlag(deal)).toEqual({ cls: null, text: deal, raw: deal })
    expect(parseFlag('5% price band').cls).toBeNull()
  })

  it('adds an ellipsis to a summary cut at 90 characters', () => {
    const cut = 'Amalgamation/Merger: Tech Mahindra Limited has informed the Exchange about Plan of Merger '
    expect(cut.length).toBe(90)
    expect(parseFlag(`MATERIAL: ${cut}`).text).toBe(`${cut.trimEnd()}…`)
    const whole = 'General Updates: Union Bank of India has informed the Exchange about Intimation of Strike.'
    expect(parseFlag(`MATERIAL: ${whole}`).text).toBe(whole)
  })

  it('handles empty input', () => {
    expect(parseFlag('')).toEqual({ cls: null, text: '', raw: '' })
    expect(parseFlag(null).cls).toBeNull()
    expect(readFlag('')).toBeNull()
    expect(readFlag('   ')).toBeNull()
    expect(readFlag('MATERIAL: x')?.cls).toBe('MATERIAL')
  })
})
