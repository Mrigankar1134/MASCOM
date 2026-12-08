// Shared helpers for the QA scripts (screenshots.mjs, a11y.mjs, resilience.mjs).
import { spawn, execSync } from 'node:child_process'
import { existsSync } from 'node:fs'
import { createRequire } from 'node:module'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

export const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')

export const ROUTES = [
  { name: 'overview', hash: '#/' },
  { name: 'plan', hash: '#/plan' },
  { name: 'universe', hash: '#/universe' },
  { name: 'performance', hash: '#/performance' },
  { name: 'research', hash: '#/research' },
  { name: 'intraday', hash: '#/intraday' },
  { name: 'news', hash: '#/news' },
  { name: 'system', hash: '#/system' },
]
export const VIEWPORTS = [
  { width: 1440, height: 900 },
  { width: 390, height: 844 },
]
export const THEMES = ['dark', 'light']
export const DATA_FILES = ['meta', 'plan', 'universe', 'performance', 'research', 'tracker', 'news']

/**
 * Launches Chromium with Playwright's default launch. The project's own `playwright` is tried first;
 * if its browser build is not installed (CI images often carry the browsers of a global install
 * instead), the globally installed `playwright` is used. Nothing is downloaded.
 */
export async function launchChromium() {
  const require = createRequire(import.meta.url)
  const candidates = [() => require('playwright')]
  const globalRoots = [process.env.NODE_PATH, safe(() => execSync('npm root -g', { encoding: 'utf8' }).trim())]
    .flatMap((p) => (p ? p.split(path.delimiter) : []))
  for (const dir of globalRoots) {
    const p = path.join(dir, 'playwright')
    if (existsSync(p)) candidates.push(() => require(p))
  }
  let lastError
  for (const load of candidates) {
    try {
      const { chromium } = load()
      return await chromium.launch()
    } catch (e) {
      lastError = e
    }
  }
  throw new Error(`Could not launch Chromium with any installed Playwright.\n${lastError?.message ?? ''}`)
}

function safe(fn) {
  try { return fn() } catch { return undefined }
}

/**
 * The site under test. QM_URL points at a server that is already running (for example `npm run dev`);
 * otherwise `vite preview` serves dist/ on PORT (default 4173) for the length of the run.
 */
export async function startServer() {
  if (process.env.QM_URL) return { url: process.env.QM_URL.replace(/\/+$/, ''), stop: async () => {} }
  if (!existsSync(path.join(ROOT, 'dist', 'index.html'))) {
    throw new Error('dist/ is missing. Run `npm run build` first.')
  }
  const port = Number(process.env.PORT ?? 4173)
  const child = spawn(
    process.execPath,
    [path.join(ROOT, 'node_modules', 'vite', 'bin', 'vite.js'), 'preview', '--port', String(port), '--strictPort', '--host', '127.0.0.1'],
    { cwd: ROOT, stdio: ['ignore', 'pipe', 'pipe'] },
  )
  let log = ''
  child.stdout.on('data', (d) => { log += d })
  child.stderr.on('data', (d) => { log += d })
  const url = `http://127.0.0.1:${port}`
  const deadline = Date.now() + 20_000
  for (;;) {
    if (child.exitCode != null) throw new Error(`vite preview exited (${child.exitCode}).\n${log}`)
    try {
      const r = await fetch(`${url}/index.html`)
      if (r.ok) break
    } catch { /* not up yet */ }
    if (Date.now() > deadline) { child.kill(); throw new Error(`vite preview did not start on ${url}.\n${log}`) }
    await new Promise((r) => setTimeout(r, 150))
  }
  return { url, stop: async () => { child.kill() } }
}

/** A page with the theme chosen before first paint, and every console error and failed request recorded. */
export async function openPage(browser, { theme, viewport, reducedMotion = false }) {
  const context = await browser.newContext({
    viewport,
    deviceScaleFactor: 1,
    locale: 'en-IN',
    timezoneId: 'Asia/Kolkata',
    reducedMotion: reducedMotion ? 'reduce' : 'no-preference',
    isMobile: viewport.width < 600,
    hasTouch: viewport.width < 600,
  })
  await context.addInitScript((t) => {
    try { localStorage.setItem('qm-theme', t) } catch { /* ignore */ }
  }, theme)
  const page = await context.newPage()
  const problems = []
  page.on('console', (m) => { if (m.type() === 'error') problems.push(`console error: ${m.text()}`) })
  page.on('pageerror', (e) => problems.push(`page error: ${e.message}`))
  page.on('requestfailed', (r) => problems.push(`request failed: ${r.url()} (${r.failure()?.errorText ?? 'unknown'})`))
  page.on('response', (r) => { if (r.status() >= 400) problems.push(`HTTP ${r.status()}: ${r.url()}`) })
  return { context, page, problems }
}

/** Navigates to a hash route and waits until every loader has finished and the fonts are in. */
export async function gotoRoute(page, url, hash) {
  await page.goto(`${url}/${hash}`, { waitUntil: 'networkidle' })
  await settle(page)
}

export async function settle(page) {
  await page.waitForFunction(() => !document.querySelector('[data-loading]'), null, { timeout: 15_000 })
  await page.evaluate(() => document.fonts.ready)
  await page.waitForTimeout(150) // chart measurement (ResizeObserver) and the first frame of entrances
  // Entrance motion is staggered: wait for every finite animation, so nothing is measured half-faded.
  await page.evaluate(() =>
    Promise.race([
      Promise.allSettled(
        document.getAnimations()
          .filter((a) => a.effect?.getComputedTiming().iterations !== Infinity)
          .map((a) => a.finished),
      ),
      new Promise((resolve) => setTimeout(resolve, 3000)),
    ]),
  )
  await page.waitForTimeout(100)
}

export function label(theme, viewport, name) {
  return `${theme}-${viewport.width}-${name}`
}
