// Resilience runs: what the site does when the data is missing, odd, or the visitor prefers less motion.
//   npm run build && npm run resilience
// 1. Each JSON file blocked in turn: every route still renders its shell; the page that owns the file
//    shows a designed error state with Retry; Retry recovers once the file is reachable again.
// 2. Producer variants served in place of the real files: a `--fast` performance.json (no optimiser /
//    old plan), a PAUSED plan with reasons, a HALF-SIZE plan with a hard veto, a sheet that never ran,
//    an empty news ledger, an empty tracker.
// 3. prefers-reduced-motion: entrances fade only (no translate).
// 4. An unknown hash lands on Overview.
// Screenshots of the states go to screenshots/resilience/. Exits non-zero on any failed expectation.
import { mkdirSync, readFileSync } from 'node:fs'
import path from 'node:path'
import { DATA_FILES, ROOT, ROUTES, gotoRoute, launchChromium, openPage, settle, startServer } from './lib.mjs'

const outDir = path.join(ROOT, 'screenshots', 'resilience')
mkdirSync(outDir, { recursive: true })
const DESKTOP = { width: 1440, height: 900 }
const PHONE = { width: 390, height: 844 }
const read = (name) => JSON.parse(readFileSync(path.join(ROOT, 'dist', 'data', `${name}.json`), 'utf8'))
const json = (body) => ({ status: 200, contentType: 'application/json', body: JSON.stringify(body) })

/** The page whose main content is the file (it must show the error state with Retry). */
const OWNER = { meta: 'system', plan: 'plan', universe: 'universe', performance: 'performance', research: 'research', tracker: 'intraday', news: 'news' }

const failures = []
const results = []
const expect = (ok, what) => {
  results.push({ ok, what })
  if (!ok) failures.push(what)
  console.log(`${ok ? 'ok  ' : 'FAIL'} ${what}`)
}
/** Errors that are not the blocked request itself. */
const unexpected = (problems, allow = []) =>
  problems.filter((p) => !p.startsWith('request failed') && !/Failed to load resource/.test(p) && !allow.some((a) => p.includes(a)))

