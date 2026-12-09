// Resilience runs: what the site does when the data is missing, odd or older than the code, when a
// visitor arrives by an old link, prefers less motion, or imports a tradebook.
//   npm run build && npm run resilience
// 1. Each JSON file blocked in turn: every view still renders its shell; the view that owns the file
//    shows a designed error state with Retry; Retry recovers once the file is reachable again.
// 2. Producer variants served in place of the real files: an export from before the redesign (no
//    mode, gate, timing, point-in-time block, active rules, filing groups or upload folder), live
//    mode, a `--fast` performance.json, a PAUSED sheet, a HALF-SIZE sheet with a hard veto, a sheet
//    that never ran, an empty news ledger, an empty tracker.
// 3. The eight-page site's hashes (#/plan, #/news, …) land on the right page and tab.
// 4. The theme: light unless a choice was stored.
// 5. Tradebook import: preview, the one PUT (name, folder, body), the server's refusals, and the
//    proof that nothing else on the site writes.
// 6. prefers-reduced-motion: entrances fade only (no translate).
// 7. An unknown hash lands on Today.
// Screenshots of the states go to screenshots/resilience/. Exits non-zero on any failed expectation.
import { mkdirSync, readFileSync } from 'node:fs'
import path from 'node:path'
import { DATA_FILES, LEGACY, ROOT, ROUTES, gotoRoute, launchChromium, openPage, settle, startServer } from './lib.mjs'

const outDir = path.join(ROOT, 'screenshots', 'resilience')
mkdirSync(outDir, { recursive: true })
const DESKTOP = { width: 1440, height: 900 }
const PHONE = { width: 390, height: 844 }
const read = (name) => JSON.parse(readFileSync(path.join(ROOT, 'dist', 'data', `${name}.json`), 'utf8'))
const json = (body) => ({ status: 200, contentType: 'application/json', body: JSON.stringify(body) })

