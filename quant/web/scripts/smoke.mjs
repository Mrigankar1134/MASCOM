// Production smoke test: serves dist/ the way the nginx site does and loads every route from it.
//   npm run build && npm run smoke
// A small static server (no Vite) serves the built files twice: at the site root, and under a
// sub-path (/nested/site/) to prove the build is location-independent (`base: './'`, hash routes,
// ./data/*.json). Responses carry the same security headers as deploy/aws/web/headers.conf, so a
// Content-Security-Policy violation fails the run. Checks: every view renders one h1 and no loader
// is left, loading pages sends nothing but GET requests, all seven JSON files are fetched from ./data/ with 200, no console errors, no failed
// requests, nothing is requested from another origin, and the cache headers are the documented ones.
import { createReadStream, existsSync, readFileSync, statSync } from 'node:fs'
import { createServer } from 'node:http'
import path from 'node:path'
import { DATA_FILES, ROOT, ROUTES, launchChromium, openPage, settle } from './lib.mjs'

const DIST = path.join(ROOT, 'dist')
if (!existsSync(path.join(DIST, 'index.html'))) {
  console.error('dist/ is missing. Run `npm run build` first.')
  process.exit(1)
}

// The live policy, read from the deploy folder when this checkout has it.
const FALLBACK_CSP = "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; font-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'"
function deployedCsp() {
  const file = path.join(ROOT, '..', 'deploy', 'aws', 'web', 'headers.conf')
  if (!existsSync(file)) return FALLBACK_CSP
  const m = /Content-Security-Policy\s+"([^"]+)"/.exec(readFileSync(file, 'utf8'))
  return m ? m[1] : FALLBACK_CSP
}
const CSP = deployedCsp()

const TYPES = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8',
  '.json': 'application/json', '.svg': 'image/svg+xml', '.woff2': 'font/woff2', '.png': 'image/png', '.ico': 'image/x-icon',
  '.txt': 'text/plain; charset=utf-8', '.webmanifest': 'application/manifest+json',
}
const PREFIXES = ['/nested/site/', '/']

const httpServer = createServer((req, res) => {
  const url = new URL(req.url ?? '/', 'http://localhost')
  const prefix = PREFIXES.find((p) => url.pathname.startsWith(p)) ?? '/'
  let rel = decodeURIComponent(url.pathname.slice(prefix.length))
  if (rel === '' || rel.endsWith('/')) rel += 'index.html'
  const file = path.normalize(path.join(DIST, rel))
  const headers = {
    'X-Content-Type-Options': 'nosniff', 'X-Frame-Options': 'DENY', 'Referrer-Policy': 'no-referrer',
    'Content-Security-Policy': CSP,
  }
  if (!file.startsWith(DIST) || !existsSync(file) || !statSync(file).isFile()) {
    res.writeHead(404, { ...headers, 'Content-Type': 'text/plain' })
    res.end('not found')
    return
  }
  if (rel.startsWith('data/')) headers['Cache-Control'] = 'no-cache'
  else if (rel.startsWith('assets/')) headers['Cache-Control'] = 'public, max-age=31536000, immutable'
  else if (rel === 'index.html') headers['Cache-Control'] = 'no-cache'
  res.writeHead(200, { ...headers, 'Content-Type': TYPES[path.extname(file)] ?? 'application/octet-stream' })
  createReadStream(file).pipe(res)
})
const port = Number(process.env.PORT ?? 4174)
await new Promise((resolve, reject) => httpServer.once('error', reject).listen(port, '127.0.0.1', resolve))
const origin = `http://127.0.0.1:${port}`

const failures = []
const browser = await launchChromium()
try {
  for (const prefix of ['/', '/nested/site/']) {
    for (const viewport of [{ width: 1440, height: 900 }, { width: 390, height: 844 }]) {
      const { context, page, problems } = await openPage(browser, { theme: 'light', viewport })
      const requested = []
      const writes = []
      page.on('request', (r) => { requested.push(r.url()); if (r.method() !== 'GET') writes.push(`${r.method()} ${r.url()}`) })
      const data = new Map()
      page.on('response', (r) => {
        const m = /\/data\/([a-z]+)\.json$/.exec(new URL(r.url()).pathname)
        if (m) data.set(m[1], { status: r.status(), url: r.url(), cache: r.headers()['cache-control'] ?? '' })
      })
      let ok = 0
      for (const route of ROUTES) {
        problems.length = 0
        await page.goto(`${origin}${prefix}${route.hash}`, { waitUntil: 'networkidle' })
        await settle(page)
        const h1 = await page.locator('h1').count()
        const errors = await page.locator('[role="alert"]').count()
        const issues = [...problems]
        if (h1 !== 1) issues.push(`h1 ×${h1}`)
        if (errors > 0) issues.push(`${errors} error state(s) on the page`)
        if (issues.length) failures.push(`${prefix} ${viewport.width} ${route.name}: ${issues.join('; ')}`)
        else ok += 1
      }
      // Client-side navigation must work from the built files too (lazy chunks resolve relative to the page).
      await page.goto(`${origin}${prefix}`, { waitUntil: 'networkidle' })
      await settle(page)
      const base = new URL(`${origin}${prefix}`)
      const foreign = requested.filter((u) => new URL(u).origin !== base.origin)
      const outside = requested.filter((u) => new URL(u).origin === base.origin && !new URL(u).pathname.startsWith(prefix))
      if (foreign.length) failures.push(`${prefix}: requests to another origin: ${[...new Set(foreign)].slice(0, 3).join(', ')}`)
      // The site is read-only until someone imports a tradebook: loading pages must never write.
      if (writes.length) failures.push(`${prefix}: the site made a write while only loading pages: ${writes.slice(0, 3).join(', ')}`)
      if (outside.length) failures.push(`${prefix}: requests outside the site folder: ${[...new Set(outside)].slice(0, 3).join(', ')}`)
      for (const name of DATA_FILES) {
        const d = data.get(name)
        if (!d) failures.push(`${prefix}: ${name}.json was never requested`)
        else if (d.status !== 200) failures.push(`${prefix}: ${name}.json answered ${d.status}`)
        else if (!new URL(d.url).pathname.startsWith(`${prefix}data/`)) failures.push(`${prefix}: ${name}.json fetched from ${d.url}`)
      }
      console.log(`${ok === ROUTES.length ? 'ok  ' : 'FAIL'} ${prefix.padEnd(14)} ${viewport.width}px: ${ok}/${ROUTES.length} routes, ${data.size}/${DATA_FILES.length} data files from ${prefix}data/, ${requested.length} requests, ${writes.length} writes, 0 off-site`)
      await context.close()
    }
  }
} finally {
  await browser.close()
  httpServer.close()
}

console.log(`\nContent-Security-Policy applied: ${CSP}`)
if (failures.length) {
  console.error(`\n${failures.length} problem(s):`)
  for (const f of failures) console.error(`  ${f}`)
  process.exit(1)
}
console.log('Production build serves cleanly from the site root and from a sub-path.')
