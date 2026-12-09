// axe-core on every view (five pages, tabs included), in both themes, at desktop and phone width,
// plus the overlays (the order sheet, the status popovers, the tradebook import, the sector filter),
// the collapsed and toggled states, and one "View data" table per view.
//   npm run build && npm run a11y
// Exits non-zero on any serious or critical violation (colour contrast included).
import { createRequire } from 'node:module'
import { ROUTES, THEMES, VIEWPORTS, gotoRoute, label, launchChromium, openPage, settle, startServer } from './lib.mjs'

const require = createRequire(import.meta.url)
const { AxeBuilder } = require('@axe-core/playwright')

const only = process.argv.slice(2)
const routes = only.length ? ROUTES.filter((r) => only.includes(r.name)) : ROUTES
const FAIL_ON = new Set(['serious', 'critical'])

const CSV = 'symbol,trade_date,trade_type,quantity,price\nSONACOMS,2026-12-09,buy,39,977.70\nTECHM,2026-12-09,buy,30,958.45\n'
const viewData = async (page) => { await page.getByRole('button', { name: 'View data' }).first().click({ timeout: 5000 }) }

/** Extra states: [route, viewport width or null for both, description, action]. */
const STATES = [
  ['today', null, 'why sheet', async (page) => {
    const mobile = page.viewportSize().width < 768
    const target = mobile ? page.locator('ul[aria-label^="Rebalance orders"] button').first() : page.locator('table tbody tr[tabindex="0"]').first()
    await target.click({ timeout: 5000 })
    await page.getByRole('dialog').waitFor()
  }],
  ['today', null, 'mode popover', async (page) => {
    await page.getByRole('button', { name: /^Mode:/ }).click({ timeout: 5000 })
    await page.getByRole('dialog', { name: 'Mode' }).waitFor()
  }],
  ['today', null, 'data checks popover', async (page) => {
    await page.getByRole('button', { name: /^Data checks:/ }).click({ timeout: 5000 })
    await page.getByRole('dialog', { name: 'Data checks' }).waitFor()
  }],
  ['today', null, 'import sheet', async (page) => {
    await page.getByRole('button', { name: 'Import tradebook' }).first().click({ timeout: 5000 })
    await page.getByRole('dialog', { name: 'Import tradebook' }).waitFor()
  }],
  ['today', null, 'import preview', async (page) => {
    await page.locator('[data-dropzone] input[type="file"]').first().setInputFiles({ name: 'tradebook.csv', mimeType: 'text/csv', buffer: Buffer.from(CSV) })
    await page.getByText('trades found').waitFor()
  }],
  ['universe', null, 'sector filter', async (page) => {
    await page.getByRole('button', { name: /^Filter by sector/ }).click({ timeout: 5000 })
    await page.getByRole('dialog').waitFor()
  }],
  ['universe', 1440, 'row detail', async (page) => {
    await page.getByRole('button', { name: 'Show details' }).first().click({ timeout: 5000 })
  }],
  ['evidence', null, 'data table', viewData],
  ['evidence', null, 'survivor view', async (page) => {
    await page.getByRole('radio', { name: /survivor view/ }).click({ timeout: 5000 })
    await page.getByText('Survivor view: these numbers are too good').waitFor()
  }],
  ['evidence-research', null, 'rejected table', async (page) => {
    await page.getByRole('button', { name: /^Rejected and flag-only experiments/ }).click({ timeout: 5000 })
    await page.getByText('What was tried').or(page.locator('ul[aria-label^="Rejected and flag-only"]')).first().waitFor()
  }],
  ['evidence-research', null, 'data table', viewData],
  ['signals', null, 'data table', viewData],
  ['signals-news', null, 'data table', viewData],
  ['signals-news', null, 'all filings, related open', async (page) => {
    await page.getByRole('radio', { name: /^All material filings/ }).click({ timeout: 5000 })
    await page.getByRole('button', { name: /related filing/ }).first().click({ timeout: 5000 })
  }],
]

async function scan(page) {
  const result = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'best-practice']).analyze()
  return result.violations
}

const server = await startServer()
const browser = await launchChromium()
const failures = []
const minor = new Map()
const minorWhere = []
let runs = 0
try {
  for (const theme of THEMES) {
    for (const viewport of VIEWPORTS) {
      const { context, page } = await openPage(browser, { theme, viewport })
      const check = async (id) => {
        runs += 1
        const violations = await scan(page)
        const bad = violations.filter((v) => FAIL_ON.has(v.impact))
        for (const v of violations.filter((x) => !FAIL_ON.has(x.impact))) {
          minor.set(v.id, (minor.get(v.id) ?? 0) + v.nodes.length)
          minorWhere.push(`${id}: ${v.id}: ${v.nodes.slice(0, 2).map((n) => n.target.join(' ')).join(' | ')}`)
        }
        for (const v of bad) {
          for (const n of v.nodes.slice(0, 6)) {
            failures.push(`${id}: [${v.impact}] ${v.id}: ${n.target.join(' ')}\n      ${(n.failureSummary ?? '').split('\n').slice(1, 3).join(' ').trim()}`)
          }
          if (v.nodes.length > 6) failures.push(`${id}: [${v.impact}] ${v.id}: … and ${v.nodes.length - 6} more nodes`)
        }
        console.log(`${bad.length ? 'FAIL' : 'ok  '} ${id}${bad.length ? `  (${bad.map((v) => `${v.id} ×${v.nodes.length}`).join(', ')})` : ''}`)
      }
      for (const route of routes) {
        await gotoRoute(page, server.url, route.hash)
        await check(label(theme, viewport, route.name))
        for (const [name, width, what, act] of STATES) {
          if (name !== route.name || (width !== null && width !== viewport.width)) continue
          await gotoRoute(page, server.url, route.hash)
          try {
            await act(page)
            await settle(page)
            await check(`${label(theme, viewport, route.name)} + ${what}`)
          } catch (e) {
            failures.push(`${label(theme, viewport, route.name)} + ${what}: could not reach the state (${String(e.message).split('\n')[0]})`)
            console.log(`FAIL ${label(theme, viewport, route.name)} + ${what}  (state not reached)`)
          }
          await page.keyboard.press('Escape')
        }
      }
      await context.close()
    }
  }
} finally {
  await browser.close()
  await server.stop()
}

console.log(`\n${runs} axe runs`)
if (minor.size) {
  console.log(`Minor / moderate findings (not failing): ${[...minor].map(([id, n]) => `${id} ×${n}`).join(', ')}`)
  for (const w of minorWhere.slice(0, 12)) console.log(`  ${w}`)
}
if (failures.length) {
  console.error(`\n${failures.length} serious or critical finding(s):`)
  for (const f of failures) console.error(`  ${f}`)
  process.exit(1)
}
console.log('No serious or critical violations.')