/** The view whose main content is the file (it must show the error state with Retry). */
const OWNER = { meta: 'system', plan: 'today', universe: 'universe', performance: 'evidence', research: 'evidence-research', tracker: 'signals', news: 'signals-news' }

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
    const { context, page, problems } = await openPage(browser, { theme: 'light', viewport: DESKTOP })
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
    expect(shells === ROUTES.length, `${file}.json blocked: all ${ROUTES.length} views render their shell without a script error`)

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
    const { context, page, problems } = await openPage(browser, { theme: 'light', viewport })
    for (const [file, body] of Object.entries(mocks)) await page.route(`**/data/${file}.json`, (route) => route.fulfill(json(body)))
    for (const [routeName, check] of Object.entries(checks)) {
      const route = ROUTES.find((r) => r.name === routeName)
      problems.length = 0
      await gotoRoute(page, server.url, route.hash)
      const crashed = await page.locator('[role="alert"] h1').count() // the error boundary's panel
      const detail = await check(page)
      await settle(page)
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
      await page.screenshot({ path: path.join(outDir, `${name}-${routeName}-${viewport.width}.png`), fullPage: true, animations: 'disabled', style: 'nav.fixed { visibility: hidden !important }' })
      const ok = crashed === 0 && problems.length === 0 && overflow <= 0 && detail === true
      expect(ok, `${name}: ${routeName} at ${viewport.width}px${ok ? '' : ` (${[crashed ? 'crashed' : '', ...problems, overflow > 0 ? `overflow ${overflow}px` : '', detail === true ? '' : String(detail)].filter(Boolean).join('; ')})`}`)
    }
    await context.close()
  }
  const has = (text) => async (page) => ((await page.getByText(text).count()) > 0 ? true : `expected the text ${text}`)
  const none = (text) => async (page) => ((await page.getByText(text).count()) === 0 ? true : `did not expect the text ${text}`)
  const noRole = (role, name) => async (page) => ((await page.getByRole(role, { name }).count()) === 0 ? true : `did not expect a ${role} named ${name}`)
  const hasRole = (role, name) => async (page) => ((await page.getByRole(role, { name }).count()) > 0 ? true : `expected a ${role} named ${name}`)
  const all = (...checks) => async (page) => {
    for (const c of checks) {
      const r = await c(page)
      if (r !== true) return r
    }
    return true
  }
  /** Runs a step (a click, say), lets the page settle, then carries on with the checks. */
  const then = (step, ...checks) => async (page) => {
    try { await step(page) } catch (e) { return `could not ${String(e.message).split('\n')[0]}` }
    await settle(page)
    return all(...checks)(page)
  }
  const survivorView = (page) => page.getByRole('radio', { name: /survivor view/ }).click({ timeout: 5000 })

  const plan = read('plan')
  const meta = read('meta')
  const perf = read('performance')
  const research = read('research')
  const news = read('news')
  const tracker = read('tracker')

  // An export written before the redesign: none of the new fields anywhere. Every page must fall
  // back to what the old file can honestly say, and the mode must still read as research.
  const oldPlan = structuredClone(plan)
  for (const k of ['mode', 'mode_reason', 'default_allocation', 'gate']) delete oldPlan[k]
  oldPlan.orders = oldPlan.orders.map(({ timing: _timing, ...o }) => o)
  const oldMeta = structuredClone(meta)
  delete oldMeta.trades_sync
  const oldPerf = structuredClone(perf)
  delete oldPerf.pit
  const oldResearch = structuredClone(research)
  delete oldResearch.active_rules
  const oldNews = { ...news, recent: news.recent.map(({ group: _g, primary: _p, related: _r, ...f }) => f) }
  const old = { plan: oldPlan, meta: oldMeta, performance: oldPerf, research: oldResearch, news: oldNews }
  await variant('old-export', old, {
    today: all(has('Research (paper)'), has('paper-tracked for research'), none('Import tradebook'), none('Recent imports'), has('No holdings yet.')),
    evidence: all(has("Today's list (survivor view)"), has('no point-in-time block yet'), has('Growth of ₹1'), noRole('radio', /Point-in-time/)),
    'evidence-research': all(noRole('heading', 'What is running'), has('Adopted (6)'), has('Rejected and flag-only experiments')),
    'signals-news': all(has('In plan & actionable'), none('related filing')),
    system: has('System'),
  })
  await variant('old-export', old, { today: has('Research (paper)'), evidence: has('Growth of ₹1'), 'signals-news': has('In plan & actionable') }, PHONE)
  // The point-in-time block can also arrive as an explicit null.
  await variant('pit-null', { performance: { ...oldPerf, pit: null } }, { evidence: all(has("Today's list (survivor view)"), has('Growth of ₹1')) })

  // The current files: the point-in-time view first, the survivor view one click away.
  await variant('current-export', {}, {
    today: all(has('Research (paper)'), has('Import tradebook'), has('Recent imports'), has('Wait for the afternoon'), has('Trend helps')),
    evidence: all(hasRole('radio', /Point-in-time/), none('Survivor view: these numbers are too good'), then(survivorView, has('Survivor view: these numbers are too good'), has('Since a real Momentum 30 ETF has traded'))),
    'evidence-research': all(hasRole('heading', 'What is running'), has('Adopted (6)')),
    'signals-news': has('related'),
  })

  // The engine passes its gate one day: the mode turns live, and only then.
  const live = structuredClone(plan)
  live.mode = 'live'
  live.mode_reason = 'The 3-month engine beat a Momentum 30 fund on the point-in-time universe after tax.'
  live.gate = { ...live.gate, passed: true, engine_after_tax: 0.221, gate_after_tax: 0.204 }
  live.holdings_file = true
  await variant('mode-live', { plan: live }, { today: all(has('Mode:'), has('Live'), has('The engine passed its gate'), none('paper-tracked for research'), none('Paper orders'), none('No holdings yet.')) })
  // Anything that is not the word "live" reads as research.
  await variant('mode-unknown', { plan: { ...plan, mode: 'LIVE-ISH' } }, { today: all(has('Research (paper)'), has('paper-tracked for research')) })

  // `web-export --fast`: no optimiser and no old plan anywhere in performance.json.
  const fast = structuredClone(perf)
  const drop = ['optimiser', 'old_plan']
  fast.summary = fast.summary.filter((s) => !drop.includes(s.key))
  for (const block of ['labels', 'growth', 'drawdown', 'yearly']) for (const k of drop) delete fast[block]?.[k]
  await variant('fast-export', { performance: fast }, {
    evidence: then(survivorView, has('Growth of ₹1'), none('Optimiser (no tax rules)')),
  })
  await variant('fast-export', { performance: fast }, { evidence: has('Growth of ₹1') }, PHONE)

  const paused = {
    ...plan, status: 'PAUSED', rebalance_due: false, orders: [], drivers: {}, risk_contribution: {}, sector_weights: {},
    reasons: ['3 eligible stocks have no close for 2026-12-08 (HDFCBANK.NS, INFY.NS, TCS.NS)', 'Model coefficients moved sharply since the last run (41% changed sign)'],
    checks: { ...plan.checks, missing: ['HDFCBANK.NS', 'INFY.NS', 'TCS.NS'] },
    coefficients: { flips: 0.41, norm_ratio: 1.8, alert: true },
  }
  const pausedToday = all(has('Paused'), has('The sheet is paused: no changes today'), has('3/5 pass'))
  await variant('plan-paused', { plan: paused }, {
    today: pausedToday, universe: has('Universe'), 'signals-news': has('Live signals'), system: has('System'),
  })
  await variant('plan-paused', { plan: paused }, { today: pausedToday }, PHONE)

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
  const halfToday = all(has('Half size'), has('Crash-risk'), has('6/7 pass'), has('Hard veto'), none('No holdings yet.'))
  await variant('plan-half-size', { plan: half }, {
    today: halfToday,
    universe: has('Universe'),
    'signals-news': all(has('Live signals'), has('Hard veto')),
  })
  await variant('plan-half-size', { plan: half }, { today: halfToday, 'signals-news': has('Live signals') }, PHONE)

  // The sheet never ran: plan.json is only a stub (G14).
  const stub = { generated_at: plan.generated_at, sector_weights: {}, source: plan.source }
  await variant('plan-never-ran', { plan: stub }, {
    today: has('No sheet yet'), universe: has('Universe'), 'signals-news': has('Live signals'), system: has('System'),
  })

  await variant('news-empty', { news: { ...news, recent: [], monthly: [] } }, { 'signals-news': has('No filings recorded yet') })
  await variant('news-empty', { news: { ...news, recent: [], monthly: [] } }, { 'signals-news': has('No filings recorded yet') }, PHONE)

  await variant('tracker-empty', { tracker: { ...tracker, current: {}, comparison: [], live_days: [] } }, { signals: has('Live signals'), today: has('Today') })

  // ---- 3. old links
  {
    const { context, page, problems } = await openPage(browser, { theme: 'light', viewport: DESKTOP })
    for (const old of LEGACY) {
      problems.length = 0
      await gotoRoute(page, server.url, old.hash)
      const hash = await page.evaluate(() => location.hash)
      const h1 = await page.locator('h1').innerText()
      const tab = old.tab ? await page.locator('[role="tab"][aria-selected="true"]').innerText().catch(() => '') : null
      let ok = hash === old.lands && h1 === old.h1 && (old.tab ? tab.trim() === old.tab : true) && problems.length === 0
      let extra = ''
      if (old.hash === '#/plan') {
        // The old Plan page was the orders: they must be in view, not just somewhere on the page.
        const top = await page.locator('#orders').evaluate((el) => el.getBoundingClientRect().top)
        ok = ok && top >= 0 && top < 200
        extra = `, orders ${Math.round(top)}px from the top`
      }
      expect(ok, `old link ${old.hash} lands on ${old.lands} (h1 "${h1}"${old.tab ? `, tab "${String(tab).trim()}"` : ''}${extra}${hash === old.lands ? '' : `; hash is ${hash}`})`)
    }
    // Tabs are part of the address: switching one changes the hash and keeps the focus on the tab.
    await gotoRoute(page, server.url, '#/evidence')
    await page.getByRole('tab', { name: 'Research' }).click()
    await settle(page)
    const after = await page.evaluate(() => ({ hash: location.hash, focus: document.activeElement?.getAttribute('role'), title: document.title }))
    expect(after.hash === '#/evidence/research' && after.focus === 'tab' && after.title.startsWith('Research'), `a tab is an address: clicking Research gives ${after.hash}, focus stays on the ${after.focus}, title "${after.title}"`)
    await page.goBack()
    await settle(page)
    const back = await page.locator('[role="tab"][aria-selected="true"]').innerText()
    expect(back.trim() === 'Performance', `the back button returns to the Performance tab (selected: "${back.trim()}")`)
    await context.close()
  }

  // ---- 4. theme
  {
    const fresh = await browser.newContext({ viewport: DESKTOP })
    const page = await fresh.newPage()
    await page.goto(`${server.url}/#/`, { waitUntil: 'networkidle' })
    const first = await page.evaluate(() => ({ theme: document.documentElement.dataset.theme, stored: localStorage.getItem('qm-theme'), scheme: getComputedStyle(document.documentElement).colorScheme }))
    expect(first.theme === 'light' && first.stored === null && first.scheme === 'light', `a first visit is light (theme "${first.theme}", nothing stored)`)
    await page.getByRole('button', { name: 'Switch to dark theme' }).click()
    await page.reload({ waitUntil: 'networkidle' })
    const second = await page.evaluate(() => ({ theme: document.documentElement.dataset.theme, stored: localStorage.getItem('qm-theme') }))
    expect(second.theme === 'dark' && second.stored === 'dark', `the toggle's choice is kept across a reload (theme "${second.theme}")`)
    await fresh.close()
  }

  // ---- 5. tradebook import
  {
    const { context, page, problems } = await openPage(browser, { theme: 'light', viewport: DESKTOP })
    const writes = []
    let answer = { status: 201, body: '' }
    await page.clock.install() // time still runs; it can also be wound forward to reach the re-read a minute after an import
    page.on('request', (r) => { if (r.method() !== 'GET') writes.push({ method: r.method(), url: r.url(), body: r.postData() }) })
    await page.route('**/upload/trades/**', (route) => route.fulfill(answer))
    const CSV = 'symbol,trade_date,trade_type,quantity,price\nSONACOMS,2026-12-09,buy,39,977.70\nTECHM,2026-12-09,buy,30,958.45\n'
    const file = (name, text, mimeType = 'text/csv') => ({ name, mimeType, buffer: Buffer.from(text) })
    const zoneInput = page.locator('[data-dropzone] input[type="file"]').first()
    const dialog = page.getByRole('dialog', { name: 'Import tradebook' })
    const send = dialog.getByRole('button', { name: /Send to the server|Try again/ })

    // Every view once, to prove that loading the site sends nothing but GETs.
    for (const route of ROUTES) await gotoRoute(page, server.url, route.hash)
    expect(writes.length === 0, `loading all ${ROUTES.length} views sends no write (${writes.length} non-GET requests)`)

    await gotoRoute(page, server.url, '#/')
    await zoneInput.setInputFiles(file('Trade Book (FY 26-27).csv', CSV))
    await dialog.waitFor()
    const previewOk = (await dialog.getByText('trades found').count()) === 1 && (await dialog.getByText('trade_date').count()) >= 1 && (await dialog.getByText('trade_type').count()) >= 1
    expect(previewOk && writes.length === 0, 'a CSV is read in the browser: "2 trades found" with the five columns, and nothing is sent before the confirm')
    await page.screenshot({ path: path.join(outDir, 'import-preview.png'), animations: 'disabled' })
    await send.click()
    await dialog.getByText('Received.').waitFor({ timeout: 5000 })
    const put = writes[0]
    const base = new URL(server.url)
    const name = put ? decodeURIComponent(new URL(put.url).pathname.split('/').pop()) : ''
    expect(
      writes.length === 1 && put.method === 'PUT' && new URL(put.url).origin === base.origin &&
      new URL(put.url).pathname === `/upload/trades/${name}` && /^web-\d{8}-\d{6}-Trade-Book-FY-26-27\.csv$/.test(name) && name.length <= 80 && put.body === CSV,
      `confirm sends one PUT of the file to upload/trades/ under a safe name (${put ? `${put.method} …/${name}` : 'no request'})`,
    )
    expect((await dialog.getByText('It is applied to your holdings within 10 minutes and this page refreshes after it.').count()) === 1, 'success says the file was received and when it is applied')
    await page.screenshot({ path: path.join(outDir, 'import-received.png'), animations: 'disabled' })
    // "This page refreshes after it": a minute later the daily files are read again, quietly.
    const reread = Promise.all(['meta', 'plan'].map((f) => page.waitForResponse((r) => r.url().includes(`/data/${f}.json`), { timeout: 5000 }))).then(() => true, () => false)
    await page.clock.fastForward(61_000)
    const refreshed = await reread
    await page.waitForTimeout(250)
    expect(refreshed && (await dialog.getByText('Received.').count()) === 1 && writes.length === 1, 'a minute after an import the site re-reads meta.json and plan.json; the "Received" message stays and nothing is sent twice')
    await dialog.getByRole('button', { name: 'Done' }).click()

    // Missing columns: said in plain words, and the send button stays off.
    writes.length = 0
    await zoneInput.setInputFiles(file('positions.csv', 'Symbol,Quantity,Price\nSONACOMS,39,977.70\n'))
    await dialog.waitFor()
    const alertText = await dialog.getByRole('alert').first().innerText()
    expect(/no column for the trade date and buy or sell/.test(alertText) && (await send.isDisabled()) && writes.length === 0, `a CSV without the needed columns is refused in plain words and cannot be sent ("${alertText.slice(0, 70)}…")`)
    await page.screenshot({ path: path.join(outDir, 'import-missing-columns.png'), animations: 'disabled' })

    // Wrong type and too large: refused before reading.
    await dialog.getByRole('button', { name: 'Choose another file' }).click()
    await dialog.locator('input[type="file"]').setInputFiles(file('trades.xlsx', 'PK', 'application/vnd.ms-excel'))
    const typeText = await dialog.getByRole('alert').first().innerText()
    await dialog.getByRole('button', { name: 'Choose another file' }).click()
    await dialog.locator('input[type="file"]').setInputFiles(file('big.csv', `date,symbol,side,qty,price\n${'2026-12-09,SONACOMS,buy,1,977.70\n'.repeat(70_000)}`))
    const sizeText = await dialog.getByRole('alert').first().innerText()
    expect(/Only \.csv or \.pdf/.test(typeText) && /limit is 2 MB/.test(sizeText) && writes.length === 0, 'a wrong file type and a file over the size limit are refused before anything is sent')

    // A PDF has no preview but can be sent; the server's refusal is shown as it came.
    await dialog.getByRole('button', { name: 'Choose another file' }).click()
    await dialog.locator('input[type="file"]').setInputFiles(file('contract_note.pdf', '%PDF-1.4 test', 'application/pdf'))
    answer = { status: 413, body: 'too large' }
    await send.click()
    await dialog.getByText(/HTTP 413/).waitFor({ timeout: 5000 })
    const failedPut = writes[0]
    expect(writes.length === 1 && failedPut.method === 'PUT' && /\/upload\/trades\/web-\d{8}-\d{6}-contract_note\.pdf$/.test(new URL(failedPut.url).pathname) && (await dialog.getByText('Received.').count()) === 0, 'a PDF is sent without a preview, and an HTTP error from the server is shown (HTTP 413)')
    await page.screenshot({ path: path.join(outDir, 'import-http-error.png'), animations: 'disabled' })
    await page.keyboard.press('Escape')

    // Drag and drop on the note opens the same preview.
    await page.evaluate((csv) => {
      const zone = document.querySelector('[data-dropzone]')
      const dt = new DataTransfer()
      dt.items.add(new File([csv], 'dropped.csv', { type: 'text/csv' }))
      for (const type of ['dragenter', 'dragover', 'drop']) zone.dispatchEvent(new DragEvent(type, { bubbles: true, cancelable: true, dataTransfer: dt }))
    }, CSV)
    await dialog.waitFor()
    expect((await dialog.getByText('dropped.csv').count()) >= 1 && (await dialog.getByText('trades found').count()) === 1, 'a file dropped on the "no holdings yet" note opens the same preview')
    expect((await dialog.getByText('contract_note.pdf').count()) >= 1 && (await dialog.getByText('Failed').count()) >= 1, 'the import sheet lists the recent imports, failed ones with their reason')
    expect(unexpected(problems, ['413']).length === 0, `the import flow raises no script error (${unexpected(problems, ['413']).join('; ') || 'none'})`)
    await context.close()

    // The phone has the same flow in a bottom sheet.
    const phone = await openPage(browser, { theme: 'light', viewport: PHONE })
    await phone.page.route('**/upload/trades/**', (route) => route.fulfill({ status: 201, body: '' }))
    await gotoRoute(phone.page, server.url, '#/')
    await phone.page.locator('[data-dropzone] input[type="file"]').first().setInputFiles(file('tradebook.csv', CSV))
    const sheet = phone.page.getByRole('dialog', { name: 'Import tradebook' })
    await sheet.waitFor()
    await settle(phone.page)
    const overflow = await phone.page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
    await phone.page.screenshot({ path: path.join(outDir, 'import-preview-390.png'), animations: 'disabled' })
    await sheet.getByRole('button', { name: 'Send to the server' }).click()
    await sheet.getByText('Received.').waitFor({ timeout: 5000 })
    expect(overflow <= 0 && phone.problems.length === 0, `the import works at ${PHONE.width}px with no overflow`)
    await phone.context.close()
  }

  // ---- 6. reduced motion
  {
    const { context, page, problems } = await openPage(browser, { theme: 'light', viewport: DESKTOP, reducedMotion: true })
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
    expect(clean === ROUTES.length, `reduced motion: all ${ROUTES.length} views render`)
    expect(names.size > 0 && [...names].every((n) => n === 'qm-fade-in'), `reduced motion: entrances use the fade only (animation: ${[...names].join(', ') || 'none found'})`)
    // A sheet must open without sliding.
    await gotoRoute(page, server.url, '#/')
    await page.locator('table tbody tr[tabindex="0"]').first().click()
    const dialog = page.getByRole('dialog')
    await dialog.waitFor()
    const duration = await dialog.evaluate((el) => getComputedStyle(el).animationDuration)
    expect(parseFloat(duration) < 0.01, `reduced motion: the order sheet opens without a slide (animation-duration ${duration})`)
    await context.close()
  }

  // ---- 7. unknown route
  {
    const { context, page, problems } = await openPage(browser, { theme: 'light', viewport: DESKTOP })
    await gotoRoute(page, server.url, '#/no-such-page')
    const title = await page.locator('h1').innerText()
    expect(title === 'Today' && problems.length === 0, `unknown hash lands on Today (h1 "${title}")`)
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
