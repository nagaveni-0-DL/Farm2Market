export function calendar(date) {
  if (!/^\d{4}-\d\d-\d\d$/.test(date)) return null
  const parsed = new Date(date + 'T00:00:00Z')
  if (!Number.isFinite(+parsed) || !parsed.toISOString().startsWith(date)) return null
  const month = parsed.getUTCMonth() + 1
  let season = 'Winter'
  if (month >= 3 && month <= 5) season = 'Summer'
  if (month >= 6 && month <= 9) season = 'Monsoon'
  if (month === 10 || month === 11) season = 'Post-Monsoon'
  return { month, season }
}

export function forecastPayload(form, crop, market) {
  const timing = calendar(form.date)
  if (!timing || !crop || !market) throw new Error('Choose a crop, market and valid date.')
  for (const value of [form.price, form.arrivals]) {
    if (!value?.trim() || !Number.isFinite(+value) || +value < 0) {
      throw new Error('Enter a nonnegative price and arrivals quantity.')
    }
  }
  return {
    date: form.date, ...timing,
    crop_id: crop.crop_id, crop: crop.crop_name,
    market_id: market.market_id, market: market.market_name, district: market.district,
    price_per_kg: +form.price, arrivals_kg: +form.arrivals,
  }
}
