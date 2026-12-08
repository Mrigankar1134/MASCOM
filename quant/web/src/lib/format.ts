// Number formatting. Every function returns "—" for null / undefined / NaN.
// The negative sign is U+2212 (true minus), never a hyphen.

export const DASH = '—'
export const MINUS = '−'

type Maybe = number | null | undefined

function bad(v: Maybe): v is null | undefined {
  return v === null || v === undefined || !Number.isFinite(v)
}

/** Indian digit grouping: 102700 → "1,02,700"; keeps the decimals passed in. */
function groupIN(intDigits: string): string {
  if (intDigits.length <= 3) return intDigits
  const last3 = intDigits.slice(-3)
  const rest = intDigits.slice(0, -3).replace(/\B(?=(\d{2})+(?!\d))/g, ',')
  return `${rest},${last3}`
}

function fixedIN(abs: number, digits: number): string {
  const [i, f] = abs.toFixed(digits).split('.')
  return f ? `${groupIN(i)}.${f}` : groupIN(i)
}

/** True when the value rounds to zero at this precision (so no sign should be shown). */
function isZeroAt(v: number, digits: number): boolean {
  return Number(Math.abs(v).toFixed(digits)) === 0
}

export function fmtINR(v: Maybe, opts: { digits?: 0 | 2; compact?: boolean } = {}): string {
  if (bad(v)) return DASH
  const { digits = 0, compact = false } = opts
  const abs = Math.abs(v)
  const sign = v < 0 && !isZeroAt(v, compact ? 2 : digits) ? MINUS : ''
  if (compact && abs >= 1e7) return `${sign}₹${(abs / 1e7).toFixed(2)} Cr`
  if (compact && abs >= 1e5) return `${sign}₹${(abs / 1e5).toFixed(2)} L`
  return `${sign}₹${fixedIN(abs, digits)}`
}

export function fmtPct(v: Maybe, opts: { digits?: number; signed?: boolean } = {}): string {
  if (bad(v)) return DASH
  const { digits = 1, signed = false } = opts
  const p = v * 100
  const zero = isZeroAt(p, digits)
  const sign = zero ? '' : p < 0 ? MINUS : signed ? '+' : ''
  return `${sign}${Math.abs(p).toFixed(digits)}%`
}

/** A difference of two fractions in percentage points: −0.02 → "−2.0 pts". */
export function fmtPts(v: Maybe, digits = 1): string {
  if (bad(v)) return DASH
  const p = v * 100
  const zero = isZeroAt(p, digits)
  const sign = zero ? '' : p < 0 ? MINUS : '+'
  return `${sign}${Math.abs(p).toFixed(digits)} pts`
}

export function fmtNum(v: Maybe, digits = 2): string {
  if (bad(v)) return DASH
  const sign = v < 0 && !isZeroAt(v, digits) ? MINUS : ''
  return `${sign}${fixedIN(Math.abs(v), digits)}`
}

/** Signed variant of fmtNum for z-scores and the like: "+2.33" / "−0.41". */
export function fmtSignedNum(v: Maybe, digits = 2): string {
  if (bad(v)) return DASH
  const zero = isZeroAt(v, digits)
  const sign = zero ? '' : v < 0 ? MINUS : '+'
  return `${sign}${fixedIN(Math.abs(v), digits)}`
}

export function fmtInt(v: Maybe): string {
  if (bad(v)) return DASH
  const r = Math.round(v)
  return `${r < 0 ? MINUS : ''}${groupIN(String(Math.abs(r)))}`
}

/** t-statistic: 5.357 → "t 5.4". */
export function fmtT(v: Maybe): string {
  if (bad(v)) return DASH
  const sign = v < 0 && !isZeroAt(v, 1) ? MINUS : ''
  return `t ${sign}${Math.abs(v).toFixed(1)}`
}

/** Multiple: 1.768 → "1.8×". */
export function fmtX(v: Maybe, digits = 1): string {
  if (bad(v)) return DASH
  return `${v < 0 ? MINUS : ''}${Math.abs(v).toFixed(digits)}×`
}

/** A fraction in basis points: 0.0018 → "18 bps". */
export function fmtBps(v: Maybe): string {
  if (bad(v)) return DASH
  const b = Math.round(v * 10000)
  return `${b < 0 ? MINUS : ''}${groupIN(String(Math.abs(b)))} bps`
}

/** Signed share count: +39 / −12 / 0. */
export function fmtSignedInt(v: Maybe): string {
  if (bad(v)) return DASH
  const r = Math.round(v)
  if (r === 0) return '0'
  return `${r < 0 ? MINUS : '+'}${groupIN(String(Math.abs(r)))}`
}

/** Ordinal for percentiles: 77 → "77th". */
export function fmtOrdinal(n: Maybe): string {
  if (bad(n)) return DASH
  const r = Math.round(n)
  const t = r % 100
  if (t >= 11 && t <= 13) return `${r}th`
  const s = ['th', 'st', 'nd', 'rd'][r % 10] ?? 'th'
  return `${r}${s}`
}

/** Limit band "₹974.8–980.6" (one decimal, en dash). */
export function fmtBand(low: Maybe, high: Maybe): string {
  if (bad(low) || bad(high)) return DASH
  return `₹${fixedIN(low, 1)}–${fixedIN(high, 1)}`
}
