// Date handling. Never `new Date(str)` on producer stamps: "2026-12-09 02:28:38+05:30"
// has a space (Safari rejects it) and news times are naive IST wall-clock (G1, G2).

const IST_OFFSET_MIN = 330
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'] as const
const WEEKDAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'] as const
const DASH = '—'

const STAMP_RE = /^(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{2}):(\d{2})(?::(\d{2})(?:\.\d+)?)?)?\s*(Z|[+-]\d{2}:?\d{2})?$/

/** Parses producer stamps and naive IST stamps. Returns an Invalid Date for anything else. */
export function parseStamp(s: string | null | undefined): Date {
  if (!s) return new Date(NaN)
  const m = STAMP_RE.exec(s.trim())
  if (!m) return new Date(NaN)
  const [, y, mo, d, h = '00', mi = '00', sec = '00', tz] = m
  let offset = IST_OFFSET_MIN
  if (tz === 'Z') offset = 0
  else if (tz) {
    const sign = tz[0] === '-' ? -1 : 1
    const digits = tz.slice(1).replace(':', '')
    offset = sign * (Number(digits.slice(0, 2)) * 60 + Number(digits.slice(2, 4)))
  }
  const utc = Date.UTC(Number(y), Number(mo) - 1, Number(d), Number(h), Number(mi), Number(sec))
  return new Date(utc - offset * 60_000)
}

interface Parts { y: number; mo: number; d: number; h: number; mi: number; wd: number }

/** The IST wall-clock parts of an instant. */
function istParts(date: Date): Parts {
  const s = new Date(date.getTime() + IST_OFFSET_MIN * 60_000)
  return {
    y: s.getUTCFullYear(), mo: s.getUTCMonth(), d: s.getUTCDate(),
    h: s.getUTCHours(), mi: s.getUTCMinutes(), wd: s.getUTCDay(),
  }
}

const two = (n: number) => String(n).padStart(2, '0')
const valid = (d: Date) => !Number.isNaN(d.getTime())

function isoParts(iso: string | null | undefined): { y: number; mo: number; d: number } | null {
  const m = iso ? /^(\d{4})-(\d{2})-(\d{2})/.exec(iso) : null
  return m ? { y: Number(m[1]), mo: Number(m[2]) - 1, d: Number(m[3]) } : null
}

/** "2026-12-08" → "8 Dec 2026". */
export function fmtDate(iso: string | null | undefined): string {
  const p = isoParts(iso)
  return p ? `${p.d} ${MONTHS[p.mo]} ${p.y}` : DASH
}

/** "2026-12-08" → "8 Dec". */
export function fmtDateShort(iso: string | null | undefined): string {
  const p = isoParts(iso)
  return p ? `${p.d} ${MONTHS[p.mo]}` : DASH
}

/** "2020-03-13" → "Fri 13 Mar 2020" (chart tooltips). */
export function fmtDateLong(iso: string | null | undefined): string {
  const p = isoParts(iso)
  if (!p) return DASH
  const wd = new Date(Date.UTC(p.y, p.mo, p.d)).getUTCDay()
  return `${WEEKDAYS[wd]} ${p.d} ${MONTHS[p.mo]} ${p.y}`
}

/** "2026-12-08" → "Tuesday" style short weekday: "Tue". */
export function fmtWeekday(iso: string | null | undefined): string {
  const p = isoParts(iso)
  return p ? WEEKDAYS[new Date(Date.UTC(p.y, p.mo, p.d)).getUTCDay()] : DASH
}

/** "2023-01" → "Jan 2023". */
export function fmtMonth(ym: string | null | undefined): string {
  const m = ym ? /^(\d{4})-(\d{2})/.exec(ym) : null
  return m ? `${MONTHS[Number(m[2]) - 1]} ${m[1]}` : DASH
}

/** "2026-12-09 02:28:38+05:30" → "9 Dec 2026, 02:28 IST". */
export function fmtStampIST(s: string | null | undefined): string {
  const d = parseStamp(s)
  if (!valid(d)) return DASH
  const p = istParts(d)
  return `${p.d} ${MONTHS[p.mo]} ${p.y}, ${two(p.h)}:${two(p.mi)} IST`
}

/** "2026-12-09 02:28:38+05:30" → "9 Dec, 02:28 IST" (compact chips). */
export function fmtStampShortIST(s: string | null | undefined): string {
  const d = parseStamp(s)
  if (!valid(d)) return DASH
  const p = istParts(d)
  return `${p.d} ${MONTHS[p.mo]}, ${two(p.h)}:${two(p.mi)} IST`
}

/** "2026-12-08 20:09:50" → "20:09". */
export function fmtTimeIST(s: string | null | undefined): string {
  const d = parseStamp(s)
  if (!valid(d)) return DASH
  const p = istParts(d)
  return `${two(p.h)}:${two(p.mi)}`
}

export function ageHours(s: string | null | undefined, now: Date = new Date()): number {
  const d = parseStamp(s)
  return valid(d) ? (now.getTime() - d.getTime()) / 3_600_000 : NaN
}

/** "just now", "12 min ago", "3 h ago", "2 days ago". */
export function fmtAge(s: string | null | undefined, now: Date = new Date()): string {
  const h = ageHours(s, now)
  if (Number.isNaN(h)) return DASH
  if (h < 0) return 'just now'
  const min = Math.floor(h * 60)
  if (min < 2) return 'just now'
  if (min < 60) return `${min} min ago`
  if (h < 48) return `${Math.floor(h)} h ago`
  return `${Math.floor(h / 24)} days ago`
}

/** IST calendar day of a stamp, "2026-12-08": the grouping key for the news feed. */
export function dayKeyIST(s: string | null | undefined): string {
  const d = parseStamp(s)
  if (!valid(d)) return ''
  const p = istParts(d)
  return `${p.y}-${two(p.mo + 1)}-${two(p.d)}`
}

/** "Today" / "Yesterday" / "6 Dec" (adds the year when it differs from now). */
export function labelDay(dayKey: string, now: Date = new Date()): string {
  const p = isoParts(dayKey)
  if (!p) return DASH
  const n = istParts(now)
  const diff = Math.round((Date.UTC(n.y, n.mo, n.d) - Date.UTC(p.y, p.mo, p.d)) / 86_400_000)
  if (diff === 0) return 'Today'
  if (diff === 1) return 'Yesterday'
  return p.y === n.y ? `${p.d} ${MONTHS[p.mo]}` : `${p.d} ${MONTHS[p.mo]} ${p.y}`
}

export function nowIST(now: Date = new Date()): { h: number; m: number } {
  const p = istParts(now)
  return { h: p.h, m: p.mi }
}

/** Chart x value for an ISO date: UTC midnight epoch ms. */
export function isoToT(iso: string): number {
  const p = isoParts(iso)
  return p ? Date.UTC(p.y, p.mo, p.d) : NaN
}

/** Inverse of isoToT. */
export function tToIso(t: number): string {
  const d = new Date(t)
  return `${d.getUTCFullYear()}-${two(d.getUTCMonth() + 1)}-${two(d.getUTCDate())}`
}

export { MONTHS }
