// Bundle budgets (gzip), checked against the files in dist/assets.
//   npm run build && npm run budget
// Entry JS <= 150 KB, the shared Recharts chunk <= 150 KB, every page chunk <= 35 KB, CSS <= 20 KB.
// Also checks that the entry chunk does not contain Recharts (the shell and Overview must not import it).
import { readFileSync, readdirSync } from 'node:fs'
import path from 'node:path'
import { gzipSync } from 'node:zlib'
import { ROOT, ROUTES } from './lib.mjs'

const dir = path.join(ROOT, 'dist', 'assets')
const KB = 1024
const files = readdirSync(dir).filter((f) => f.endsWith('.js') || f.endsWith('.css'))
const gz = (f) => gzipSync(readFileSync(path.join(dir, f))).length
const pages = new Set(ROUTES.map((r) => r.name))

const rows = []
let failed = false
const add = (label, file, budget) => {
  const size = gz(file)
  const ok = size <= budget * KB
  if (!ok) failed = true
  rows.push({ label, file, size, budget, ok })
}
for (const f of files.sort()) {
  const stem = f.replace(/-[\w-]{8}\.(js|css)$/, '')
  if (f.endsWith('.css')) add('CSS', f, 20)
  else if (stem === 'index') add('Entry JS', f, 150)
  else if (stem === 'recharts') add('Recharts chunk', f, 150)
  else if (pages.has(stem)) add(`Page: ${stem}`, f, 35)
}
const others = files.filter((f) => !rows.some((r) => r.file === f))
const otherTotal = others.reduce((s, f) => s + gz(f), 0)

const pad = (s, n) => String(s).padEnd(n)
console.log(`${pad('Chunk', 22)}${pad('gzip', 12)}${pad('budget', 10)}file`)
for (const r of rows) {
  console.log(`${pad(r.label, 22)}${pad(`${(r.size / KB).toFixed(1)} KB`, 12)}${pad(`${r.budget} KB`, 10)}${r.file}${r.ok ? '' : '   OVER BUDGET'}`)
}
console.log(`${pad(`Shared (${others.length} files)`, 22)}${pad(`${(otherTotal / KB).toFixed(1)} KB`, 12)}${pad('n/a', 10)}${others.map((f) => f.replace(/-[\w-]{8}\.js$/, '')).join(', ')}`)

const entry = rows.find((r) => r.label === 'Entry JS')
if (!entry) {
  console.error('\nNo entry chunk found in dist/assets. Run `npm run build` first.')
  process.exit(1)
}
const entrySrc = readFileSync(path.join(dir, entry.file), 'utf8')
if (/recharts-wrapper|CartesianGrid/.test(entrySrc)) {
  console.error('\nThe entry chunk contains Recharts: the shell or the Overview page imports @/components/charts/recharts.')
  failed = true
} else {
  console.log('\nThe entry chunk does not contain Recharts.')
}
if (failed) {
  console.error('A budget is exceeded.')
  process.exit(1)
}
console.log('All budgets met.')
