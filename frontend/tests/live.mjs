// Requires the local trained model, Flask on port 5002 and a production build.
import assert from 'node:assert/strict'
import { chromium } from 'playwright-core'
import { preview } from 'vite'

const server = await preview({ preview: { host: '127.0.0.1', port: 5173, strictPort: true } })
let browser
try {
  browser = await chromium.launch({ channel: 'chrome', headless: true })
  const page = await browser.newPage()
  page.setDefaultTimeout(15000)
  await page.goto('http://127.0.0.1:5173/')
  await page.locator('.status').filter({ hasText: 'Demand model' }).getByText('Ready').waitFor()
  await page.locator('nav a[href="#forecast"]').click()
  const crop = page.getByRole('combobox', { name: /Crop/i })
  const market = page.getByRole('combobox', { name: /Market/i })
  await market.locator('option[value="M050"]').waitFor({ state: 'attached' })
  assert.equal(await crop.locator('option').count(), 4)
  assert.equal(await market.locator('option').count(), 51)
  await crop.selectOption('C001')
  await market.selectOption('M001')
  await page.getByLabel('Forecast date').fill('2026-10-05')
  await page.getByLabel('Expected market arrivals').fill('7200')
  let first
  for (const price of ['30', '50']) {
    await page.getByLabel('Expected price').fill(price)
    const pending = page.waitForResponse(r => r.url().endsWith('/api/predict') && r.request().method() === 'POST')
    await page.locator('form .primary').click()
    const response = await pending
    assert.equal(response.status(), 200)
    const result = await response.json()
    const kg = result.predicted_demand_kg
    assert.ok(Number.isFinite(kg) && kg >= 0 && result.synthetic_data)
    const display = await page.locator('.success').innerText()
    assert.ok(display.includes(kg.toLocaleString('en-IN', { maximumFractionDigits: 3 }) + ' kg'))
    assert.match(display, /synthetic training data/)
    console.log(response.request().postData(), result, display)
    if (first !== undefined) assert.equal(kg, first)
    first = kg
  }
} finally {
  await browser?.close()
  await server.close()
}
