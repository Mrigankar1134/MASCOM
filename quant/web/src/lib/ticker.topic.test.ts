import { describe, expect, it } from 'vitest'
import { flagTopic, parseFlag } from './ticker'

describe('flagTopic', () => {
  it('names the filing in a few words', () => {
    expect(flagTopic(parseFlag('MATERIAL: Amalgamation/Merger: Tech Mahindra Limited has informed the Exchange'))).toBe('Merger filing')
    expect(flagTopic(parseFlag('MATERIAL: Acquisition: Incorporation of Aditya Birla Insulators'))).toBe('Acquisition filing')
    expect(flagTopic(parseFlag('MATERIAL: General Updates: Union Bank of India has informed the Exchange about Intimation of Strike.'))).toBe('Strike notice')
    expect(flagTopic(parseFlag('HARD_VETO, review before holding: something'))).toBe('Veto filing')
    expect(flagTopic(parseFlag('5% price band'))).toBe('Price band')
    expect(flagTopic(null)).toBe('')
  })
})
