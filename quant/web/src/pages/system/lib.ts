// System page helpers: the freshness of each data file and the daily schedule as minutes of the IST day.
import { ageHours, dayKeyIST, fmtDate, fmtStampShortIST, fmtWeekday, nowIST, parseStamp } from '@/lib/dates'
import { MARKET_CLOSE, MARKET_OPEN } from '@/data/constants'
import { hasPlan, type DataFile, type DataFiles, type ScheduleJob } from '@/data/types'
import type { DataState } from '@/data/useData'
import { freshnessOf } from '@/components/domain'

// ---------------------------------------------------------------- data files
export type FileStates = { [K in DataFile]: DataState<DataFiles[K]> }

/**
 * How often the server rewrites a file (quantmodel/webexport.py: DAILY and STATIC).
 * The evening web job runs `web-export --daily`, so research.json and performance.json change only
 * when the research is re-run: their age is not a fault and never raises a warning.
 */
export type Cadence = 'daily' | 'research'

export interface FileDef { name: DataFile; feeds: string; cadence: Cadence }

export const FILES: FileDef[] = [
  { name: 'meta', feeds: 'Schedule, horizons, tradebook imports', cadence: 'daily' },
  { name: 'plan', feeds: 'Mode, Today, Universe and News joins', cadence: 'daily' },
  { name: 'universe', feeds: 'Universe', cadence: 'daily' },
  { name: 'tracker', feeds: 'Live signals: Intraday', cadence: 'daily' },
  { name: 'news', feeds: 'Live signals: News', cadence: 'daily' },
  { name: 'performance', feeds: 'Evidence: Performance', cadence: 'research' },
  { name: 'research', feeds: 'Evidence: Research', cadence: 'research' },
]

/** fresh / old / stale follow the same thresholds as the top-bar chip (30 h and 78 h). */
export type FileHealth = 'loading' | 'missing' | 'fresh' | 'old' | 'stale' | 'ondemand'

export interface FileRow extends FileDef {
  health: FileHealth
  /** generated_at, when the file loaded. */
  stamp: string | null
  hours: number | null
  /** The market date or moment the contents describe. */
  asOf: string | null
  asOfLabel: string | null
  error: Error | null
  retry: (() => void) | null
}

function asOfOf<K extends DataFile>(name: K, data: DataFiles[K]): { asOf: string | null; asOfLabel: string | null } {
  switch (name) {
    case 'plan': {
      const p = data as DataFiles['plan']
      return hasPlan(p) ? { asOf: fmtDate(p.date), asOfLabel: 'Sheet date' } : { asOf: null, asOfLabel: 'No sheet yet' }
    }
    case 'universe': {
      const u = data as DataFiles['universe']
      return u.as_of ? { asOf: fmtDate(u.as_of), asOfLabel: 'Closes scored' } : { asOf: null, asOfLabel: null }
    }
    case 'performance': {
      const end = (data as DataFiles['performance']).period[1]
      return end ? { asOf: fmtDate(end), asOfLabel: 'Backtest ends' } : { asOf: null, asOfLabel: null }
    }
    case 'tracker': {
      const dates = (data as DataFiles['tracker']).current.dates ?? []
      const last = dates[dates.length - 1]
      return last ? { asOf: fmtDate(last), asOfLabel: 'Last tracked day' } : { asOf: null, asOfLabel: 'No tracked days yet' }
    }
    case 'news': {
      const first = (data as DataFiles['news']).recent[0]
      return first ? { asOf: fmtStampShortIST(first.time), asOfLabel: 'Newest filing' } : { asOf: null, asOfLabel: 'No filings yet' }
    }
    default:
      return { asOf: null, asOfLabel: null }
  }
}

