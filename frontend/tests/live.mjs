// Requires the local trained model, Flask on port 5002 and a production build.
import assert from 'node:assert/strict'
import { chromium } from 'playwright-core'
import { preview } from 'vite'

const server = await preview({ build: { outDir: process.env.LIVE_DIST || 'dist' },
  preview: { host: '127.0.0.1', port: 5173, strictPort: true } })
let browser
try {
  browser = await chromium.launch({ channel: 'chrome', headless: true })
  const page = await browser.newPage({ viewport: { width: 1366, height: 900 }, reducedMotion: 'reduce' })
  const errors = []
  page.on('pageerror', e => errors.push(e.message))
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
  const go = async id => {
    if (await page.locator('aside').isHidden()) await page.locator('header .mobile').click()
    await page.locator('nav a[href="#' + id + '"]').click()
    await page.locator('nav [aria-current][href="#' + id + '"]').waitFor({ state: 'attached' })
  }
  const fmt = n => n.toLocaleString('en-IN', { maximumFractionDigits: 4 })
  const shot = async name => {
    if (process.env.REVIEW_SCREENSHOT) {
      await page.evaluate(() => window.scrollTo(0,0))
      await page.screenshot({ path: '../docs/screenshots/' + '8c-' + name + '.png', fullPage: /planner|performance|overview|surplus/.test(name) })
    }
  }
  await go('planner')
  const choices = page.locator('.crops button')
  for (const [language, names] of [['ಕನ್ನಡ', ['ಟೊಮ್ಯಾಟೊ','ಈರುಳ್ಳಿ','ಆಲೂಗಡ್ಡೆ']], ['English', ['Tomato','Onion','Potato']]]) {
    await page.locator('.languages').getByText(language).click()
    await choices.first().waitFor()
    assert.deepEqual(await choices.allTextContents(), names)
    for (const index of [1,2,0]) {
      await choices.nth(index).click()
      assert.equal(await page.locator('.crops [aria-pressed=true]').innerText(), names[index])
      assert.equal(await page.locator('input[min="0"]').inputValue(), ['7','30','21'][index])
    }
  }
  await page.getByLabel('When are you harvesting').fill('2026-10-05')
  await page.getByLabel('District').selectOption('Kolar')
  await page.locator('summary').click()
  await page.getByLabel('Farm latitude').fill('13.1367')
  await page.getByLabel('Farm longitude').fill('78.1292')
  await page.locator('summary').click()
  // Frozen Phase 8B results in docs/dashboard.md, using advanced Kolar coordinates.
  for (const [qty, life, ...expected] of [
    [10000,3,10000,0,0,331390.538,6961.3527,324429.1853],
    [300000,3,284806.7361,15193.2639,0,9253418.1118,595518.6387,8657899.4731],
    [400000,3,284806.7361,85000,30193.2639,12064671.2015,712663.4888,11352007.7127],
    [10000,0,0,0,10000,0,0,0],
  ]) {
    await go('planner')
    await page.getByLabel('How much crop').fill(String(qty))
    await page.getByLabel('How many days').fill(String(life))
    if (qty === 300000) {
      await go('allocation')
      await page.getByText('No harvest analyzed yet').waitFor()
      await go('planner')
      await shot('planner')
      await page.getByText('ಕನ್ನಡ').click()
      await shot('planner-kn')
      await page.locator('.languages [lang=en]').click()
    }
    const pending = page.waitForResponse(r => r.url().endsWith('/api/analyze-harvest') && r.request().method() === 'POST')
    await page.getByRole('button', { name: 'Find places to sell' }).click()
    const response = await pending
    assert.equal(response.status(), 200)
    const data = await response.json()
    const c = data.combined_summary
    const payload = response.request().postDataJSON()
    assert.deepEqual(payload, { crop_id:'C001', harvest_date:'2026-10-05', harvest_kg:qty,
      remaining_shelf_life_days:life, farm:{ district:'Kolar', latitude:13.1367, longitude:78.1292 } })
    const replay = await page.request.post(response.url(), { data:payload })
    assert.deepEqual(await replay.json(), data)
    assert.deepEqual([c.primary_allocated_kg,c.buyer_allocated_kg,c.final_unallocated_kg,
      c.combined_gross_revenue,c.combined_transport_cost,c.combined_net_revenue],expected)
    assert.equal(c.harvest_kg, qty)
    const metrics = page.locator('.metrics strong')
    await metrics.first().waitFor()
    assert.deepEqual(await metrics.allTextContents(), [
      ...[qty,c.primary_allocated_kg,c.buyer_allocated_kg,c.final_unallocated_kg].map(n => fmt(n)+' kg'),
      ...[c.combined_gross_revenue,c.combined_transport_cost,c.combined_net_revenue].map(n => '₹'+fmt(n)),
    ])
    assert.equal(await page.locator('.share').count(),3)
    const chart = await page.locator('.chart').last().innerText()
    for (const val of [c.combined_gross_revenue,c.combined_transport_cost,c.combined_net_revenue]) assert.ok(chart.includes('₹'+fmt(val)))
    console.log(response.status(), life, c, data.surplus.status)
    for (const lang of qty === 400000 ? ['en','kn'] : ['en']) {
    await page.locator('.languages [lang=' + lang + ']').click()
    await page.locator('html[lang=' + lang + ']').waitFor()
    for (const width of qty === 400000 ? [1366,820,390,320] : [1366]) {
      await page.setViewportSize({ width, height: 900 })
      for (const id of ['overview','planner','forecast','allocation','transport','surplus','buyers','performance','about']) {
        await go(id)
        if (id === 'performance') {
          assert.equal(await page.locator('.plot img').count(), 4)
          await page.locator('.plot img').evaluateAll(images => Promise.all(images.map(img => img.decode())))
        }
        if (['allocation','buyers'].includes(id)) {
          const rows = id === 'allocation' ? data.greedy.allocations : data.surplus.allocations
          const cards = page.locator('.shipment')
          assert.equal(await cards.count(), rows.filter(row => row.allocated_kg > 0).length)
          if (await cards.count()) assert.doesNotMatch(await cards.first().innerText(), /undefined|₹—/)
          if (!life) await page.locator('details summary').first().click()
        }
        if (id === 'allocation') {
          assert.equal(await page.locator('.ledger').last().locator('tbody tr').count(), data.ranked_markets.length)
          if (!life) await page.getByText('No eligible markets.').waitFor()
        }
        if (id === 'transport') {
          const loads = [...data.greedy.allocations, ...data.surplus.allocations].filter(row => row.allocated_kg > 0)
          assert.equal(await page.locator('tbody tr').count(), loads.length)
          assert.equal(await metrics.last().innerText(), '₹'+fmt(c.combined_transport_cost))
        }
        if (id === 'buyers') {
          assert.equal(await page.locator('tbody tr').count(), data.surplus.ranked_buyers.length)
          if (!life) await page.getByText('No eligible buyers.').waitFor()
        }
        if (id === 'surplus') assert.equal(await metrics.last().innerText(), fmt(c.final_unallocated_kg)+(lang === 'kn' ? ' ಕೆಜಿ' : ' kg'))
        if (id === 'planner') {
          assert.equal(await page.locator('.crops button').count(),3)
          assert.ok(await page.locator('form button:visible, input:visible, select:visible, header button:visible')
            .evaluateAll(nodes => nodes.every(n => n.offsetHeight >= 44 && n.offsetWidth >= 44)))
        }
        const clipped = await page.locator('button:visible, h1:visible, h2:visible, nav a:visible, .metrics strong:visible').evaluateAll(nodes =>
          nodes.filter(el => el.scrollHeight > el.clientHeight + 2 || el.scrollWidth > el.clientWidth + 2).map(el => el.textContent))
        assert.deepEqual(clipped, [], id + ' ' + lang + ' ' + width + ' ' + clipped)
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), id + ' ' + width)
        if (qty === 400000 && width === 1366 && id !== 'planner') await shot(id + '-' + lang)
        if (qty === 400000 && width === 390 && ['surplus','planner','allocation'].includes(id)) await shot('mobile-' + id + '-' + lang)
      }
    }
    await page.setViewportSize({ width: 1366, height: 900 })
    }
    await page.locator('.languages [lang=en]').click()
  }
  assert.deepEqual(errors, [])
  console.log('Live analyses, display totals, navigation, model plots and layout checks passed')
} finally {
  await browser?.close()
  await server.close()
}
