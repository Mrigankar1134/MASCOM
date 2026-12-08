import { describe, expect, it } from 'vitest'
import {
  fmtBand, fmtBps, fmtINR, fmtInt, fmtNum, fmtOrdinal, fmtPct, fmtPts, fmtSignedInt, fmtSignedNum, fmtT, fmtX,
} from './format'

describe('fmtINR', () => {
  it('uses Indian digit grouping', () => {
    expect(fmtINR(500000)).toBe('₹5,00,000')
    expect(fmtINR(1210.5, { digits: 2 })).toBe('₹1,210.50')
    expect(fmtINR(12345678)).toBe('₹1,23,45,678')
    expect(fmtINR(917.4)).toBe('₹917')
    expect(fmtINR(0)).toBe('₹0')
    expect(fmtINR(999)).toBe('₹999')
    expect(fmtINR(1000)).toBe('₹1,000')
  })
  it('compacts to lakh and crore', () => {
    expect(fmtINR(500000, { compact: true })).toBe('₹5.00 L')
    expect(fmtINR(12500000, { compact: true })).toBe('₹1.25 Cr')
    expect(fmtINR(99999, { compact: true })).toBe('₹99,999')
  })
  it('uses a true minus sign and handles nulls', () => {
    expect(fmtINR(-41512)).toBe('−₹41,512')
    expect(fmtINR(-0.2)).toBe('₹0')
    expect(fmtINR(null)).toBe('—')
    expect(fmtINR(undefined)).toBe('—')
    expect(fmtINR(NaN)).toBe('—')
  })
})

describe('fmtPct / fmtPts', () => {
  it('formats signed percentages', () => {
    expect(fmtPct(-0.370749, { signed: true })).toBe('−37.1%')
    expect(fmtPct(0.2137, { signed: true })).toBe('+21.4%')
    expect(fmtPct(0.2137)).toBe('21.4%')
    expect(fmtPct(0.772487, { digits: 0 })).toBe('77%')
    expect(fmtPct(0, { digits: 2 })).toBe('0.00%')
    expect(fmtPct(-0.0001, { signed: true })).toBe('0.0%')
    expect(fmtPct(null)).toBe('—')
  })
  it('formats percentage-point differences', () => {
    expect(fmtPts(-0.02)).toBe('−2.0 pts')
    expect(fmtPts(0.0855)).toBe('+8.6 pts')
    expect(fmtPts(null)).toBe('—')
  })
})

describe('integers and numbers', () => {
  it('groups integers the Indian way', () => {
    expect(fmtInt(102700)).toBe('1,02,700')
    expect(fmtInt(10134)).toBe('10,134')
    expect(fmtInt(-1234567)).toBe('−12,34,567')
    expect(fmtInt(null)).toBe('—')
  })
  it('formats plain and signed numbers', () => {
    expect(fmtNum(1.088681)).toBe('1.09')
    expect(fmtNum(-0.5143, 2)).toBe('−0.51')
    expect(fmtSignedNum(2.3312)).toBe('+2.33')
    expect(fmtSignedNum(-0.41)).toBe('−0.41')
    expect(fmtSignedInt(39)).toBe('+39')
    expect(fmtSignedInt(-12)).toBe('−12')
    expect(fmtSignedInt(0)).toBe('0')
  })
  it('formats t-stats, multiples, bps, ordinals and bands', () => {
    expect(fmtT(5.357)).toBe('t 5.4')
    expect(fmtT(-0.5)).toBe('t −0.5')
    expect(fmtX(1.768)).toBe('1.8×')
    expect(fmtX(null)).toBe('—')
    expect(fmtBps(0.0018)).toBe('18 bps')
    expect(fmtOrdinal(77)).toBe('77th')
    expect(fmtOrdinal(1)).toBe('1st')
    expect(fmtOrdinal(12)).toBe('12th')
    expect(fmtOrdinal(23)).toBe('23rd')
    expect(fmtBand(974.7669, 980.6331)).toBe('₹974.8–980.6')
    expect(fmtBand(20189.25, 20310.75)).toBe('₹20,189.3–20,310.8')
  })
})
