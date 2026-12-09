// Screenshots of the interactive states a full-page capture never shows: sheets, popovers, tooltips,
// the tradebook import, "View data" tables, filters, the focus ring. Review aid.
//   npm run build && node scripts/states.mjs        → screenshots/states/*.png
import { mkdirSync } from 'node:fs'
import path from 'node:path'
import { ROOT, gotoRoute, launchChromium, openPage, settle, startServer } from './lib.mjs'

const outDir = path.join(ROOT, 'screenshots', 'states')
mkdirSync(outDir, { recursive: true })
const DESKTOP = { width: 1440, height: 900 }
const PHONE = { width: 390, height: 844 }

const CSV = 'symbol,trade_date,trade_type,quantity,price\nSONACOMS,2026-12-09,buy,39,977.70\nTECHM,2026-12-09,buy,30,958.45\n'
const BAD_CSV = 'Symbol,Quantity,Price\nSONACOMS,39,977.70\n'
const pick = (csv) => async (p) => {
  await p.locator('[data-dropzone] input[type="file"]').first().setInputFiles({ name: 'tradebook.csv', mimeType: 'text/csv', buffer: Buffer.from(csv) })
  await p.getByRole('dialog', { name: 'Import tradebook' }).waitFor()
}
const pill = (name) => async (p) => { await p.getByRole('button', { name: new RegExp(`^${name}:`) }).click(); await p.getByRole('dialog').waitFor() }

