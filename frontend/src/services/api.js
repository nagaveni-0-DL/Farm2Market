export const base = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:5002').replace(/\/+$/, '')

const messages = {
  400: 'Check the submitted fields.',
  415: 'The server requires JSON.',
  500: 'Server error. Please try again.',
  503: 'This resource is unavailable.',
}

async function request(path, options = {}) {
  let response
  try {
    response = await fetch(base + '/api/' + path, {
      signal: AbortSignal.timeout(12000), ...options,
    })
  } catch {
    throw new Error('Cannot reach the API. Check the backend and try again.')
  }
  const body = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = typeof body?.error === 'string' && response.status !== 500 && body.error
    throw new Error(detail || messages[response.status] || 'Request failed.')
  }
  if (!body) throw new Error('Invalid API response.')
  return body
}

export async function loadResource(path) {
  const value = await request(path)
  if (path === 'health' && value.status !== 'ok') throw new Error('Backend is not healthy.')
  if (path === 'model/status' && typeof value.available !== 'boolean') {
    throw new Error('Unknown model status.')
  }
  if (path === 'crops' || path === 'markets') {
    if (!Array.isArray(value) || !value.length) throw new Error('No ' + path + ' available.')
  }
  return value
}

export async function predict(payload) {
  const result = await request('predict', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  const kg = result.predicted_demand_kg
  if (!Number.isFinite(kg) || kg < 0 || result.synthetic_data !== true) {
    throw new Error('The API did not return a valid synthetic estimate.')
  }
  return kg
}

export async function analyzeHarvest(payload, signal) {
  const data = await request('analyze-harvest', {
    method: 'POST', body: JSON.stringify(payload),
    headers: { 'Content-Type': 'application/json' },
    signal: AbortSignal.any([signal, AbortSignal.timeout(30000)]),
  })
  const summary = data.combined_summary
  const arrays = [data.ranked_markets, data.excluded_markets, data.greedy?.allocations,
    data.fixed?.allocations, data.surplus?.ranked_buyers, data.surplus?.allocations,
    data.surplus?.excluded_buyers, data.warnings, data.surplus?.assumptions?.limitations]
  if (!arrays.every(Array.isArray) || !data.market_inputs || data.synthetic_data !== true ||
      summary?.confirmed_sales !== false || summary.harvest_kg !== payload.harvest_kg ||
      data.harvest?.crop_id !== payload.crop_id || data.harvest.harvest_date !== payload.harvest_date ||
      ![summary.primary_allocated_kg, summary.buyer_allocated_kg, summary.final_unallocated_kg,
        summary.combined_net_revenue, summary.combined_transport_cost, summary.combined_gross_revenue,
        summary.initial_surplus_kg].every(Number.isFinite)) {
    throw new Error('Incomplete analysis. Check the API and try again.')
  }
  return data
}
