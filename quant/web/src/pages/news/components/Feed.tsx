import { useId, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { cn } from '@/lib/cn'
import { fmtDateShort, fmtTimeIST, fmtWeekday, labelDay } from '@/lib/dates'
import { fmtInt } from '@/lib/format'
import { useIsLg } from '@/lib/useMediaQuery'
import { useNow } from '@/lib/useNow'
import { EVENT_CLASS_META } from '@/data/constants'
import type { EventClass } from '@/data/types'
import { EventClassBadge } from '@/components/domain'
import { Button, Card, EmptyState, ExternalLinkA, SearchInput } from '@/components/ui'
import { ChevronDown, FileText, ICON, ICON_SM, Newspaper, Search, X } from '@/components/ui/icons'
import { groupByDay, linkKind, safeLink, type DayGroup, type FeedItem } from '../lib'

export interface FeedFilters {
  /** Classes switched off (everything is on by default, including classes added later). */
  off: string[]
  query: string
  inPlanOnly: boolean
}

export const NO_FILTERS: FeedFilters = { off: [], query: '', inPlanOnly: false }

export interface FeedProps {
  items: FeedItem[]
  /** Every class chip, in fixed order. */
  classes: string[]
  filters: FeedFilters
  onChange: (next: FeedFilters) => void
  /** False when plan.json is missing: plan stocks cannot be marked. */
  planKnown: boolean
  windowDays: number | null
  className?: string
}

/** On small screens the first view stops at whole days once this many filings are shown. */
const MOBILE_FIRST_VIEW = 20

const meta = (cls: string) => (EVENT_CLASS_META as Record<string, (typeof EVENT_CLASS_META)[EventClass] | undefined>)[cls]

function titleCase(s: string): string {
  const t = s.replace(/_/g, ' ').toLowerCase()
  return t.charAt(0).toUpperCase() + t.slice(1)
}

// ---------------------------------------------------------------- filter chips
function ClassChip({ cls, count, on, onToggle }: { cls: string; count: number; on: boolean; onToggle: () => void }) {
  const m = meta(cls)
  const Icon = m?.icon ?? FileText
  return (
    <button
      type="button"
      aria-pressed={on}
      onClick={onToggle}
      className={cn(
        'inline-flex h-7 items-center gap-1.5 whitespace-nowrap rounded-full border pl-2 pr-2.5 text-[12.5px] font-medium max-lg:h-9 max-lg:pl-2.5 max-lg:pr-3',
        'transition-colors duration-[120ms] ease-standard',
        on
          ? 'border-line bg-surface-2 text-fg-1 hover:border-line-strong'
          : 'border-line-subtle bg-transparent text-fg-3 hover:border-line hover:text-fg-2',
      )}
    >
      <Icon {...ICON_SM} size={13} className="shrink-0" style={{ color: on ? m?.color ?? 'var(--fg-3)' : 'var(--fg-disabled)' }} />
      {m?.label ?? titleCase(cls)}
      <span className={cn('tnum text-[11.5px] font-normal', on ? 'text-fg-2' : 'text-fg-3')}>{fmtInt(count)}</span>
    </button>
  )
}

function PlanChip({ on, count, onToggle }: { on: boolean; count: number; onToggle: () => void }) {
  return (
    <button
      type="button"
      aria-pressed={on}
      onClick={onToggle}
      className={cn(
        'inline-flex h-9 shrink-0 items-center gap-2 whitespace-nowrap rounded-sm border px-3 text-[13px] font-medium max-lg:h-10',
        'transition-colors duration-[120ms] ease-standard',
        on ? 'border-accent bg-accent-soft text-fg-1' : 'border-line bg-surface-1 text-fg-2 hover:border-line-strong hover:text-fg-1',
      )}
    >
      <span aria-hidden className="size-1.5 shrink-0 rounded-full bg-accent" />
      In plan
      <span className="tnum text-[12px] font-normal text-fg-3">{fmtInt(count)}</span>
    </button>
  )
}

// ---------------------------------------------------------------- one filing
function Summary({ item }: { item: FeedItem }) {
  const id = useId()
  const ref = useRef<HTMLParagraphElement>(null)
  const [open, setOpen] = useState(false)
  const [clipped, setClipped] = useState(false)

  // The toggle appears only when three lines are not enough at the current width.
  useLayoutEffect(() => {
    const el = ref.current
    if (!el || open) return
    const check = () => setClipped(el.scrollHeight > el.clientHeight + 1)
    check()
    const ro = new ResizeObserver(check)
    ro.observe(el)
    return () => ro.disconnect()
  }, [open, item.body])

  return (
    <div className="mt-1.5">
      {item.subject ? <p className="text-small font-medium text-fg-1 [overflow-wrap:anywhere]">{item.subject}</p> : null}
      <p id={id} ref={ref} className={cn('text-small text-fg-2 [overflow-wrap:anywhere]', item.subject && 'mt-0.5', !open && 'line-clamp-3')}>
        {item.body}
      </p>
      {clipped || open ? (
        <button
          type="button"
          aria-expanded={open}
          aria-controls={id}
          onClick={() => setOpen((o) => !o)}
          className="mt-1 inline-flex h-6 items-center gap-0.5 rounded-xs text-[12.5px] font-medium text-fg-3 transition-colors duration-[120ms] ease-standard hover:text-fg-1 max-lg:h-8"
        >
          {open ? 'Less' : 'More'}
          <ChevronDown {...ICON_SM} size={13} className={cn('transition-transform duration-[180ms] ease-standard', open && 'rotate-180')} />
        </button>
      ) : null}
    </div>
  )
}

function FilingRow({ item }: { item: FeedItem }) {
  const href = safeLink(item.filing.link)
  const kind = href ? linkKind(href) : null
  const time = fmtTimeIST(item.filing.time)
  return (
    <li
      className={cn(
        'border-t border-line-subtle px-4 py-3.5 first:border-t-0 sm:grid sm:grid-cols-[3.75rem_minmax(0,1fr)] sm:gap-x-3 sm:px-5',
        'transition-colors duration-[120ms] ease-standard hover:bg-surface-2/60',
        item.inPlan && 'shadow-[inset_2px_0_0_var(--accent)]',
      )}
    >
      {/* Wide: the time has its own column. Narrow: it leads the first line, so the text keeps the full width. */}
      <p className="text-mono pt-px text-fg-2 max-sm:hidden">
        <span className="sr-only">Published at </span>
        {time}
      </p>
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1.5">
          <span className="text-mono text-fg-3 sm:hidden">
            <span className="sr-only">Published at </span>
            {time}
          </span>
          <span className="font-mono text-[13px] font-medium leading-5 text-fg-1">{item.ticker}</span>
          <EventClassBadge cls={item.cls} />
          {item.inPlan ? (
            <span className="inline-flex items-center gap-1.5 whitespace-nowrap text-[12px] font-medium leading-5 text-accent-fg">
              <span aria-hidden className="size-1.5 rounded-full bg-accent" />
              In plan
            </span>
          ) : null}
          {href ? (
            <ExternalLinkA href={href} className="ml-auto whitespace-nowrap text-[12.5px] max-lg:-my-1.5 max-lg:py-1.5">
              <span>
                Filing{kind ? <span className="ml-1 text-fg-3 max-sm:hidden">{kind}</span> : null}
              </span>
            </ExternalLinkA>
          ) : null}
        </div>
        <Summary item={item} />
      </div>
    </li>
  )
}

function DayHeader({ group, now, sticky }: { group: DayGroup; now: Date; sticky: string }) {
  const label = labelDay(group.dayKey, now)
  const relative = label === 'Today' || label === 'Yesterday'
  const n = group.items.length
  return (
    <h3
      className={cn(
        'z-[1] flex items-baseline gap-2 border-y border-line-subtle bg-surface-2 px-4 py-1.5 text-[12.5px] leading-5 sm:px-5',
        sticky,
      )}
    >
      <span className="font-semibold text-fg-1">{relative ? label : `${fmtWeekday(group.dayKey)} ${fmtDateShort(group.dayKey)}`}</span>
      {relative ? <span className="font-normal text-fg-3">{fmtWeekday(group.dayKey)} {fmtDateShort(group.dayKey)}</span> : null}
      <span className="ml-auto font-normal text-fg-3">
        <span className="tnum text-fg-2">{fmtInt(n)}</span> {n === 1 ? 'filing' : 'filings'}
      </span>
    </h3>
  )
}

// ---------------------------------------------------------------- the feed
/**
 * Recent material filings, newest first, grouped by IST day. On wide screens the list scrolls inside
 * the card (the filters stay in view); on small screens it is part of the page.
 */
export function Feed({ items, classes, filters, onChange, planKnown, windowDays, className }: FeedProps) {
  const now = useNow()
  const isLg = useIsLg()
  const [showAll, setShowAll] = useState(false)

  const counts = useMemo(() => {
    const c = new Map<string, number>()
    for (const it of items) c.set(it.cls, (c.get(it.cls) ?? 0) + 1)
    return c
  }, [items])
  const inPlanCount = useMemo(() => items.filter((i) => i.inPlan).length, [items])

  const q = filters.query.trim().toLowerCase()
  const shown = useMemo(() => {
    // A query that is exactly a ticker shows that stock only. Otherwise it matches part of a ticker,
    // and the filing text once it is long enough not to hit every "Limited".
    const exact = items.some((i) => i.ticker.toLowerCase() === q)
    const matches = (i: FeedItem) => {
      if (q === '') return true
      const t = i.ticker.toLowerCase()
      return exact ? t === q : t.includes(q) || (q.length >= 4 && i.haystack.includes(q))
    }
    return items.filter((i) => !filters.off.includes(i.cls) && (!filters.inPlanOnly || i.inPlan) && matches(i))
  }, [items, filters.off, filters.inPlanOnly, q])
  const active = q !== '' || filters.inPlanOnly || classes.some((c) => filters.off.includes(c))
  const clear = () => onChange(NO_FILTERS)

  const allGroups = useMemo(() => groupByDay(shown), [shown])
  const paged = !isLg && !active && !showAll
  const groups = useMemo(() => {
    if (!paged) return allGroups
    const out: DayGroup[] = []
    let n = 0
    for (const g of allGroups) {
      if (n >= MOBILE_FIRST_VIEW) break
      out.push(g)
      n += g.items.length
    }
    return out
  }, [allGroups, paged])
  const visible = groups.reduce((s, g) => s + g.items.length, 0)
  const hidden = shown.length - visible

  const toggleClass = (cls: string) => {
    const off = filters.off.includes(cls) ? filters.off.filter((c) => c !== cls) : [...filters.off, cls]
    onChange({ ...filters, off })
  }

  if (items.length === 0) {
    return (
      <Card className={cn('flex flex-col', className)}>
        <h2 className="text-h3 text-fg-1">Recent filings</h2>
        <EmptyState
          className="my-auto py-14"
          icon={<Newspaper {...ICON} size={18} />}
          title="No filings recorded yet"
          body="The news job reads NSE announcements from 09:00 to 21:05 IST and keeps the material ones. They appear here after the next evening rebuild."
        />
      </Card>
    )
  }

  return (
    <Card padding="none" className={cn('flex flex-col lg:overflow-hidden', className)}>
      <div className="px-4 pt-4 sm:px-5 sm:pt-5">
        <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
          <h2 className="text-h3 text-fg-1">Recent filings</h2>
          <p aria-live="polite" className="text-[12.5px] leading-5 text-fg-3">
            Showing <span className="tnum text-fg-1">{fmtInt(shown.length)}</span> of <span className="tnum">{fmtInt(items.length)}</span>
          </p>
        </div>
        <p className="mt-0.5 max-w-[68ch] text-small text-fg-3">
          {windowDays ? `Last ${windowDays} days, material filings only.` : 'Material filings only.'} Anything published after 15:30 acts on the next session.
        </p>

        <div className="mt-4 flex flex-wrap items-center gap-2">
          <SearchInput
            value={filters.query}
            onChange={(query) => onChange({ ...filters, query })}
            placeholder="Search ticker or text"
            ariaLabel="Search filings by ticker or text"
            className="min-w-0 flex-1 sm:w-auto sm:max-w-[280px]"
          />
          {planKnown ? (
            <PlanChip on={filters.inPlanOnly} count={inPlanCount} onToggle={() => onChange({ ...filters, inPlanOnly: !filters.inPlanOnly })} />
          ) : null}
          {active ? (
            <Button variant="ghost" size="sm" onClick={clear} icon={<X {...ICON_SM} />} className="ml-auto max-lg:h-10">
              Clear filters
            </Button>
          ) : null}
        </div>
        <div role="group" aria-label="Filing classes shown" className="mt-2.5 flex flex-wrap gap-1.5 pb-4">
          {classes.map((cls) => (
            <ClassChip key={cls} cls={cls} count={counts.get(cls) ?? 0} on={!filters.off.includes(cls)} onToggle={() => toggleClass(cls)} />
          ))}
        </div>
      </div>

      <div
        {...(isLg ? { tabIndex: 0, role: 'region', 'aria-label': 'Recent filings, scrolls' } : {})}
        className="min-h-0 flex-1 border-t border-line-subtle focus-visible:outline-offset-[-2px] lg:overflow-y-auto lg:overscroll-contain"
      >
        {shown.length === 0 ? (
          <EmptyState
            className="py-14"
            icon={<Search {...ICON} size={18} />}
            title="No filings match"
            body="Try another ticker, or switch the classes back on."
            action={<Button variant="soft" size="sm" onClick={clear}>Clear filters</Button>}
          />
        ) : (
          groups.map((g, gi) => (
            <section key={g.dayKey} aria-label={`${labelDay(g.dayKey, now)}, ${g.items.length} filings`}>
              <DayHeader group={g} now={now} sticky={cn('sticky top-[52px] lg:top-0', gi === 0 && 'border-t-0')} />
              <ul className={gi === groups.length - 1 ? 'lg:pb-5' : undefined}>
                {g.items.map((it) => (
                  <FilingRow key={it.id} item={it} />
                ))}
              </ul>
            </section>
          ))
        )}
        {/* Wide screens: a soft fade says the list continues below. */}
        {shown.length > 0 ? (
          <div aria-hidden className="pointer-events-none sticky bottom-0 -mt-6 h-6 bg-linear-to-t from-surface-1 to-transparent max-lg:hidden" />
        ) : null}
        {paged && hidden > 0 ? (
          <div className="border-t border-line-subtle p-3">
            <Button variant="soft" className="w-full" onClick={() => setShowAll(true)} iconRight={<ChevronDown {...ICON_SM} />}>
              Show all {fmtInt(shown.length)} filings
            </Button>
          </div>
        ) : null}
      </div>

      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 border-t border-line-subtle px-4 py-3 text-[12.5px] leading-[18px] text-fg-3 sm:px-5">
        {planKnown ? (
          <span className="inline-flex items-center gap-1.5">
            <span aria-hidden className="h-3 w-0.5 rounded-full bg-accent" />
            Held after today's orders
          </span>
        ) : (
          <span>plan.json is not available, so plan stocks are not marked.</span>
        )}
        <span className="sm:ml-auto">Times are IST, as published by NSE.</span>
      </div>
    </Card>
  )
}
