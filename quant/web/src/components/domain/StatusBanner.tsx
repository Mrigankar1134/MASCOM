import { cn } from '@/lib/cn'
import { fmtDate, fmtWeekday } from '@/lib/dates'
import { STATUS_META } from '@/data/constants'
import type { Plan } from '@/data/types'
import { CalendarClock, ICON, ShieldHalf } from '@/components/ui/icons'
import { TONE_SOLID, TONE_TEXT } from '@/components/ui/tone'

export interface StatusBannerProps { plan: Plan; className?: string }

/** The answer to "is the system healthy?": status word, what it means, and today's rebalance facts. */
export function StatusBanner({ plan, className }: StatusBannerProps) {
  const meta = STATUS_META[plan.status] ?? STATUS_META.ACTIVE
  const Icon = meta.icon
  const rebalance = plan.rebalance_due
    ? `Due today${plan.last_rebalance ? ` (last ${fmtDate(plan.last_rebalance)})` : ''}`
    : plan.next_rebalance
      ? `Not due; next about ${fmtDate(plan.next_rebalance)}`
      : 'Not due'
  return (
    <section
      aria-label="Plan status"
      className={cn('card relative overflow-hidden', className)}
    >
      <span aria-hidden className={cn('absolute inset-y-0 left-0 w-[3px]', TONE_SOLID[meta.tone])} />
      <div className="flex flex-col gap-5 py-5 pl-6 pr-5 sm:py-6 sm:pl-7 sm:pr-6 lg:flex-row lg:items-center lg:justify-between lg:gap-10">
        <div className="min-w-0">
          <p className="text-overline text-fg-3">Plan status</p>
          <div className="mt-2 flex items-center gap-3">
            <Icon aria-hidden size={28} strokeWidth={1.75} className={cn('shrink-0', TONE_TEXT[meta.tone])} />
            <p className="text-display text-fg-1">{meta.word}</p>
          </div>
          <p className="mt-2 max-w-[60ch] text-body text-fg-2">{meta.sentence}</p>
          {plan.status === 'PAUSED' && plan.reasons.length > 0 ? (
            <ul className="mt-2 flex list-disc flex-col gap-1 pl-5 text-body text-fg-1 marker:text-fg-3">
              {plan.reasons.map((r, i) => (
                <li key={i}>{r}</li>
              ))}
            </ul>
          ) : null}
        </div>
        <div className="shrink-0 border-t border-line-subtle pt-4 lg:min-w-[340px] lg:border-l lg:border-t-0 lg:pl-10 lg:pt-0">
          <dl className="grid grid-cols-2 gap-x-8 gap-y-3">
            <div className="min-w-0">
            <dt className="text-overline text-fg-3">Sheet for</dt>
            <dd className="mt-1 text-h3 text-fg-1">
              {fmtDate(plan.date)}
              <span className="ml-1.5 font-normal text-fg-3">{fmtWeekday(plan.date)}</span>
            </dd>
          </div>
            <div className="min-w-0">
            <dt className="text-overline text-fg-3">Rebalance</dt>
            <dd className="mt-1 flex items-center gap-1.5 text-h3 text-fg-1">
              <CalendarClock {...ICON} className={cn('shrink-0', plan.rebalance_due ? 'text-accent-fg' : 'text-fg-3')} />
              <span>{rebalance}</span>
            </dd>
          </div>
          </dl>
          {plan.crash_trim ? (
            <p className="mt-3 flex items-center gap-1.5 text-small text-fg-1">
              <ShieldHalf {...ICON} className="shrink-0 text-warn" />
              Crash-risk trim to half size today
            </p>
          ) : null}
        </div>
      </div>
    </section>
  )
}
