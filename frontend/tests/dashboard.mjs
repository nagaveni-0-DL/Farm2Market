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
  const requests = []
  let calls = 0
  let release
  await page.route('**/api/**', async route => {
    const path = new URL(route.request().url()).pathname
    if (mode === 'offline') return route.abort()
    if (path === '/api/health') return route.fulfill({ json: { status: 'ok' } })
    if (path === '/api/model/status') return route.fulfill({ json: {
      available: mode === 'ready', status: mode === 'ready' ? 'available' : 'missing',
    } })
    if (mode === 'missing') return route.fulfill({ status: 503, json: { error: 'Unavailable' } })
    if (path === '/api/crops') return route.fulfill({ json: [{ crop_id: 'C001', crop_name: 'Tomato', shelf_life_days: 7 }] })
    if (path === '/api/markets') return route.fulfill({ json: [{ market_id: 'M001', market_name: 'Kolar Market 1', district: 'Kolar' }] })
    if (path === '/api/analyze-harvest') {
      requests.push(route.request().postDataJSON())
      calls++
      if (calls === 1) await new Promise(resolve => { release = resolve })
      if (calls === 3) return route.abort()
      return route.fulfill({ status: 503, json: { error: calls === 1 ?
        'Demand model is missing.' : 'Demand history is missing or invalid.' } })
    }
    assert.equal(path, '/api/predict')
    payload = route.request().postDataJSON()
    return route.fulfill({ status: code, json: code === 200 ? { predicted_demand_kg: 42, synthetic_data: true } : {} })
  })
  const go = async id => {
    if (await page.locator('aside').isHidden()) await page.locator('header .mobile').click()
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
  const tomato = page.getByRole('button',{ name: 'Tomato' })
  await tomato.focus()
  await page.keyboard.press('Space')
  assert.equal(await tomato.getAttribute('aria-pressed'),'true')
  assert.ok(await tomato.evaluate(el => getComputedStyle(el).outlineStyle !== 'none'))
  await page.keyboard.press('Tab')
  assert.ok(await field('How much crop').evaluate(el => document.activeElement === el))
  assert.equal(await field('How many days').inputValue(), '7')
  await field('How much crop').fill('123')
  await field('When are you harvesting').fill('2026-12-01')
  await field('District').selectOption('Kolar')
  await page.locator('summary').focus()
  await page.keyboard.press('Enter')
  assert.ok(await page.locator('details').evaluate(el => el.open))
  await field('Farm latitude').fill('91')
  await field('Farm longitude').fill('78')
  const valid = () => page.locator('form').evaluate(form => form.checkValidity())
  assert.equal(await valid(), false)
  await field('Farm latitude').fill('13')
  await field('How many days').fill('8')
  assert.equal(await valid(), false)
  await field('How many days').fill('6')
  await page.getByRole('button', { name: 'Save draft' }).click()
  await page.locator('.success').waitFor()
  await page.reload()
  assert.equal(await field('How much crop').inputValue(), '123')
  assert.equal(payload, undefined)
  const analyze = page.getByRole('button', { name: 'Find places to sell' })
  await analyze.click()
  await page.getByText('Analyzing…').waitFor()
  assert.ok(await page.getByText('Analyzing…').isDisabled())
  await page.locator('form').evaluate(form => form.requestSubmit())
  assert.equal(calls, 1)
  release()
  await page.getByRole('alert').filter({ hasText: 'model is missing' }).waitFor()
  await analyze.click()
  await page.getByRole('alert').filter({ hasText: 'history is missing' }).waitFor()
  await analyze.click()
  await page.getByRole('alert').filter({ hasText: 'Cannot reach' }).waitFor()
  assert.equal(calls, 3)
  assert.deepEqual(requests[0].farm, { district:'Kolar', latitude:13, longitude:78 })
  await page.getByText('ಕನ್ನಡ').click()
  await page.reload()
  await page.locator('html[lang=kn]').waitFor()
  await page.getByText('ಜಿಲ್ಲೆಯ ಅಂದಾಜು ಸ್ಥಳ ಬಳಸಿ').click()
  await page.locator('.farm select').selectOption('Mysuru')
  await page.locator('form .primary').click()
  await page.getByRole('alert').waitFor()
  assert.deepEqual(requests[3], { ...requests[0], farm:{ district:'Mysuru', latitude:12.30861, longitude:76.65306 } })
  await page.getByText('English').click()
  const locate = page.getByText('Use my current location')
  await page.context().grantPermissions(['geolocation'])
  await page.context().setGeolocation({latitude:13.1367, longitude:78.1292})
  await locate.click()
  await page.getByText(/Using device/).waitFor()
  assert.equal(requests.length,4)
  await field('District').selectOption('Kolar')
  await analyze.click()
  await page.getByRole('alert').waitFor()
  assert.deepEqual(requests[4].farm, {district:'Kolar',latitude:13.1367,longitude:78.1292})
  for (const [code,message] of [[1,/permission denied/],[2,/Location unavailable/],[3,/timed out/]]) {
    await page.evaluate(code => {
      navigator.geolocation.getCurrentPosition = (_,fail) => { window.rejectLocation = () => fail({code}) }
    }, code)
    await locate.click()
    await page.getByText(/Finding your location/).waitFor()
    assert.ok(await analyze.isDisabled())
    await page.evaluate(() => window.rejectLocation())
    await page.getByText(message).waitFor()
  }
  console.log('Device, district and advanced payloads, permission errors and Kannada persistence passed')
  console.log('Planner validation and tab storage passed')
  await go('forecast')
  await field('Crop').selectOption('C001')
  await page.getByRole('combobox', { name: 'Market', exact: true }).selectOption('M001')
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
  const englishPayload = payload
  await page.getByText('ಕನ್ನಡ').click()
  payload = null
  const submitted = page.waitForResponse(response => response.url().endsWith('/predict') && response.request().method() === 'POST')
  await submit.click()
  await submitted
  await page.getByText('42 ಕೆಜಿ').waitFor()
  assert.deepEqual(payload, englishPayload)
  await page.getByText('English').click()
  for (const [status, message] of [[400, 'fields'], [415, 'JSON'], [503, 'unavailable'], [500, 'Server error']]) {
    code = status
    await submit.click()
    await page.getByRole('alert').filter({ hasText: message }).waitFor()
    assert.equal(await page.locator('.success').count(), 0)
  }
  console.log('Exact forecast payload, isolated success and 400/415/503/500 passed')
  for (const lang of ['English','ಕನ್ನಡ']) {
    await page.getByText(lang).click()
    for (const width of [1366, 820, 390, 320]) {
      await page.setViewportSize({ width, height: 844 })
      for (const id of ['overview', 'planner', 'forecast', 'allocation', 'transport', 'surplus', 'buyers', 'performance', 'about']) {
        await go(id)
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), id + ' ' + width)
      }
    }
  }
  await page.emulateMedia({ reducedMotion:'reduce' })
  assert.equal(await page.locator('.languages button').first().evaluate(el => getComputedStyle(el).transitionDuration),'0s')
  await page.locator('.languages [lang=en]').focus()
  await page.keyboard.press('Enter')
  await page.locator('html[lang=en]').waitFor()
  const menu = page.locator('header .mobile')
  await menu.focus()
  await page.keyboard.press('Enter')
  await page.locator('aside.open').waitFor()
  await page.keyboard.press('Escape')
  await page.locator('aside').waitFor({state:'hidden'})
  assert.ok(await menu.evaluate(node => node === document.activeElement))
  assert.deepEqual(errors, [])
  console.log('All nine sections at four widths passed')
} finally {
  await browser?.close()
  await server.close()
}
