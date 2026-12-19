// Run after npm.cmd run build. No test data is imported by the application.
import assert from 'node:assert/strict'
import { chromium } from 'playwright-core'
import { preview } from 'vite'

const server = await preview({ preview: { host: '127.0.0.1', port: 4173, strictPort: true } })
let browser
try {
  browser = await chromium.launch({ channel: 'chrome', headless: true })
  const page = await browser.newPage({ viewport: { width: 1366, height: 900 } })
  page.setDefaultTimeout(4000)
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  let mode = 'offline'
  let code = 200
  let payload
  await page.route('**/api/**', route => {
    const path = new URL(route.request().url()).pathname
    if (mode === 'offline') return route.abort()
    if (path === '/api/health') return route.fulfill({ json: { status: 'ok' } })
    if (path === '/api/model/status') return route.fulfill({ json: {
      available: mode === 'ready', status: mode === 'ready' ? 'available' : 'missing',
    } })
    if (mode === 'missing') return route.fulfill({ status: 503, json: { error: 'Unavailable' } })
    if (path === '/api/crops') return route.fulfill({ json: [{ crop_id: 'C001', crop_name: 'Tomato', shelf_life_days: 7 }] })
    if (path === '/api/markets') return route.fulfill({ json: [{ market_id: 'M001', market_name: 'Kolar Market 1', district: 'Kolar' }] })
    assert.equal(path, '/api/predict')
    payload = route.request().postDataJSON()
    return route.fulfill({ status: code, json: code === 200 ? { predicted_demand_kg: 42, synthetic_data: true } : {} })
  })
  const go = async id => {
    if (await page.locator('aside').isHidden()) await page.getByLabel('Open navigation').click()
    await page.locator('nav a[href="#' + id + '"]').click()
    await page.waitForURL('**/#' + id)
    await page.locator('nav [aria-current][href="#' + id + '"]').waitFor({ state: 'attached' })
  }
  await page.goto('http://127.0.0.1:4173/')
  await page.getByText('Unavailable').first().waitFor()
  await page.evaluate(() => document.fonts.ready)
  if (process.env.REVIEW_SCREENSHOT) await page.screenshot({ path: '../.cache/overview.png' })
  mode = 'missing'
  await go('forecast')
  await page.getByLabel('Refresh service status').click()
  await page.getByText(/Trained demand model unavailable/).waitFor()
  assert.match(await page.locator('.notice').innerText(), /Market catalogue unavailable/)
  assert.ok(await page.locator('form .primary').isDisabled())
  console.log('Offline, missing catalogues and missing model passed')
  mode = 'ready'
  await page.getByLabel('Refresh service status').click()
  await go('planner')
  const field = label => page.getByLabel(label, { exact: false })
  await field('Crop').selectOption('C001')
  assert.equal(await field('Remaining shelf').inputValue(), '7')
  await field('Harvest quantity').fill('123')
  await field('Harvest date').fill('2026-12-01')
  await field('District').selectOption('Kolar')
  await field('Farm latitude').fill('91')
  await field('Farm longitude').fill('78')
  const valid = () => page.locator('form').evaluate(form => form.checkValidity())
  assert.equal(await valid(), false)
  await field('Farm latitude').fill('13')
  await field('Remaining shelf').fill('8')
  assert.equal(await valid(), false)
  await field('Remaining shelf').fill('6')
  await page.getByText('Save harvest').click()
  await page.locator('.success').waitFor()
  await page.reload()
  assert.equal(await field('Harvest quantity').inputValue(), '123')
  assert.equal(payload, undefined)
  console.log('Planner validation and tab storage passed')
  await go('forecast')
  await field('Crop').selectOption('C001')
  await field('Market').first().selectOption('M001')
  await field('Forecast date').fill('2026-10-04')
  await field('Expected price').fill('21')
  await field('Expected market').fill('90')
  const submit = page.locator('form .primary')
  await submit.click()
  await page.getByText('42 kg').waitFor()
  assert.match(await page.locator('.success').innerText(), /synthetic/)
  assert.deepEqual(payload, { crop_id: 'C001', crop: 'Tomato', market_id: 'M001',
    market: 'Kolar Market 1', district: 'Kolar', date: '2026-10-04', month: 10,
    season: 'Post-Monsoon', price_per_kg: 21, arrivals_kg: 90 })
  for (const [status, message] of [[400, 'fields'], [415, 'JSON'], [503, 'unavailable'], [500, 'Server error']]) {
    code = status
    await submit.click()
    await page.getByRole('alert').filter({ hasText: message }).waitFor()
    assert.equal(await page.locator('.success').count(), 0)
  }
  console.log('Exact forecast payload, isolated success and 400/415/503/500 passed')
  for (const width of [1366, 820, 390, 320]) {
    await page.setViewportSize({ width, height: 844 })
    for (const id of ['overview', 'planner', 'forecast', 'allocation', 'transport', 'surplus', 'buyers', 'about']) {
      await go(id)
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), id + ' ' + width)
    }
  }
  assert.deepEqual(errors, [])
  console.log('All eight sections at four widths passed')
} finally {
  await browser?.close()
  await server.close()
}
