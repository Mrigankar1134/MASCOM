// Screenshots of the interactive states a full-page capture never shows: sheets, popovers, tooltips,
// "View data" tables, filters, the focus ring. Review aid.
//   npm run build && node scripts/states.mjs        → screenshots/states/*.png
import { mkdirSync } from 'node:fs'
import path from 'node:path'
import { ROOT, gotoRoute, launchChromium, openPage, settle, startServer } from './lib.mjs'

const outDir = path.join(ROOT, 'screenshots', 'states')
mkdirSync(outDir, { recursive: true })
const DESKTOP = { width: 1440, height: 900 }
const PHONE = { width: 390, height: 844 }

/** [name, hash, viewport, theme, action] */
const STATES = [
  ['plan-why-sheet', '#/plan', DESKTOP, 'dark', async (p) => { await p.locator('table tbody tr[tabindex="0"]').nth(3).click(); await p.getByRole('dialog').waitFor() }],
  ['plan-why-sheet', '#/plan', PHONE, 'dark', async (p) => { await p.locator('ul[aria-label^="Rebalance orders"] button').nth(3).click(); await p.getByRole('dialog').waitFor() }],
  ['plan-why-sheet', '#/plan', DESKTOP, 'light', async (p) => { await p.locator('table tbody tr[tabindex="0"]').nth(3).click(); await p.getByRole('dialog').waitFor() }],
  ['plan-flag-tooltip', '#/plan', DESKTOP, 'dark', async (p) => { await p.locator('table tbody tr', { hasText: 'TECHM' }).locator('[tabindex="0"]').first().focus() }],
  ['plan-sector-data', '#/plan', DESKTOP, 'dark', async (p) => { const b = p.getByRole('button', { name: 'View data' }).first(); await b.click(); await center(b) }],
  ['more-sheet', '#/', PHONE, 'dark', async (p) => { await p.getByRole('button', { name: 'More' }).click(); await p.getByRole('dialog').waitFor() }],
  ['more-sheet', '#/', PHONE, 'light', async (p) => { await p.getByRole('button', { name: 'More' }).click(); await p.getByRole('dialog').waitFor() }],
  ['universe-sector-filter', '#/universe', DESKTOP, 'dark', async (p) => { await p.getByRole('button', { name: /^Filter by sector/ }).click(); await p.getByRole('dialog').waitFor() }],
  ['universe-filtered', '#/universe', DESKTOP, 'dark', async (p) => { await p.getByRole('searchbox').fill('ADANI') }],
  ['universe-empty', '#/universe', DESKTOP, 'dark', async (p) => { await p.getByRole('searchbox').fill('ZZZZ') }],
  ['universe-cards', '#/universe', PHONE, 'dark', async (p) => { await p.getByRole('radio', { name: 'Cards' }).click() }],
  ['performance-tooltip', '#/performance', DESKTOP, 'dark', async (p) => { const c = p.locator('.recharts-wrapper').first(); await center(c); const b = await c.boundingBox(); await p.mouse.move(b.x + b.width * 0.55, b.y + b.height * 0.5) }],
  ['performance-growth-data', '#/performance', DESKTOP, 'dark', async (p) => { const b = p.getByRole('button', { name: 'View data' }).first(); await b.click(); await center(b) }],
  ['performance-summary-sort', '#/performance', PHONE, 'dark', async (p) => { await p.getByRole('heading', { name: 'Before and after tax' }).evaluate((el) => el.scrollIntoView({ block: 'start' })); await p.mouse.wheel(0, -80) }],
  ['performance-chart-focus', '#/performance', DESKTOP, 'dark', async (p) => { const c = p.locator('.recharts-surface').first(); await center(c); await c.focus(); await p.keyboard.press('ArrowRight') }],
  ['research-survivorship-data', '#/research', DESKTOP, 'dark', async (p) => { const b = p.getByRole('button', { name: 'View data' }).nth(1); await b.click(); await center(b) }],
  ['research-flags-filter', '#/research', DESKTOP, 'dark', async (p) => { await p.getByRole('radio', { name: 'Flags' }).click() }],
  ['news-search', '#/news', DESKTOP, 'dark', async (p) => { await p.getByRole('searchbox').fill('UPL') }],
  ['news-no-match', '#/news', DESKTOP, 'dark', async (p) => { await p.getByRole('searchbox').fill('zzzz') }],
  ['intraday-tooltip', '#/intraday', DESKTOP, 'light', async (p) => { const c = p.locator('.recharts-wrapper').first(); await center(c); const b = await c.boundingBox(); await p.mouse.move(b.x + b.width * 0.5, b.y + b.height * 0.5) }],
  ['focus-nav', '#/', DESKTOP, 'dark', async (p) => { await p.keyboard.press('Tab'); await p.keyboard.press('Tab'); await p.keyboard.press('Tab') }],
  ['focus-table-row', '#/plan', DESKTOP, 'light', async (p) => { const r = p.locator('table tbody tr[tabindex="0"]').nth(1); await r.focus() }],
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
