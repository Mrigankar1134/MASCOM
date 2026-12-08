import { Link } from 'react-router'
import { dayKeyIST, fmtTimeIST, labelDay } from '@/lib/dates'
import { cn } from '@/lib/cn'
import { splitSummary } from '@/lib/text'
import { bare, parseFlag } from '@/lib/ticker'
import { EVENT_CLASS_META } from '@/data/constants'
import { hasPlan, type EventClass, type News, type PlanFile } from '@/data/types'
import { EventClassBadge } from '@/components/domain'
import { Card, CardHeader, EmptyState, ExternalLinkA, Tooltip } from '@/components/ui'
import { ArrowRight, Flag, ICON, ICON_SM, Newspaper } from '@/components/ui/icons'

const SHOW = 6

export function LatestFilings({ news, plan }: { news: News; plan?: PlanFile }) {
  const items = news.recent.slice(0, SHOW)
  const livePlan = plan && hasPlan(plan) ? plan : null
  const inPlan = new Set(livePlan ? livePlan.orders.filter((o) => o.target_qty > 0).map((o) => bare(o.ticker)) : [])
  const flagged = livePlan ? livePlan.orders.filter((o) => o.flag !== '') : []

  return (
    <Card className="flex h-full flex-col">
      <CardHeader
        title="Latest filings"
        description="Material NSE announcements, newest first. Flags never trade by themselves."
        as="h2"
      />
      {flagged.length > 0 ? (
        <div className="mb-4 flex flex-wrap items-center gap-x-2 gap-y-1.5 rounded-md bg-surface-2 px-3 py-2.5">
          <span className="inline-flex items-center gap-1.5 text-[12.5px] font-medium text-fg-1">
            <Flag {...ICON_SM} className="text-warn" />
            Flags on plan stocks
          </span>
          <ul className="flex flex-wrap gap-1.5">
            {flagged.map((o) => {
              const f = parseFlag(o.flag)
              const meta = f.cls ? EVENT_CLASS_META[f.cls as EventClass] : undefined
              const veto = f.cls === 'HARD_VETO'
              return (
                <li key={o.ticker}>
                  <Tooltip content={<span>{meta ? <span className="font-medium">{meta.label}: </span> : null}{f.text}</span>}>
                    <span
                      tabIndex={0}
                      className={cn(
                        'inline-flex h-6 cursor-help items-center gap-1 rounded-sm border bg-surface-1 px-1.5 font-mono text-[12px] font-medium text-fg-1',
                        veto ? 'border-neg' : 'border-line',
                      )}
                    >
                      {veto && meta ? <meta.icon {...ICON_SM} size={12} style={{ color: meta.color }} /> : null}
                      {bare(o.ticker)}
                    </span>
                  </Tooltip>
                </li>
              )
            })}
          </ul>
        </div>
      ) : null}
      {items.length === 0 ? (
        <EmptyState
          className="my-auto"
          icon={<Newspaper {...ICON} size={18} />}
          title="No filings recorded yet"
          body="The news job reads NSE announcements from 09:00 to 21:05 IST and keeps the material ones."
        />
      ) : (
        <ul className="flex flex-col">
          {items.map((f, i) => {
            const { subject, body } = splitSummary(f.summary ?? '')
            return (
            <li key={`${f.time}-${f.ticker}-${i}`} className="grid grid-cols-[3.75rem_minmax(0,1fr)] gap-x-3 border-t border-line-subtle py-3 first:border-t-0 first:pt-0">
              <div className="pt-px">
                <p className="text-mono text-fg-1">{fmtTimeIST(f.time)}</p>
                <p className="text-[11.5px] leading-4 text-fg-3">{labelDay(dayKeyIST(f.time))}</p>
              </div>
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
                  <span className="inline-flex items-center gap-1.5 font-mono text-[13px] font-medium text-fg-1">
                    {bare(f.ticker)}
                    {inPlan.has(bare(f.ticker)) ? (
                      <span title="In today's plan" className="inline-flex">
                        <span aria-hidden className="size-1.5 rounded-full bg-accent" />
                        <span className="sr-only">In today's plan</span>
                      </span>
                    ) : null}
                  </span>
                  <EventClassBadge cls={f.class} />
                  {f.link ? <ExternalLinkA href={f.link} className="ml-auto text-[12.5px]">Filing</ExternalLinkA> : null}
                </div>
                <p className="mt-1 line-clamp-2 text-small text-fg-2">
                  {subject ? <span className="font-medium text-fg-1">{subject}. </span> : null}
                  {body}
                </p>
              </div>
            </li>
            )
          })}
        </ul>
      )}
      <div className={items.length === 0 ? 'flex items-center justify-between gap-4 border-t border-line-subtle pt-3.5' : 'mt-auto flex items-center justify-between gap-4 border-t border-line-subtle pt-3.5'}>
        <p className="text-[12.5px] leading-[18px] text-fg-3">
          {inPlan.size > 0 ? (
            <span className="inline-flex items-center gap-1.5">
              <span aria-hidden className="size-1.5 rounded-full bg-accent" /> In today's plan
            </span>
          ) : null}
        </p>
        <Link to="/news" className="tap group inline-flex items-center gap-1 whitespace-nowrap rounded-xs text-small font-medium text-accent-fg hover:underline">
          All {news.recent.length > 0 ? news.recent.length : ''} filings
          <ArrowRight {...ICON_SM} className="transition-transform duration-[120ms] ease-standard group-hover:translate-x-0.5" />
        </Link>
      </div>
    </Card>
  )
}