export function fileRows(states: FileStates, now: Date): FileRow[] {
  return FILES.map((def) => {
    const state = states[def.name] as DataState<DataFiles[DataFile]>
    const blank = { stamp: null, hours: null, asOf: null, asOfLabel: null, error: null, retry: null }
    if (state.status === 'loading') return { ...def, ...blank, health: 'loading' as const }
    if (state.status === 'error') return { ...def, ...blank, health: 'missing' as const, error: state.error, retry: state.retry }
    const stamp = state.data.generated_at
    const hours = ageHours(stamp, now)
    const health: FileHealth = def.cadence === 'research' ? 'ondemand' : freshnessOf(stamp, now)
    return { ...def, ...blank, ...asOfOf(def.name, state.data), health, stamp, hours: Number.isNaN(hours) ? null : hours }
  })
}

export interface DataSummary {
  tone: 'pos' | 'warn' | 'neg' | 'neutral'
  word: string
  sentence: string
  loading: boolean
  /** Newest build among the daily files. */
  lastBuild: string | null
}

const plural = (n: number, one: string, many: string) => (n === 1 ? one : many)
const names = (rows: FileRow[]) => rows.map((r) => `${r.name}.json`).join(', ')

/** "All 5 daily files are" / "2 of 5 daily files (plan.json, news.json) are". */
const share = (part: FileRow[], all: FileRow[]) =>
  part.length === all.length
    ? `All ${all.length} daily files are`
    : `${part.length} of ${all.length} daily files (${names(part)}) ${plural(part.length, 'is', 'are')}`

/** One answer for the banner: the worst state wins. */
export function summarise(rows: FileRow[]): DataSummary {
  const daily = rows.filter((r) => r.cadence === 'daily')
  const stamps = daily.map((r) => r.stamp).filter((s): s is string => s !== null)
  const lastBuild = stamps.length
    ? stamps.reduce((a, b) => (parseStamp(a).getTime() >= parseStamp(b).getTime() ? a : b))
    : null
  if (rows.some((r) => r.health === 'loading')) {
    return { tone: 'neutral', word: 'Checking', sentence: 'Reading the build time of each file.', loading: true, lastBuild }
  }
  const missing = rows.filter((r) => r.health === 'missing')
  const stale = daily.filter((r) => r.health === 'stale')
  const old = daily.filter((r) => r.health === 'old')
  if (missing.length > 0) {
    return {
      tone: 'neg',
      word: `${missing.length} ${plural(missing.length, 'file', 'files')} missing`,
      sentence: `${names(missing)} could not be loaded. Pages that depend on ${plural(missing.length, 'it', 'them')} show their own error; the rest of the site works.`,
      loading: false,
      lastBuild,
    }
  }
  if (stale.length > 0) {
    return {
      tone: 'warn',
      word: 'Stale',
      sentence: `${share(stale, daily)} more than three days old. The evening rebuild has not run; check the web job on the server.`,
      loading: false,
      lastBuild,
    }
  }
  if (old.length > 0) {
    return {
      tone: 'warn',
      word: 'Over a day old',
      sentence: `${share(old, daily)} over a day old: the last evening rebuild was missed. Figures on the site may be a session behind.`,
      loading: false,
      lastBuild,
    }
  }
  return {
    tone: 'pos',
    word: 'Fresh',
    sentence: `All ${daily.length} daily files were rebuilt within the last day. Research and performance change only when the research is re-run.`,
    loading: false,
    lastBuild,
  }
}

// ---------------------------------------------------------------- schedule
export interface Job {
  job: string
  what: string
  time: string
  /** Minutes after midnight IST; null when the time could not be read. */
  start: number | null
  /** Set for a window ("08:00-15:00"); null for a single run. */
  end: number | null
  /** These two write what this site shows. */
  feedsSite: boolean
}

const TIME_RE = /^(\d{1,2}):(\d{2})(?:\s*[-–]\s*(\d{1,2}):(\d{2}))?$/
const SITE_JOBS = new Set(['plan', 'web'])
/** Jobs the server runs every day; the rest run Monday to Friday (deploy/aws/quantmodel.cron). */
const EVERY_DAY_JOBS = new Set(['web', 'backup'])

