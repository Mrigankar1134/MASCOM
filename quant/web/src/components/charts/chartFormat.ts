// Tick and tooltip formatters shared by every chart.
import { MONTHS } from '@/lib/dates'
import { MINUS } from '@/lib/format'

const YEAR_MS = 365.25 * 86_400_000

/** Axis percentage with no decimals unless needed: 0.2 → "20%", −0.05 → "−5%", 0.125 → "12.5%". */
export function fmtAxisPct(v: number): string {
  const p = v * 100
  const r = Math.abs(p) < 1e-9 ? 0 : p
  const digits = Number.isInteger(Number(r.toFixed(6))) ? 0 : Math.abs(r) < 1 ? 2 : 1
  return `${r < 0 ? MINUS : ''}${Math.abs(r).toFixed(digits)}%`
}

/** Growth multiple: 5 → "5×", 0.5 → "0.5×". */
export function fmtAxisMultiple(v: number): string {
  return `${Number.isInteger(v) ? v : Number(v.toFixed(1))}×`
}

/** Rupee growth axis: 1 → "₹1", 0.5 → "₹0.5". */
export function fmtAxisRupee(v: number): string {
  return `₹${Number.isInteger(v) ? v : Number(v.toFixed(2))}`
}

/** Date tick: the year alone for long ranges; "Mar '24" otherwise. */
export function fmtAxisDate(t: number, spanMs: number = Infinity): string {
  const d = new Date(t)
  if (spanMs > 2.5 * YEAR_MS) return String(d.getUTCFullYear())
  return `${MONTHS[d.getUTCMonth()]} '${String(d.getUTCFullYear()).slice(2)}`
}

/** Time ticks sized to the plot: year starts for long ranges, month starts otherwise. */
export function timeTicks(t0: number, t1: number, maxTicks: number): number[] {
  if (!Number.isFinite(t0) || !Number.isFinite(t1) || t1 <= t0) return []
  const span = t1 - t0
  const out: number[] = []
  const n = Math.max(2, maxTicks)
  if (span > 2.5 * YEAR_MS) {
    const y0 = new Date(t0).getUTCFullYear() + 1
    const y1 = new Date(t1).getUTCFullYear()
    const count = y1 - y0 + 1
    const step = [1, 2, 4, 5, 10].find((s) => count / s <= n) ?? 10
    for (let y = y0; y <= y1; y++) if (y % step === 0) out.push(Date.UTC(y, 0, 1))
    return out
  }
  const d0 = new Date(t0)
  const months = Math.round(span / (YEAR_MS / 12))
  const step = [1, 2, 3, 4, 6, 12].find((s) => months / s <= n) ?? 12
  let y = d0.getUTCFullYear()
  let m = d0.getUTCMonth() + 1
  for (;;) {
    if (m > 11) { y += 1; m = 0 }
    const t = Date.UTC(y, m, 1)
    if (t > t1) break
    if (m % step === 0) out.push(t)
    m += 1
  }
  return out
}

const LOG_STEPS = [0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000]

/** Log-axis ticks from the 1–2–5 ladder that fall inside [min, max]. */
export function logTicks(min: number, max: number): number[] {
  const inside = LOG_STEPS.filter((v) => v >= min && v <= max)
  if (inside.length >= 2) return inside
  // Narrow ranges (e.g. one year rebased to 1): fall back to a finer ladder.
  const fine = [0.5, 0.6, 0.7, 0.8, 0.9, 1, 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.8, 2, 2.5, 3, 4, 5]
  const f = fine.filter((v) => v >= min && v <= max)
  return f.length > 6 ? f.filter((_, i) => i % 2 === 0) : f
}

const round = (v: number) => Number(v.toPrecision(12))

/**
 * Clean linear ticks (steps of 1, 2, 2.5 or 5 × 10ⁿ). A bound within 4% of zero snaps to zero,
 * so a series that dips to −0.0003 does not buy a whole negative band.
 * With `exact`, ticks stay inside [lo, hi] (for a pinned domain).
 */
export function niceTicks(lo: number, hi: number, target = 5, exact = false): number[] {
  if (!Number.isFinite(lo) || !Number.isFinite(hi)) return []
  if (hi === lo) { hi += Math.abs(hi) || 1; lo -= Math.abs(lo) || 1 }
  const span0 = hi - lo
  if (!exact) {
    if (lo < 0 && -lo < 0.04 * span0) lo = 0
    if (hi > 0 && hi < 0.04 * span0) hi = 0
  }
  const span = hi - lo
  const pick = (intervals: number) => {
    const raw = span / intervals
    const mag = 10 ** Math.floor(Math.log10(raw))
    const norm = raw / mag
    return (norm <= 1 ? 1 : norm <= 2 ? 2 : norm <= 2.5 ? 2.5 : norm <= 5 ? 5 : 10) * mag
  }
  const want = Math.max(2, target - 1)
  let step = pick(want)
  if (exact) {
    // Prefer a step that lands exactly on both ends of the pinned domain.
    for (const n of [want, want + 1, want - 1, want + 2]) {
      if (n < 2) continue
      const s = pick(n)
      const k = span / s
      if (Math.abs(k - Math.round(k)) < 1e-9 && Math.abs(lo / s - Math.round(lo / s)) < 1e-9) { step = s; break }
    }
  } else {
    // Among clean steps, take the one whose interval count is closest to the target; ties go to less overshoot.
    const mag = 10 ** Math.floor(Math.log10(span / want))
    let best = Infinity
    for (const m of [0.5, 1, 2, 2.5, 5, 10]) {
      const s = m * mag
      const a = Math.floor(lo / s + 1e-9) * s
      const b = Math.ceil(hi / s - 1e-9) * s
      const n = Math.round((b - a) / s)
      const score = Math.abs(n - want) + (b - a - span) / span
      if (score < best - 1e-9) { best = score; step = s }
    }
  }
  const start = exact ? Math.ceil(lo / step - 1e-9) * step : Math.floor(lo / step + 1e-9) * step
  const end = exact ? Math.floor(hi / step + 1e-9) * step : Math.ceil(hi / step - 1e-9) * step
  const out: number[] = []
  const n = Math.round((end - start) / step)
  for (let i = 0; i <= n; i++) {
    const v = round(start + i * step)
    out.push(Math.abs(v) < step * 1e-9 ? 0 : v)
  }
  return out
}
