import { test } from 'node:test'
import assert from 'node:assert/strict'
import { calendar, forecastPayload } from '../src/utils/forecast.js'

test('all 12 months match the contract', () => {
  const names = 'Winter Winter Summer Summer Summer Monsoon Monsoon Monsoon Monsoon Post-Monsoon Post-Monsoon Winter'
  names.split(' ').forEach((season, i) => {
    const month = i + 1
    assert.deepEqual(calendar('2026-' + String(month).padStart(2, '0') + '-01'), { month, season })
  })
})

test('invalid dates and leap years', () => {
  assert.equal(calendar('2025-02-29'), null)
  assert.equal(calendar('2024-02-29').season, 'Winter')
  assert.equal(calendar(''), null)
})

test('reject invalid price and market arrivals', () => {
  for (const invalid of ['', '-1', 'NaN', 'Infinity']) {
    const base = { date: '2026-06-03', price: '20', arrivals: '45' }
    for (const key of ['price', 'arrivals']) {
      assert.throws(() => forecastPayload({ ...base, [key]: invalid }, {}, {}))
    }
  }
})
