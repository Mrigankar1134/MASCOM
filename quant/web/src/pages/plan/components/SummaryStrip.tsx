import type { ReactNode } from 'react'
import { cn } from '@/lib/cn'
import { fmtINR, fmtPct } from '@/lib/format'
import type { Plan } from '@/data/types'
import { Badge, Card, Meter } from '@/components/ui'
import { guardrailValue, totalsOf } from '../lib'

interface Item {
  label: string
  value: ReactNode
  sub?: ReactNode
  badge?: string
  extra?: ReactNode
}

/** "₹917 (18 bps)" → the figure and its bracketed note, without parsing the number (G12). */
function splitNote(v: string | null): { main: string; note: string | null } {
  if (!v) return { main: '—', note: null }
  const m = /^(.*?)\s*\((.*)\)\s*$/.exec(v)
  return m ? { main: m[1], note: m[2] } : { main: v, note: null }
}

/** The sheet's totals: what the account looks like once every order is filled. */
export function SummaryStrip({ plan }: { plan: Plan }) {
  const t = totalsOf(plan)
  const costs = splitNote(guardrailValue(plan, 'Estimated costs'))
  const tax = splitNote(guardrailValue(plan, 'Estimated tax on sales'))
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
      sub: t.investedShare === null ? undefined : <>{fmtPct(t.investedShare)} · {t.positions} positions</>,
      extra:
        t.investedShare === null ? undefined : (
          <Meter
            bare
            className="mt-2 max-w-40"
            value={t.investedShare}
            label="Share of the account invested after orders"
            valueLabel={fmtPct(t.investedShare)}
          />
        ),
    },
    {
      label: 'Cash left',
      value: fmtINR(t.cashLeft),
      sub: plan.nav > 0 ? <>{fmtPct(t.cashLeft / plan.nav)} of the account</> : undefined,
    },
    { label: 'Est. costs', value: costs.main, sub: costs.note ?? undefined },
    { label: 'Est. tax on sales', value: tax.main, sub: tax.note ?? (tax.main !== '—' && t.sellValue === 0 ? 'Nothing is sold' : undefined) },
    { label: 'One-way turnover', value: turnover.main, sub: turnover.note ?? (turnover.main !== '—' ? 'This run' : undefined) },
  ]

  return (
    <Card padding="none" as="section" aria-label="Sheet totals">
      <dl className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6">
        {items.map((it, i) => (
          <div
            key={it.label}
            className={cn(
              'min-w-0 border-line-subtle px-4 py-3.5 sm:px-5 sm:py-4',
              // Hairlines between cells at every column count (2, 3, 6), none on the outer edge.
              // Each breakpoint sets both sides explicitly, so no two utilities compete.
              i % 2 === 1 ? 'border-l' : 'border-l-0',
              i >= 2 ? 'border-t' : 'border-t-0',
              i % 3 !== 0 ? 'md:border-l' : 'md:border-l-0',
              i >= 3 ? 'md:border-t' : 'md:border-t-0',
              i !== 0 ? 'xl:border-l' : 'xl:border-l-0',
              'xl:border-t-0',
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
            <dd className="mt-1.5">
              <span className="tnum block text-[20px] font-semibold leading-7 tracking-[-0.01em] text-fg-1">{it.value}</span>
              {it.sub ? <span className="mt-0.5 block text-[12.5px] leading-[18px] text-fg-3">{it.sub}</span> : null}
              {it.extra}
            </dd>
          </div>
        ))}
      </dl>
    </Card>
  )
}
