// Run against the live service with the synthetic flange detector installed.
import assert from 'node:assert/strict'
import process from 'node:process'
import { resolve } from 'node:path'
import { chromium } from 'playwright-core'

const browser = await chromium.launch({ channel: 'chrome' })
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 960 } })
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  page.setDefaultTimeout(15000)
  await page.goto(process.env.APP_URL ?? 'http://127.0.0.1:5173')
  const button = name => page.getByRole('button', { name, exact: true })
  await button('API online').waitFor()
  for (const [file, decision] of [['good/clean.png', 'Within threshold'], ['gouge/gouge.png', 'Anomaly detected']]) {
    await page.getByLabel('Product image').setInputFiles(resolve(
      '../artifacts/demo/images/synthetic_flange/test', file))
    await page.getByRole('combobox').selectOption('synthetic_flange/spatial-rgb-v1')
    await button('Run inspection').click()
    await page.getByText(decision).waitFor()
    for (const layer of ['mask', 'heatmap', 'overlay']) {
      await button(layer).click()
      await page.getByAltText(layer).evaluate(image => image.decode())
    }
  }
  await page.setViewportSize({ width: 375, height: 800 })
  assert(await page.evaluate(() => globalThis.document.documentElement.scrollWidth <= globalThis.innerWidth))
  await button('Remove image').click()
  await button('Browse files').waitFor()
  await page.getByRole('link', { name: 'History' }).click()
  await page.getByLabel('Filter decision').selectOption('true')
  await page.getByRole('cell', { name: 'Alarm' }).first().waitFor()
  await page.getByRole('link', { name: 'Export CSV' }).waitFor()
  await page.getByRole('link', { name: 'Analytics' }).click()
  await page.getByText('Alarm rate').waitFor()
  await page.getByRole('link', { name: 'Models' }).click()
  await page.getByText(/41 of 57 defects/).waitFor()
  assert.deepEqual(errors, [])
  globalThis.console.log('Verified synthetic inspection in Chrome')
} finally {
  await browser.close()
}
