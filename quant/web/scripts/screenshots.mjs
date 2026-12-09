// Full-page screenshots of every view (five pages; Evidence and Live signals have two tabs each)
// in both themes at desktop and phone width.
//   npm run build && npm run shots
// Writes screenshots/{theme}-{width}-{view}.png (28 files) and, for the phone width, a second image
// of the first screen with the bottom navigation in place: screenshots/{theme}-390-{view}-fold.png
// (14 files; the fixed bar is left out of the full-page image, where it would sit across the content).
// Exits non-zero on any console error, failed request, HTTP error, horizontal page overflow,
// or a page without exactly one h1.
//   PORT=5401 npm run shots          use another preview port
//   QM_URL=http://localhost:5173 ... use a server that is already running
//   npm run shots -- today signals-news   only these views
import { mkdirSync } from 'node:fs'
import path from 'node:path'
import { ROOT, ROUTES, THEMES, VIEWPORTS, gotoRoute, label, launchChromium, openPage, startServer } from './lib.mjs'

const only = process.argv.slice(2)
const routes = only.length ? ROUTES.filter((r) => only.includes(r.name)) : ROUTES
const outDir = path.join(ROOT, 'screenshots')
mkdirSync(outDir, { recursive: true })

const server = await startServer()
const browser = await launchChromium()
const failures = []
let count = 0
let folds = 0
try {
  for (const theme of THEMES) {
    for (const viewport of VIEWPORTS) {
      const { context, page, problems } = await openPage(browser, { theme, viewport })
      for (const route of routes) {
        const id = label(theme, viewport, route.name)
        problems.length = 0
        await gotoRoute(page, server.url, route.hash)
        const applied = await page.evaluate(() => document.documentElement.dataset.theme)
        if (applied !== theme) problems.push(`theme is "${applied}", expected "${theme}"`)
        const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
        if (overflow > 0) problems.push(`page scrolls horizontally by ${overflow}px`)
        const h1 = await page.locator('h1').count()
        if (h1 !== 1) problems.push(`expected one h1, found ${h1}`)
        const phone = viewport.width < 600
        await page.screenshot({
          path: path.join(outDir, `${id}.png`), fullPage: true, animations: 'disabled',
          style: phone ? 'nav.fixed { visibility: hidden !important }' : undefined,
        })
        count += 1
        if (phone) {
          await page.screenshot({ path: path.join(outDir, `${id}-fold.png`), animations: 'disabled' })
          folds += 1
        }
        for (const p of problems) failures.push(`${id}: ${p}`)
        console.log(`${problems.length ? 'FAIL' : 'ok  '} ${id}`)
      }
      await context.close()
    }
  }
} finally {
  await browser.close()
  await server.stop()
}

console.log(`\n${count} full-page screenshots${folds ? ` and ${folds} first-screen phone shots` : ''} in ${path.relative(process.cwd(), outDir) || '.'}`)
if (failures.length) {
  console.error(`\n${failures.length} problem(s):`)
  for (const f of failures) console.error(`  ${f}`)
  process.exit(1)
}
