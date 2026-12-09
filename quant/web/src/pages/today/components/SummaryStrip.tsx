import type { ReactNode } from 'react'
import { cn } from '@/lib/cn'
import { fmtINR, fmtPct } from '@/lib/format'
import { tidy } from '@/lib/text'
import { modeOf } from '@/data/constants'
import type { Plan } from '@/data/types'
import { Badge, Card } from '@/components/ui'
import { guardrailValue, totalsOf } from '../lib'

interface Item {
  label: string
  value: ReactNode
  sub?: ReactNode
  badge?: string
}

/** "₹917 (18 bps)" → the figure and its bracketed note, without parsing the number (G12). */
function splitNote(v: string | null): { main: string | null; note: string | null } {
  if (!v) return { main: null, note: null }
  const m = /^(.*?)\s*\((.*)\)\s*$/.exec(v)
  return m ? { main: tidy(m[1]), note: tidy(m[2]) } : { main: tidy(v), note: null }
}

/** The one KPI row of Today: the account, and what it looks like once every order on the sheet is filled. */
export function SummaryStrip({ plan }: { plan: Plan }) {
  const t = totalsOf(plan)
  const paper = modeOf(plan.mode) === 'research'
  const costs = splitNote(guardrailValue(plan, 'Estimated costs'))
  const turnover = splitNote(guardrailValue(plan, 'One-way turnover this run'))

  const items: Item[] = [
    {
      label: 'Account',
      value: fmtINR(plan.nav),
      sub: <>Cash now <span className="tnum text-fg-2">{fmtINR(plan.cash)}</span></>,
      badge: plan.holdings_file ? undefined : 'Assumed',
    },
    {
      label: 'Invested',
      value: fmtINR(t.invested),
      sub: t.investedShare === null ? undefined : <>{fmtPct(t.investedShare)} · {t.positions} {t.positions === 1 ? 'position' : 'positions'}</>,
      badge: paper ? 'Paper' : undefined,
    },
    {
      label: 'Cash left',
      value: fmtINR(t.cashLeft),
      sub: plan.nav > 0 ? <>{fmtPct(t.cashLeft / plan.nav)} of the account</> : undefined,
    },
    {
      label: 'Est. costs',
      value: costs.main ?? fmtINR(t.estCost),
      sub: costs.note ?? `${t.orders} ${t.orders === 1 ? 'order' : 'orders'}`,
    },
    {
      label: 'Turnover',
      value: turnover.main ?? '—',
      sub: turnover.note ?? (turnover.main ? 'One way, this sheet' : 'Not in this sheet'),
    },
  ]

  return (
    <Card padding="none" as="section" aria-label="Sheet totals">
      <dl className="grid grid-cols-2 md:grid-cols-5">
        {items.map((it, i) => (
          <div
            key={it.label}
            className={cn(
              'min-w-0 border-line-subtle px-4 py-3 sm:px-5',
              // Hairlines between cells at both column counts (2 and 5), none on the outer edge.
              i % 2 === 1 ? 'border-l' : 'border-l-0',
              i >= 2 ? 'border-t' : 'border-t-0',
              i === items.length - 1 && 'max-md:col-span-2',
              i !== 0 ? 'md:border-l' : 'md:border-l-0',
              'md:border-t-0',
            )}
          >
            <dt className="flex min-h-[18px] flex-wrap items-center gap-x-2 gap-y-1 text-overline text-fg-3">
              {it.label}
              {it.badge ? (
                <Badge tone="neutral" variant="outline" className="h-[18px] px-1 text-[10.5px] normal-case tracking-normal">
                  {it.badge}
                </Badge>
              ) : null}
            </dt>
            <dd className="mt-1">
              <span className="tnum block text-[19px] font-semibold leading-7 tracking-[-0.01em] text-fg-1">{it.value}</span>
              {it.sub ? <span className="block text-[12.5px] leading-[18px] text-fg-3">{it.sub}</span> : null}
            </dd>
          </div>
        ))}
      </dl>
    </Card>
  )
}
