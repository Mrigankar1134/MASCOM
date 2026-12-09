import { describe, expect, it } from 'vitest'
import { driverLabel, driverSentence, titleCase } from './drivers'

describe('driverLabel', () => {
  it('maps the four known groups by sign', () => {
    expect(driverLabel('momentum and trend (+)').text).toBe('Trend helps')
    expect(driverLabel('momentum and trend (−)').text).toBe('Trend hurts')
    expect(driverLabel('recent moves (reversal) (+)').text).toBe('Recent moves help')
    expect(driverLabel('recent moves (reversal) (−)').text).toBe('Recent moves hurt')
    expect(driverLabel('volatility and risk (+)').text).toBe('Risk profile helps')
    expect(driverLabel('volatility and risk (−)').text).toBe('Risk profile hurts')
    expect(driverLabel('liquidity and size (+)').text).toBe('Liquidity helps')
    expect(driverLabel('liquidity and size (−)').text).toBe('Liquidity hurts')
  })

  it('reads the ASCII minus as well as the true minus', () => {
    expect(driverLabel('volatility and risk (-)')).toEqual({ text: 'Risk profile hurts', group: 'volatility and risk', up: false })
  })

  it('title-cases any other group and adds helps / hurts', () => {
    expect(driverLabel("today's bar (+)").text).toBe("Today's Bar helps")
    expect(driverLabel('market backdrop (−)').text).toBe('Market Backdrop hurts')
  })

  it('keeps the group name and never invents a sign', () => {
    expect(driverLabel('momentum and trend')).toEqual({ text: 'Trend', group: 'momentum and trend', up: null })
    expect(driverLabel('earnings quality')).toEqual({ text: 'Earnings Quality', group: 'earnings quality', up: null })
  })

  it('describes the contribution, never the level', () => {
    for (const d of ['volatility and risk (+)', 'volatility and risk (−)', 'liquidity and size (+)']) {
      expect(driverLabel(d).text).not.toMatch(/high|low|strong|weak|volatile|calm/i)
    }
    expect(driverSentence(driverLabel('volatility and risk (+)'))).toContain('raised')
    expect(driverSentence(driverLabel('volatility and risk (−)'))).toContain('lowered')
  })
})

describe('titleCase', () => {
  it('capitalises each word and leaves the rest alone', () => {
    expect(titleCase("today's bar")).toBe("Today's Bar")
    expect(titleCase('buy/sell pressure')).toBe('Buy/Sell Pressure')
  })
})
