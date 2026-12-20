import test from 'node:test'
import assert from 'node:assert/strict'
import { references, harvestPayload, recovery, destinations } from '../src/utils/harvest.js'

const crop = { crop_id: 'C001', shelf_life_days: 7 }
const form = { quantity: '10000.1234', date: '2026-10-05', shelf: '0', district: 'Kolar', latitude: '13.1367', longitude: '78.1292' }

test('uses automatic history and permits expired produce', () => {
  assert.deepEqual(harvestPayload(form, crop), {
    crop_id: 'C001', harvest_kg: 10000.1234, harvest_date: form.date, remaining_shelf_life_days: 0,
    farm: { district: 'Kolar', latitude: 13.1367, longitude: 78.1292 },
  })
})

test('invalid quantities, dates, locations and life fail before submission', () => {
  for (const change of [{ quantity: '0' }, { quantity: '1.00001' }, { quantity: 'NaN' }, { shelf: 8 },
    { latitude: 91 }, { longitude: '' }, { date: '2026-02-30' }, { district: '' }]) {
    assert.throws(() => harvestPayload({ ...form, ...change }, crop))
  }
})

test('zero surplus has no recovery rate', () => {
  assert.equal(recovery({ initial_surplus_kg: 0, recovery_percentage: 0 }), 'Not applicable')
  assert.equal(recovery({ initial_surplus_kg: 1, recovery_percentage: 100 }), '100%')
})

test('join shipments by ID, keeping unused eligible destinations', () => {
  const shipment = { market_id: 'M002', allocated_kg: 5 }
  const rows = destinations({ ranked_markets: [{ market_id: 'M001' }, { market_id: 'M002' }],
    greedy: { allocations: [shipment, { market_id: 'M001', allocated_kg: 0 }] } })
  assert.equal(rows[0].shipment, undefined)
  assert.equal(rows[1].shipment, shipment)
})

test('district reference points stay canonical and reject unsupported districts', () => {
  assert.deepEqual(references, {
    Kolar: [13.13,78.12], Bengaluru: [12.97889,77.59167], Mysuru: [12.30861,76.65306],
    Tumakuru: [13.34,77.1], Chikkaballapur: [13.435455,77.731476],
  })
  for (const [district,[latitude,longitude]] of Object.entries(references)) {
    const farm = { district,latitude,longitude }
    assert.deepEqual(harvestPayload({...form,...farm},crop).farm, farm)
  }
  assert.throws(() => harvestPayload({...form,district:'ಕೋಲಾರ'},crop))
})
