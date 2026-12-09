// Layout and keyboard audit, the parts of the review a script can do.
//   npm run build && npm run audit
// 1. No horizontal page scroll at 360, 375, 390, 768, 1024, 1280 and 1440px, in every route.
// 2. Phone tap targets: the tappable area of every visible control is at least 40 x 40px (the `tap`
//    utility's hit area counts). Links inside running text are exempt, as in WCAG 2.5.8.
// 3. Keyboard: tabbing through each page always lands on an element with a visible focus ring,
//    and never gets stuck.
// 4. Text is not clipped: no element with hidden overflow cuts its own text without an ellipsis or a title.
// Findings under 2 and 4 are printed for review; 1 and 3 fail the run.
import { ROUTES, gotoRoute, launchChromium, openPage, startServer } from './lib.mjs'

const WIDTHS = [360, 375, 390, 768, 1024, 1280, 1440]
const failures = []
const notes = []
const server = await startServer()
const browser = await launchChromium()
try {
  // ---- 1. overflow
  for (const width of WIDTHS) {
    const { context, page } = await openPage(browser, { theme: 'light', viewport: { width, height: 900 } })
    const bad = []
    for (const route of ROUTES) {
      await gotoRoute(page, server.url, route.hash)
      const over = await page.evaluate(() => {
        const root = document.documentElement
        const extra = root.scrollWidth - root.clientWidth
        if (extra <= 0) return null
        // Name the widest offender to make the fix obvious.
        let worst = null
        for (const el of document.querySelectorAll('body *')) {
          const r = el.getBoundingClientRect()
          if (r.right > root.clientWidth + 1 && (!worst || r.right > worst.right)) {
            let scrolled = false
            for (let p = el.parentElement; p && p !== document.body; p = p.parentElement) {
              const o = getComputedStyle(p).overflowX
              if (o === 'auto' || o === 'scroll' || o === 'hidden' || o === 'clip') { scrolled = true; break }
            }
            if (!scrolled) worst = { right: r.right, tag: el.tagName.toLowerCase(), cls: String(el.className).slice(0, 80) }
          }
        }
        return { extra, worst }
      })
      if (over) bad.push(`${route.name} +${over.extra}px${over.worst ? ` (${over.worst.tag}.${over.worst.cls})` : ''}`)
    }
    console.log(`${bad.length ? 'FAIL' : 'ok  '} no horizontal page scroll at ${width}px${bad.length ? `: ${bad.join(', ')}` : ''}`)
    for (const b of bad) failures.push(`overflow at ${width}px: ${b}`)
    await context.close()
  }

  // ---- 2. tap targets and 4. clipped text (phone)
  {
    const { context, page } = await openPage(browser, { theme: 'light', viewport: { width: 390, height: 844 } })
    let small = 0
    for (const route of ROUTES) {
      await gotoRoute(page, server.url, route.hash)
      const found = await page.evaluate(() => {
        const out = { targets: [], clipped: [] }
        const visible = (el) => {
          const r = el.getBoundingClientRect()
          const s = getComputedStyle(el)
          return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'
        }
        const name = (el) => (el.getAttribute('aria-label') || el.textContent || el.getAttribute('title') || el.tagName).trim().replace(/\s+/g, ' ').slice(0, 40)
        for (const el of document.querySelectorAll('a[href], button, input, select, [role="button"], [role="tab"], [role="radio"], summary')) {
          if (!visible(el) || el.closest('[aria-hidden="true"]')) continue
          const r = el.getBoundingClientRect()
          if (r.width <= 2 || r.height <= 2 || el.classList.contains('sr-only')) continue // hidden until focused (the skip link)
          // A link in a sentence is sized by its text (exempt); anything else is a control.
          const inSentence = el.tagName === 'A' && getComputedStyle(el).display === 'inline'
          if (inSentence) continue
          // The `tap` utility widens the hit area with ::after; a label around a control extends it too.
          const after = getComputedStyle(el, '::after')
          const hit = after.content !== 'none' && after.position === 'absolute'
          const label = el.closest('label')?.getBoundingClientRect()
          const w = Math.max(r.width, hit ? parseFloat(after.width) || 0 : 0, label?.width ?? 0)
          const h = Math.max(r.height, hit ? parseFloat(after.height) || 0 : 0, label?.height ?? 0)
          if (w < 39.5 || h < 39.5) out.targets.push(`${name(el)} ${Math.round(w)}×${Math.round(h)}`)
        }
        for (const el of document.querySelectorAll('main *')) {
          if (!visible(el) || el.children.length > 0 || !el.textContent.trim()) continue
          const s = getComputedStyle(el)
          if (el.clientWidth <= 2 || el.closest('.sr-only') || s.clipPath !== 'none' || s.clip !== 'auto') continue // screen-reader text
          if (s.overflow === 'visible' && s.overflowX === 'visible') continue
          const cutX = el.scrollWidth > el.clientWidth + 1
          const cutY = el.scrollHeight > el.clientHeight + 2
          const explained = s.textOverflow === 'ellipsis' || s.webkitLineClamp !== 'none' || el.title || el.closest('[title]')
          if ((cutX || cutY) && !explained && s.overflowX !== 'auto' && s.overflowY !== 'auto') out.clipped.push(el.textContent.trim().slice(0, 50))
        }
        return out
      })
      small += found.targets.length
      if (found.targets.length) notes.push(`tap targets on ${route.name}: ${[...new Set(found.targets)].slice(0, 12).join(' | ')}${found.targets.length > 12 ? ` … ${found.targets.length} in all` : ''}`)
      if (found.clipped.length) notes.push(`clipped text on ${route.name}: ${[...new Set(found.clipped)].slice(0, 8).join(' | ')}`)
    }
    console.log(`${small ? 'note' : 'ok  '} phone tap targets: ${small} control(s) under 40px`)
    await context.close()
  }

  // ---- 3. keyboard
  for (const viewport of [{ width: 1440, height: 900 }]) {
    const { context, page } = await openPage(browser, { theme: 'light', viewport })
    for (const route of ROUTES) {
      // A fresh document each time: tabbing starts at the skip link and walks the shell and the whole view.
      // (Within one document a route change moves focus to the new h1, and tabbing would start from there.)
      await page.goto('about:blank')
      await gotoRoute(page, server.url, route.hash)
      await page.evaluate(() => window.scrollTo(0, 0))
      const seen = new Set()
      let ringless = []
      let stops = 0
      for (let i = 0; i < 400; i++) {
        await page.keyboard.press('Tab')
        const info = await page.evaluate(() => {
          const el = document.activeElement
          if (!el || el === document.body) return null
          const s = getComputedStyle(el)
          const ring = (s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) >= 2) || s.boxShadow !== 'none'
          // A focused field may show its ring as a border colour instead.
          const field = el.tagName === 'INPUT' || el.tagName === 'SELECT' || el.tagName === 'TEXTAREA'
          if (!el.dataset.qaId) el.dataset.qaId = String(Math.random())
          return { id: el.dataset.qaId, ring: ring || field, what: `${el.tagName.toLowerCase()} "${(el.getAttribute('aria-label') || el.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 40)}"` }
        })
        if (!info) break
        if (seen.has(info.id)) break // wrapped around
        seen.add(info.id)
        stops += 1
        if (!info.ring) ringless.push(info.what)
      }
      const ok = ringless.length === 0 && stops > 10 && stops < 400
      console.log(`${ok ? 'ok  ' : 'FAIL'} keyboard on ${route.name}: ${stops} tab stops, ${ringless.length} without a visible focus ring`)
      if (!ok) failures.push(`keyboard on ${route.name}: ${stops} stops; no ring on ${[...new Set(ringless)].slice(0, 6).join(', ')}`)
    }
    await context.close()
  }
} finally {
  await browser.close()
  await server.stop()
}

if (notes.length) {
  console.log('\nFor review:')
  for (const n of notes) console.log(`  ${n}`)
}
if (failures.length) {
  console.error(`\n${failures.length} problem(s):`)
  for (const f of failures) console.error(`  ${f}`)
  process.exit(1)
}