/** [name, hash, viewport, theme, action] */
const STATES = [
  ['today-mode-popover', '#/', DESKTOP, 'light', pill('Mode')],
  ['today-mode-popover', '#/', PHONE, 'light', pill('Mode')],
  ['today-sheet-popover', '#/', DESKTOP, 'light', pill('Sheet')],
  ['today-regime-popover', '#/', DESKTOP, 'light', pill('Regime')],
  ['today-guardrails-popover', '#/', DESKTOP, 'light', pill('Guardrails')],
  ['today-checks-popover', '#/', DESKTOP, 'dark', pill('Data checks')],
  ['today-order-sheet', '#/', DESKTOP, 'light', async (p) => { await p.locator('table tbody tr[tabindex="0"]').nth(1).click(); await p.getByRole('dialog').waitFor() }],
  ['today-order-sheet', '#/', PHONE, 'light', async (p) => { await p.locator('ul[aria-label^="Rebalance orders"] button').nth(1).click(); await p.getByRole('dialog').waitFor() }],
  ['today-order-sheet', '#/', DESKTOP, 'dark', async (p) => { await p.locator('table tbody tr[tabindex="0"]').nth(1).click(); await p.getByRole('dialog').waitFor() }],
  ['today-action-tooltip', '#/', DESKTOP, 'light', async (p) => { await p.locator('table tbody tr', { hasText: 'SOLARINDS' }).getByText('Wait for the afternoon', { exact: true }).first().hover() }],
  ['today-flag-tooltip', '#/', DESKTOP, 'light', async (p) => { await p.locator('table tbody tr', { hasText: 'TECHM' }).locator('[tabindex="0"]').first().focus() }],
  ['today-import-empty', '#/', DESKTOP, 'light', async (p) => { await p.getByRole('button', { name: 'Import tradebook' }).first().click(); await p.getByRole('dialog').waitFor() }],
  ['today-import-preview', '#/', DESKTOP, 'light', pick(CSV)],
  ['today-import-preview', '#/', PHONE, 'light', pick(CSV)],
  ['today-import-bad-csv', '#/', DESKTOP, 'light', pick(BAD_CSV)],
  ['today-sector-data', '#/', DESKTOP, 'light', async (p) => { const b = p.getByRole('button', { name: 'View data' }).first(); await b.click(); await center(b) }],
  ['universe-sector-filter', '#/universe', DESKTOP, 'light', async (p) => { await p.getByRole('button', { name: /^Filter by sector/ }).click(); await p.getByRole('dialog').waitFor() }],
  ['universe-row-detail', '#/universe', DESKTOP, 'light', async (p) => { await p.getByRole('button', { name: 'Show details' }).nth(1).click() }],
  ['universe-filtered', '#/universe', DESKTOP, 'light', async (p) => { await p.getByRole('searchbox').fill('ADANI') }],
  ['universe-empty', '#/universe', DESKTOP, 'light', async (p) => { await p.getByRole('searchbox').fill('ZZZZ') }],
  ['universe-cards', '#/universe', PHONE, 'light', async (p) => { await p.getByRole('radio', { name: 'Cards' }).click() }],
  ['evidence-survivor-view', '#/evidence', DESKTOP, 'light', async (p) => { await p.getByRole('radio', { name: /survivor view/ }).click() }],
  ['evidence-survivor-view', '#/evidence', PHONE, 'light', async (p) => { await p.getByRole('radio', { name: /survivor view/ }).click() }],
  ['evidence-tooltip', '#/evidence', DESKTOP, 'light', async (p) => { const c = p.locator('.recharts-wrapper').first(); await center(c); const b = await c.boundingBox(); await p.mouse.move(b.x + b.width * 0.55, b.y + b.height * 0.5) }],
  ['evidence-growth-data', '#/evidence', DESKTOP, 'light', async (p) => { const b = p.getByRole('button', { name: 'View data' }).first(); await b.click(); await center(b) }],
  ['evidence-chart-focus', '#/evidence', DESKTOP, 'dark', async (p) => { const c = p.locator('.recharts-surface').first(); await center(c); await c.focus(); await p.keyboard.press('ArrowRight') }],
  ['research-rejected-open', '#/evidence/research', DESKTOP, 'light', async (p) => { const b = p.getByRole('button', { name: /^Rejected and flag-only/ }); await b.click(); await b.evaluate((el) => el.scrollIntoView({ block: 'start' })); await p.mouse.wheel(0, -90) }],
  ['research-rejected-open', '#/evidence/research', PHONE, 'light', async (p) => { const b = p.getByRole('button', { name: /^Rejected and flag-only/ }); await b.click(); await b.evaluate((el) => el.scrollIntoView({ block: 'start' })); await p.mouse.wheel(0, -90) }],
  ['news-all-related', '#/signals/news', DESKTOP, 'light', async (p) => { await p.getByRole('radio', { name: /^All material filings/ }).click(); await p.getByRole('button', { name: /related filing/ }).first().click() }],
  ['news-search', '#/signals/news', DESKTOP, 'light', async (p) => { await p.getByRole('radio', { name: /^All material filings/ }).click(); await p.getByRole('searchbox').fill('UPL') }],
  ['news-no-match', '#/signals/news', DESKTOP, 'light', async (p) => { await p.getByRole('searchbox').fill('zzzz') }],
  ['intraday-tooltip', '#/signals', DESKTOP, 'light', async (p) => { const c = p.locator('.recharts-wrapper').first(); await center(c); const b = await c.boundingBox(); await p.mouse.move(b.x + b.width * 0.5, b.y + b.height * 0.5) }],
  ['focus-nav', '#/', DESKTOP, 'light', async (p) => { await p.keyboard.press('Tab'); await p.keyboard.press('Tab'); await p.keyboard.press('Tab') }],
  ['focus-table-row', '#/', DESKTOP, 'dark', async (p) => { const r = p.locator('table tbody tr[tabindex="0"]').nth(1); await r.focus() }],
]

/** Scrolls an element to the middle of the viewport (below the sticky top bar). */
const center = (locator) => locator.evaluate((el) => el.scrollIntoView({ block: 'center' }))
const only = process.argv.slice(2)

const server = await startServer()
const browser = await launchChromium()
let failed = 0
try {
  for (const [name, hash, viewport, theme, act] of STATES) {
    if (only.length && !only.some((x) => name.includes(x))) continue
    const { context, page, problems } = await openPage(browser, { theme, viewport })
    const id = `${name}-${theme}-${viewport.width}`
    try {
      await gotoRoute(page, server.url, hash)
      await act(page)
      await settle(page)
      await page.waitForTimeout(300) // tooltips open after a short delay
      await page.screenshot({ path: path.join(outDir, `${id}.png`), animations: 'disabled' })
      console.log(`${problems.length ? 'FAIL' : 'ok  '} ${id}${problems.length ? `  ${problems.join('; ')}` : ''}`)
      if (problems.length) failed += 1
    } catch (e) {
      failed += 1
      console.log(`FAIL ${id}  ${String(e.message).split('\n')[0]}`)
    }
    await context.close()
  }
} finally {
  await browser.close()
  await server.stop()
}
if (failed) process.exit(1)