const server = await startServer()
const browser = await launchChromium()
try {
  // ---- 1. one file blocked at a time
  for (const file of DATA_FILES) {
    const { context, page, problems } = await openPage(browser, { theme: 'dark', viewport: DESKTOP })
    let blocked = true
    await page.route(`**/data/${file}.json`, (route) => (blocked ? route.abort() : route.continue()))
    let shells = 0
    for (const route of ROUTES) {
      problems.length = 0
      await gotoRoute(page, server.url, route.hash)
      const h1 = await page.locator('h1').count()
      const crashed = await page.locator('[role="alert"] h1').count() // the error boundary's panel
      if (h1 === 1 && crashed === 0 && unexpected(problems).length === 0) shells += 1
      else failures.push(`${file}.json blocked: ${route.name} did not render cleanly (${unexpected(problems).join('; ') || `h1 ×${h1}`})`)
    }
    expect(shells === ROUTES.length, `${file}.json blocked: all ${ROUTES.length} routes render their shell without a script error`)

    const owner = ROUTES.find((r) => r.name === OWNER[file])
    await gotoRoute(page, server.url, owner.hash)
    const retry = page.getByRole('button', { name: 'Retry' }).first()
    const shown = (await retry.count()) > 0 && (await retry.isVisible())
    expect(shown, `${file}.json blocked: ${owner.name} shows an error state with Retry`)
    await page.screenshot({ path: path.join(outDir, `blocked-${file}-${owner.name}.png`), animations: 'disabled' })
    if (shown) {
      blocked = false
      // Every Retry on the page belongs to the blocked file (the shell may show one too).
      for (let i = 0; i < 6 && (await page.getByRole('button', { name: 'Retry' }).count()) > 0; i++) {
        await page.getByRole('button', { name: 'Retry' }).first().click()
        await settle(page)
      }
      expect((await page.getByRole('button', { name: 'Retry' }).count()) === 0, `${file}.json restored: Retry recovers ${owner.name}`)
    }
    await context.close()
  }

  // ---- 2. producer variants
  const variant = async (name, mocks, checks, viewport = DESKTOP) => {
    const { context, page, problems } = await openPage(browser, { theme: 'dark', viewport })
    for (const [file, body] of Object.entries(mocks)) await page.route(`**/data/${file}.json`, (route) => route.fulfill(json(body)))
    for (const [routeName, check] of Object.entries(checks)) {
      const route = ROUTES.find((r) => r.name === routeName)
      problems.length = 0
      await gotoRoute(page, server.url, route.hash)
      const crashed = await page.locator('[role="alert"] h1').count() // the error boundary's panel
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
      const detail = await check(page)
      await page.screenshot({ path: path.join(outDir, `${name}-${routeName}-${viewport.width}.png`), fullPage: true, animations: 'disabled', style: 'nav.fixed { visibility: hidden !important }' })
      const ok = crashed === 0 && problems.length === 0 && overflow <= 0 && detail === true
      expect(ok, `${name}: ${routeName} at ${viewport.width}px${ok ? '' : ` (${[crashed ? 'crashed' : '', ...problems, overflow > 0 ? `overflow ${overflow}px` : '', detail === true ? '' : String(detail)].filter(Boolean).join('; ')})`}`)
    }
    await context.close()
  }
  const has = (text) => async (page) => ((await page.getByText(text).count()) > 0 ? true : `expected the text ${text}`)
  const all = (...checks) => async (page) => {
    for (const c of checks) {
      const r = await c(page)
      if (r !== true) return r
    }
    return true
  }
  const none = (text) => async (page) => ((await page.getByText(text).count()) === 0 ? true : `did not expect the text ${text}`)

  // `web-export --fast`: no optimiser and no old plan anywhere in performance.json.
  const perf = read('performance')
  const fast = structuredClone(perf)
  const drop = ['optimiser', 'old_plan']
  fast.summary = fast.summary.filter((s) => !drop.includes(s.key))
  for (const block of ['labels', 'growth', 'drawdown', 'yearly']) for (const k of drop) delete fast[block]?.[k]
  await variant('fast-export', { performance: fast }, {
    performance: all(has('Growth of ₹1'), none('Optimiser (no tax rules)')),
    overview: has('Backtest vs index funds'),
  })
  await variant('fast-export', { performance: fast }, { performance: has('Growth of ₹1') }, PHONE)

  const plan = read('plan')
  const paused = {
    ...plan, status: 'PAUSED', rebalance_due: false, orders: [], drivers: {}, risk_contribution: {}, sector_weights: {},
    reasons: ['3 eligible stocks have no close for 2026-12-08 (HDFCBANK.NS, INFY.NS, TCS.NS)', 'Model coefficients moved sharply since the last run (41% changed sign)'],
    checks: { ...plan.checks, missing: ['HDFCBANK.NS', 'INFY.NS', 'TCS.NS'] },
    coefficients: { flips: 0.41, norm_ratio: 1.8, alert: true },
  }
  const pausedChecks = {
    overview: has('Paused'), plan: has('Paused'), universe: has('Universe'), news: has('News and filings'), system: has('System'),
  }
  await variant('plan-paused', { plan: paused }, pausedChecks)
  await variant('plan-paused', { plan: paused }, { overview: has('Paused'), plan: has('Paused') }, PHONE)

  const half = structuredClone(plan)
  half.status = 'HALF-SIZE'
  half.crash_trim = true
  half.holdings_file = true
  half.cash = 61250
  half.last_rebalance = '2026-11-10'
  half.next_rebalance = '2027-02-09'
  half.regime = { ...half.regime, crash_state: true, nifty_vs_200d: -0.062, vol_pctile_3y: 0.97, breadth_50d: 0.21 }
  half.reasons = ['Crash-risk state: NIFTY is below its 200-day average and volatility is in the top 5% of three years']
  half.realized_this_fy = { stcg: 18450, ltcg: 96200 }
  half.tax_ideas = ['Harvest the loss in **IDEA** (−₹4,120 short-term) before 31 Mar', 'LODHA turns long-term on 14 Jan: wait to sell']
  half.orders = half.orders.map((o, i) => ({
    ...o,
    action: ['SELL', 'TRIM', 'ADD', 'BUY', 'HOLD'][i % 5],
    qty: [-o.target_qty, -Math.ceil(o.target_qty / 3), Math.ceil(o.target_qty / 4), o.qty, 0][i % 5],
    target_qty: i % 5 === 0 ? 0 : o.target_qty,
    note: i === 1 ? '**tax cliff: 9 days to long-term**; trimming now costs about ₹2,300 more tax' : i === 2 ? 'Lot of 12 Mar 2026 is short-term' : '',
    flag: i === 2 ? 'HARD_VETO, review before holding: Resignation of the statutory auditor with immediate effect' : i === 3 ? 'Negative filing (flag only): USFDA warning letter for the Unit II facility' : i === 4 ? 'Institutional sale overhang: 0.62% of market cap at a 3.1% discount (flag only)' : o.flag,
  }))
  half.flags = { ...half.flags, 'RELIANCE.NS': 'HARD_VETO, review before holding: SEBI order in the matter of the company 5% price band' }
  half.guardrails = half.guardrails.map((g, i) => (i === 4 ? { ...g, value: '31.2%', pass: false } : g))
  half.checks = { ...half.checks, bands: { 'IDEA.NS': 5 }, surveillance: { 'IDEA.NS': 'ASM stage 1' }, mismatch: ['SAIL.NS'], max_diff: 0.012 }
  const halfChecks = {
    overview: has('Half size'),
    plan: all(has('Half size'), has('Hard veto')),
    universe: has('Universe'),
    news: all(has('News and filings'), has('Hard veto')),
  }
  await variant('plan-half-size', { plan: half }, halfChecks)
  await variant('plan-half-size', { plan: half }, { overview: has('Half size'), plan: has('Half size'), news: has('News and filings') }, PHONE)

  // The sheet never ran: plan.json is only a stub (G14).
  const stub = { generated_at: plan.generated_at, sector_weights: {}, source: plan.source }
  await variant('plan-never-ran', { plan: stub }, {
    overview: has('No sheet yet'), plan: has('Rebalance sheet'), universe: has('Universe'), news: has('News and filings'), system: has('System'),
  })

  const news = read('news')
  await variant('news-empty', { news: { ...news, recent: [], monthly: [] } }, { news: has('News and filings'), overview: has('Latest filings') })
  await variant('news-empty', { news: { ...news, recent: [], monthly: [] } }, { news: has('News and filings') }, PHONE)

  const tracker = read('tracker')
  await variant('tracker-empty', { tracker: { ...tracker, current: {}, comparison: [], live_days: [] } }, { intraday: has('Intraday tracker'), overview: has('Overview') })

  // ---- 3. reduced motion
  {
    const { context, page, problems } = await openPage(browser, { theme: 'dark', viewport: DESKTOP, reducedMotion: true })
    let clean = 0
    const names = new Set()
    for (const route of ROUTES) {
      problems.length = 0
      await page.goto(`${server.url}/${route.hash}`, { waitUntil: 'domcontentloaded' })
      await page.waitForSelector('.qm-reveal', { timeout: 15_000 }).catch(() => {})
      for (const n of await page.evaluate(() => [...document.querySelectorAll('.qm-reveal')].map((el) => getComputedStyle(el).animationName))) names.add(n)
      await settle(page)
      const moved = await page.evaluate(() => [...document.querySelectorAll('.qm-reveal')].filter((el) => getComputedStyle(el).transform !== 'none').length)
      if (problems.length === 0 && moved === 0) clean += 1
      else failures.push(`reduced motion: ${route.name} (${[...problems, moved ? `${moved} elements still transformed` : ''].filter(Boolean).join('; ')})`)
    }
    expect(clean === ROUTES.length, `reduced motion: all ${ROUTES.length} routes render`)
    expect(names.size > 0 && [...names].every((n) => n === 'qm-fade-in'), `reduced motion: entrances use the fade only (animation: ${[...names].join(', ') || 'none found'})`)
    // A sheet must open without sliding.
    await gotoRoute(page, server.url, '#/plan')
    await page.locator('table tbody tr[tabindex="0"]').first().click()
    const dialog = page.getByRole('dialog')
    await dialog.waitFor()
    const duration = await dialog.evaluate((el) => getComputedStyle(el).animationDuration)
    expect(parseFloat(duration) < 0.01, `reduced motion: the "Why" sheet opens without a slide (animation-duration ${duration})`)
    await context.close()
  }

  // ---- 4. unknown route
  {
    const { context, page, problems } = await openPage(browser, { theme: 'dark', viewport: DESKTOP })
    await gotoRoute(page, server.url, '#/no-such-page')
    const title = await page.locator('h1').innerText()
    expect(title === 'Overview' && problems.length === 0, `unknown hash lands on Overview (h1 "${title}")`)
    await context.close()
  }
} finally {
  await browser.close()
  await server.stop()
}

console.log(`\n${results.filter((r) => r.ok).length} of ${results.length} checks passed`)
if (failures.length) {
  console.error(`\n${failures.length} problem(s):`)
  for (const f of failures) console.error(`  ${f}`)
  process.exit(1)
}
