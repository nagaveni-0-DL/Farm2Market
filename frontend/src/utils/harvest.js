import { calendar } from './forecast.js'

// District reference points and sources are documented in docs/dashboard.md.
export const references = {
  Kolar: [13.13, 78.12], Bengaluru: [12.97889, 77.59167], Mysuru: [12.30861, 76.65306],
  Tumakuru: [13.34, 77.1], Chikkaballapur: [13.435455, 77.731476],
}

export const storageKey = 'farm2market.harvest'

export function savedPlan() {
  try { return JSON.parse(sessionStorage.getItem(storageKey)) || {} }
  catch { return {} }
}

export function harvestPayload(form, crop) {
  if (!crop || !calendar(form.date) || !Object.hasOwn(references, form.district)) throw new Error('Choose a crop, district and valid date.')
  function number(key, min, max) {
    const value = form[key]
    if (!String(value ?? '').trim() || !Number.isFinite(+value) || +value < min || +value > max) {
      throw new Error(key === 'quantity' ? 'Enter a positive weight in kg.' :
        key === 'shelf' ? 'Enter days from zero to the suggested number.' : 'Check the latitude and longitude ranges.')
    }
    return +value
  }
  const quantity = number('quantity', 0.0001, Number.MAX_SAFE_INTEGER / 10000)
  if (quantity !== Number(quantity.toFixed(4))) throw new Error('Use up to four decimal places for kilograms.')
  return {
    crop_id: crop.crop_id, harvest_kg: quantity, harvest_date: form.date,
    remaining_shelf_life_days: number('shelf', 0, crop.shelf_life_days),
    farm: { district: form.district, latitude: number('latitude', -90, 90), longitude: number('longitude', -180, 180) },
  }
}

export function destinations(data, buyers = false) {
  const id = buyers ? 'buyer_id' : 'market_id'
  const ranked = buyers ? data.surplus.ranked_buyers : data.ranked_markets
  const shipments = buyers ? data.surplus.allocations : data.greedy.allocations
  const byId = new Map(shipments.filter(row => row.allocated_kg > 0).map(row => [row[id], row]))
  return ranked.map(row => ({
    ...row, shipment: byId.get(row[id]), name: buyers ? row.buyer_name : row.market_name,
    type: buyers ? row.buyer_type : 'Market',
    rate: buyers ? data.surplus.assumptions.transport.cost_per_kg_per_km : row.cost_per_kg_per_km,
  }))
}

export const num = n => n == null ? '—' : n.toLocaleString('en-IN', { maximumFractionDigits: 4 })
export const kg = n => num(n) + ' kg'
export const money = n => '₹' + num(n)
export const recovery = s => s.initial_surplus_kg ? num(s.recovery_percentage) + '%' : 'Not applicable'
