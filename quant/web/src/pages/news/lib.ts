// News page helpers: feed items, summary parsing, day groups and monthly rows.
// Nothing here invents data; it only reshapes what news.json and plan.json carry.
import { dayKeyIST, fmtMonth, parseStamp } from '@/lib/dates'
import { splitSummary } from '@/lib/text'
import { bare } from '@/lib/ticker'
import { EVENT_CLASS_ORDER } from '@/data/constants'
import { hasPlan, type EventClass, type Filing, type MonthlyCounts, type News, type Order, type PlanFile } from '@/data/types'

export { splitSummary }

export interface RelatedFiling {
  time: string
  subject: string | null
  body: string
  link: string
}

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
  /** In the plan, or a class that can change what happens to a stock: a hard veto or a catalyst. */
  actionable: boolean
  /** The same disclosure filed again (other rows of the group), newest first. */
  related: RelatedFiling[]
  /** Lower-case text the search box matches against. */
  haystack: string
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

/** Classes that act on a stock whether or not the plan holds it. */
export const ACTIONABLE_CLASSES: readonly string[] = ['HARD_VETO', 'CATALYST_NEG', 'CATALYST_POS']
export const isActionableClass = (cls: string): boolean => ACTIONABLE_CLASSES.includes(cls)

export interface FilingGroup { primary: Filing; related: Filing[] }

/**
 * One entry per disclosure. Rows that share a `group` are the same disclosure filed more than once:
 * the row marked `primary` is shown and the others ride along as "related". The feed's order (newest
 * first) is kept, at the position of each group's first row. A group whose primary row is missing
 * (it can fall outside the window) is led by its first row; rows without a group stand alone, so a
 * file written before grouping existed reads exactly as it did.
 */
export function groupFilings(recent: Filing[]): FilingGroup[] {
  const out: FilingGroup[] = []
  const byGroup = new Map<number, FilingGroup & { led: boolean }>()
  for (const f of recent) {
    const g = typeof f.group === 'number' && Number.isFinite(f.group) ? f.group : null
    if (g === null) {
      out.push({ primary: f, related: [] })
      continue
    }
    const seen = byGroup.get(g)
    if (!seen) {
      const entry = { primary: f, related: [] as Filing[], led: f.primary === true }
      byGroup.set(g, entry)
      out.push(entry)
    } else if (f.primary === true && !seen.led) {
      // The marked row arrives after an unmarked one: it takes the lead, the earlier row becomes related.
      seen.related.unshift(seen.primary)
      seen.primary = f
      seen.led = true
    } else {
      seen.related.push(f)
    }
  }
  return out.map(({ primary, related }) => ({ primary, related }))
}

export function toFeed(news: News, held: Set<string> | null): FeedItem[] {
  return groupFilings(news.recent).map(({ primary: f, related }, i) => {
    const ticker = bare(f.ticker)
    const { subject, body } = splitSummary(f.summary ?? '')
    const inPlan = held?.has(ticker) ?? false
    return {
      id: `${f.time}|${ticker}|${i}`,
      filing: f,
      ticker,
      cls: f.class,
      dayKey: dayKeyIST(f.time),
      subject,
      body,
      inPlan,
      actionable: inPlan || isActionableClass(f.class),
      related: related.map((r) => ({ time: r.time, link: r.link, ...splitSummary(r.summary ?? '') })),
      haystack: `${ticker} ${f.summary ?? ''} ${related.map((r) => r.summary ?? '').join(' ')}`.toLowerCase(),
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
