import { describe, expect, it } from 'vitest'
import { formatRange, formatSource, formatValue, initials } from '../lib/format'
import type { RangeUsed } from '../types'

const range = (over: Partial<RangeUsed>): RangeUsed => ({ low: null, high: null, text: null, unit: 'g/dL', sex: 'All', age_min: 18, age_max: 100, source_file: 'f.md', ...over })

describe('display helpers', () => {
  it('writes ranges the way a report does', () => {
    expect(formatRange(range({ low: 12.1, high: 15.1 }))).toBe('12.1–15.1 g/dL')
    expect(formatRange(range({ high: 200, unit: 'mg/dL' }))).toBe('≤ 200 mg/dL')
    expect(formatRange(range({ text: 'Negative', unit: null }))).toBe('Negative')
  })
  it('groups large numbers, keeps text, and says when the AI read a line', () => {
    expect(formatValue(120000)).toBe('120,000')
    expect(formatValue('Negative')).toBe('Negative')
    expect([formatValue(0.005), formatValue(1.015), formatValue(108.1)]).toEqual(['0.005', '1.015', '108.1'])
    expect(formatSource({ file: 'a.md', line: 0 })).toBe('a.md (read by AI)')
  })
  it('makes initials from any name', () => {
    expect([initials('Diana Prince'), initials('Fiona'), initials(null)]).toEqual(['DP', 'F', '?'])
  })
})
