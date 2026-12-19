const base = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:5002').replace(/\/+$/, '')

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
