// News page helpers: feed items, summary parsing, day groups and monthly rows.
// Nothing here invents data; it only reshapes what news.json and plan.json carry.
import { dayKeyIST, fmtMonth, parseStamp } from '@/lib/dates'
import { bare } from '@/lib/ticker'
import { EVENT_CLASS_ORDER } from '@/data/constants'
import { hasPlan, type EventClass, type Filing, type MonthlyCounts, type News, type Order, type PlanFile } from '@/data/types'

/** The producer keeps one line of at most this many characters per filing. */
const SUMMARY_CAP = 240

export interface FeedItem {
  id: string
  filing: Filing
  ticker: string
  cls: string
  dayKey: string
  /** NSE's own subject line, when the summary carries one ("Acquisition", "Press Release"). */
  subject: string | null
  body: string
  inPlan: boolean
  /** Lower-case text the search box matches against. */
  haystack: string
}

/**
 * NSE summaries come in two shapes: "Subject: text…" and "text… |SUBJECT: Subject-XBRL".
 * The subject becomes a headline; the text stays as written. A summary cut at the cap gets an ellipsis.
 */
export function splitSummary(summary: string): { subject: string | null; body: string } {
  const raw = summary.trim()
  const cut = raw.length >= SUMMARY_CAP && !/[.!?]$/.test(raw)
  const finish = (s: string) => (cut ? `${s.replace(/[\s,;:(]+$/, '')}…` : s)

  const tail = /^(.*?)\s*\|\s*SUBJECT:\s*(.*)$/s.exec(raw)
  if (tail) {
    const body = tail[1].trim()
    // A subject cut off by the cap is not worth showing ("Ge").
    const subject = cut ? null : tail[2].replace(/-XBRL$/i, '').trim()
    return { subject: subject || null, body: cut ? `${body}…` : body }
  }
  const head = /^([A-Z][^:|]{2,64}):\s+(.+)$/s.exec(raw)
  if (head) return { subject: head[1].trim(), body: finish(head[2].trim()) }
  return { subject: null, body: finish(raw) }
}

/** Bare tickers the plan would hold after today's orders. */
export function planTickers(plan: PlanFile | undefined): Set<string> | null {
  if (!plan || !hasPlan(plan)) return null
  return new Set(plan.orders.filter((o) => o.target_qty > 0).map((o) => bare(o.ticker)))
}

/** Plan orders that carry a filing flag on today's sheet. */
export function flaggedOrders(plan: PlanFile | undefined): Order[] | null {
  if (!plan || !hasPlan(plan)) return null
  return plan.orders.filter((o) => o.flag !== '' && o.target_qty > 0)
}

export function toFeed(news: News, held: Set<string> | null): FeedItem[] {
  return news.recent.map((f, i) => {
    const ticker = bare(f.ticker)
    const { subject, body } = splitSummary(f.summary ?? '')
    return {
      id: `${f.time}|${ticker}|${i}`,
      filing: f,
      ticker,
      cls: f.class,
      dayKey: dayKeyIST(f.time),
      subject,
      body,
      inPlan: held?.has(ticker) ?? false,
      haystack: `${ticker} ${f.summary ?? ''}`.toLowerCase(),
    }
  })
}

export interface DayGroup { dayKey: string; items: FeedItem[] }

/** Consecutive items of one IST day (the feed is newest first). */
export function groupByDay(items: FeedItem[]): DayGroup[] {
  const out: DayGroup[] = []
  for (const it of items) {
    const last = out[out.length - 1]
    if (last && last.dayKey === it.dayKey) last.items.push(it)
    else out.push({ dayKey: it.dayKey, items: [it] })
  }
  return out
}

/** Known classes in their fixed order, then any class the producer adds later. */
export function classesIn(items: FeedItem[]): string[] {
  const extra = [...new Set(items.map((i) => i.cls))].filter((c) => !(EVENT_CLASS_ORDER as string[]).includes(c)).sort()
  return [...EVENT_CLASS_ORDER, ...extra]
}

/** Calendar days the feed covers, counted inclusively (the producer keeps 21). */
export function windowDays(news: News): number | null {
  if (news.recent.length === 0) return null
  const first = parseStamp(`${dayKeyIST(news.recent[news.recent.length - 1].time)} 00:00:00`)
  const last = parseStamp(`${dayKeyIST(news.recent[0].time)} 00:00:00`)
  const d = Math.round((last.getTime() - first.getTime()) / 86_400_000) + 1
  return Number.isFinite(d) && d > 0 ? d : null
}

export type MonthRow = { month: string } & Record<EventClass, number>

/** Monthly counts with every class present (a missing class is zero). */
export function monthRows(monthly: MonthlyCounts[]): MonthRow[] {
  return monthly.map((m) => ({
    month: m.month,
    HARD_VETO: m.HARD_VETO ?? 0,
    CATALYST_NEG: m.CATALYST_NEG ?? 0,
    CATALYST_POS: m.CATALYST_POS ?? 0,
    EARNINGS: m.EARNINGS ?? 0,
    MATERIAL: m.MATERIAL ?? 0,
  }))
}

/** "Dec" from "2026-12". */
export const monthShort = (ym: string): string => fmtMonth(ym).slice(0, 3)

/** Filing links are shown only when they are plain web addresses. */
export function safeLink(link: string | null | undefined): string | null {
  return link && /^https?:\/\//i.test(link) ? link : null
}

/** "PDF" / "XBRL" from the link's extension, for the link label. */
export function linkKind(link: string): string | null {
  const ext = /\.([a-z0-9]{2,5})(?:[?#].*)?$/i.exec(link)?.[1]?.toLowerCase()
  if (ext === 'pdf') return 'PDF'
  if (ext === 'xml') return 'XBRL'
  return null
}