export const toMin = (hhmm: string): number => {
  const [h, m] = hhmm.split(':').map(Number)
  return h * 60 + m
}

export function parseJobs(schedule: ScheduleJob[]): Job[] {
  return schedule.map((s) => {
    const m = TIME_RE.exec((s.time ?? '').trim())
    const start = m ? Number(m[1]) * 60 + Number(m[2]) : null
    const end = m && m[3] !== undefined ? Number(m[3]) * 60 + Number(m[4]) : null
    return { job: s.job, what: s.what, time: (s.time ?? '').replace('-', '–'), start, end: end !== null && start !== null && end > start ? end : null, feedsSite: SITE_JOBS.has(s.job) }
  })
}

export interface Axis { start: number; end: number; hours: number[] }

/** 08:00 to 24:00, widened to whole hours if a job starts earlier. */
export function axisFor(jobs: Job[]): Axis {
  const starts = jobs.map((j) => j.start).filter((v): v is number => v !== null)
  const start = Math.min(8 * 60, ...starts.map((s) => Math.floor(s / 60) * 60))
  const end = 24 * 60
  const hours: number[] = []
  for (let h = start / 60; h <= end / 60; h += 1) hours.push(h)
  return { start, end, hours }
}

export const MARKET = { open: toMin(MARKET_OPEN), close: toMin(MARKET_CLOSE) }

/** Weekday-only jobs rest at the weekend. */
export const runsOn = (job: Job, weekend: boolean): boolean => !weekend || EVERY_DAY_JOBS.has(job.job)

export interface ScheduleNow {
  /** Minutes after midnight IST. */
  minute: number
  weekend: boolean
  /** Jobs whose window contains this minute. */
  active: Job[]
  next: { job: Job; inMinutes: number; tomorrow: boolean } | null
}

export function scheduleNow(jobs: Job[], now: Date): ScheduleNow {
  const { h, m } = nowIST(now)
  const minute = h * 60 + m
  const iso = now.toISOString()
  const day = fmtWeekday(dayKeyIST(iso))
  const weekend = day === 'Sat' || day === 'Sun'
  // Tomorrow is a weekend day when today is Friday or Saturday.
  const weekendTomorrow = day === 'Fri' || day === 'Sat'
  const runs = (j: Job, isWeekend: boolean) => j.start !== null && runsOn(j, isWeekend)

  const today = jobs.filter((j) => runs(j, weekend))
  const active = today.filter((j) => j.end !== null && (j.start as number) <= minute && minute <= j.end)
  const later = today.filter((j) => (j.start as number) > minute).sort((a, b) => (a.start as number) - (b.start as number))[0]
  if (later) return { minute, weekend, active, next: { job: later, inMinutes: (later.start as number) - minute, tomorrow: false } }
  const first = jobs.filter((j) => runs(j, weekendTomorrow)).sort((a, b) => (a.start as number) - (b.start as number))[0]
  return { minute, weekend, active, next: first ? { job: first, inMinutes: (first.start as number) + 1440 - minute, tomorrow: true } : null }
}

/** "in 3 h 55 min" / "in 12 min". */
export function fmtIn(minutes: number): string {
  const h = Math.floor(minutes / 60)
  const m = minutes % 60
  if (h === 0) return `in ${m} min`
  return m === 0 ? `in ${h} h` : `in ${h} h ${m} min`
}

/** "08:00" from minutes after midnight (axis and job times). */
export function hhmm(minutes: number): string {
  const h = Math.floor(minutes / 60) % 24
  const m = minutes % 60
  return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}`
}

/** Joins job names as a sentence list: "a, b and c". */
export function listAnd(items: string[]): string {
  if (items.length <= 1) return items.join('')
  return `${items.slice(0, -1).join(', ')} and ${items[items.length - 1]}`
}
