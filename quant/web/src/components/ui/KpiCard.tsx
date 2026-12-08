import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { cn } from '@/lib/cn'
import { Sparkline } from '@/components/charts/Sparkline'
import { Badge } from './Badge'
import { ArrowUpRight, ICON } from './icons'
import { Delta } from './Numbers'
import { TONE_SOLID, TONE_TEXT, type Tone } from './tone'

export interface KpiCardProps {
  label: string
  value: ReactNode
  sub?: ReactNode
  delta?: { value: number; format: 'pct' | 'pts'; label?: string }
  tone?: Tone
  icon?: ReactNode
  /** Small neutral badge beside the label, e.g. "Backtest" or "Assumed". */
  caveat?: string
  spark?: number[]
  /** Makes the whole card a link (router path). */
  to?: string
  className?: string
}

/** Stat tile: overline label, the number as the loudest thing, one quiet line of context. */
export function KpiCard({ label, value, sub, delta, tone, icon, caveat, spark, to, className }: KpiCardProps) {
  const body = (
    <>
      {/*
        The head has a fixed height so the values of every card in a row share one baseline:
        one line in a roomy card; in a narrow one (a phone's two-up grid, a crowded tablet row)
        the caveat badge drops under the label and two lines are reserved whether or not it is there.
      */}
      <div className="flex min-h-[18px] items-start justify-between gap-2 @max-[13.75rem]:min-h-9">
        <div className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1 @max-[13.75rem]:flex-col @max-[13.75rem]:flex-nowrap @max-[13.75rem]:items-start @max-[13.75rem]:gap-y-0.5">
          <span className="text-overline text-fg-3">{label}</span>
          {caveat ? <Badge tone="neutral" variant="outline" className="h-[18px] px-1 text-[10.5px]">{caveat}</Badge> : null}
        </div>
        {to ? (
          <ArrowUpRight
            {...ICON}
            className="shrink-0 text-fg-disabled transition-[color,transform] duration-[120ms] ease-standard group-hover:-translate-y-px group-hover:translate-x-px group-hover:text-accent-fg"
          />
        ) : icon ? (
          <span className={cn('shrink-0 max-sm:hidden', tone ? TONE_TEXT[tone] : 'text-fg-disabled')}>{icon}</span>
        ) : null}
      </div>
      <div className="mt-3 flex items-end justify-between gap-3">
        <div className="text-display text-fg-1">{value}</div>
        {spark && spark.length > 1 ? <Sparkline values={spark} width={72} height={28} className="mb-1.5 shrink-0 max-sm:hidden" /> : null}
      </div>
      {delta ? (
        <div className="mt-2 flex flex-wrap items-baseline gap-x-1.5 text-small">
          <Delta value={delta.value} format={delta.format} />
          {delta.label ? <span className="text-fg-3">{delta.label}</span> : null}
        </div>
      ) : null}
      {sub ? (
        <div className="mt-2 flex items-start gap-2 text-small text-fg-2">
          {tone && tone !== 'neutral' ? (
            <span aria-hidden className={cn('mt-[7px] size-1.5 shrink-0 rounded-full', TONE_SOLID[tone])} />
          ) : null}
          <div className="min-w-0">{sub}</div>
        </div>
      ) : null}
    </>
  )
  const cls = cn('card @container block h-full min-w-0 p-4 sm:p-5', className)
  if (to) {
    return (
      <Link to={to} className={cn(cls, 'group transition-colors duration-[120ms] ease-standard hover:border-line')}>
        {body}
      </Link>
    )
  }
  return <div className={cls}>{body}</div>
}
