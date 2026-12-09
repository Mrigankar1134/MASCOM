import { useMemo } from 'react'
import { cn } from '@/lib/cn'
import { DASH, fmtNum, fmtPct, fmtPts, fmtX } from '@/lib/format'
import { STRATEGY_META } from '@/data/constants'
import type { PerformanceView, StrategyKey, StrategySummary } from '@/data/types'
import { StrategySwatch } from '@/components/domain'
import { Badge, Card, CardHeader, DataTable, type Column } from '@/components/ui'
import { isRealFund, type Basis } from '../lib'

const nameOf = (s: StrategySummary): string => STRATEGY_META[s.key as StrategyKey]?.label ?? s.label
const basisOf = (s: StrategySummary, basis: Basis): string =>
  isRealFund(s.key) ? 'Real fund' : basis === 'pit' ? 'Backtest, point-in-time universe' : "Backtest on today's stock list"
const taxCost = (s: StrategySummary): number => s.cagr_pre_tax - s.cagr_after_tax
const pct = (v: number | null) => fmtPct(v, { signed: true })
const dash = <span className="text-fg-3">{DASH}</span>

function Name({ s, basis }: { s: StrategySummary; basis: Basis }) {
  return (
    <span className="inline-flex min-w-0 items-center gap-2.5" title={s.label}>
      <StrategySwatch k={s.key} />
      <span className="flex min-w-0 flex-col">
        <span className={cn('leading-5 text-fg-1', s.key === 'plan' && 'font-semibold')}>{nameOf(s)}</span>
        <span className="font-sans text-[12px] leading-4 text-fg-3">{basisOf(s, basis)}</span>
      </span>
    </span>
  )
}

/** After-tax return with a thin bar: the column the table is sorted by, readable at a glance. */
function AfterTax({ s, max }: { s: StrategySummary; max: number }) {
  const w = max > 0 ? Math.max(0, Math.min(1, s.cagr_after_tax / max)) : 0
  return (
    <span className="inline-flex items-center justify-end gap-3">
      <span aria-hidden className="relative h-1.5 w-16 overflow-hidden rounded-full bg-surface-2 max-xl:hidden">
        <span
          className={cn('absolute inset-y-0 left-0 rounded-full', s.key === 'plan' ? 'bg-accent' : 'bg-chart-muted')}
          style={{ width: `${w * 100}%` }}
        />
      </span>
      <span className="font-semibold text-fg-1">{pct(s.cagr_after_tax)}</span>
    </span>
  )
}

function MobileCard({ s, basis }: { s: StrategySummary; basis: Basis }) {
  const stats: [string, string][] = [
    ['Before tax', pct(s.cagr_pre_tax)],
    ['Lost to tax', fmtPts(-taxCost(s))],
    ['Sharpe', fmtNum(s.sharpe, 2)],
    ['Max drawdown', fmtPct(s.max_drawdown)],
    ['Volatility', fmtPct(s.volatility)],
    ['Turnover a year', fmtX(s.turnover)],
  ]
  return (
    <div className="flex flex-col gap-3">
      <div className="flex items-start justify-between gap-3">
        <Name s={s} basis={basis} />
        <div className="shrink-0 text-right">
          <div className="tnum text-h2 text-fg-1">{pct(s.cagr_after_tax)}</div>
          <div className="text-[12px] leading-4 text-fg-3">a year, after tax</div>
        </div>
      </div>
      <dl className="grid grid-cols-3 gap-x-3 gap-y-2.5">
        {stats.map(([label, value]) => (
          <div key={label} className="min-w-0">
            <dt className="truncate text-[12px] leading-4 text-fg-3">{label}</dt>
            <dd className={cn('text-mono mt-0.5', value === DASH ? 'text-fg-3' : 'text-fg-1')}>{value}</dd>
          </div>
        ))}
      </dl>
    </div>
  )
}

/** Every strategy in the file, before and after tax, with risk and trading. Sorted by what you keep. */
export function SummaryTable({ perf, basis }: { perf: PerformanceView; basis: Basis }) {
  const max = Math.max(0, ...perf.summary.map((s) => s.cagr_after_tax))
  const columns = useMemo<Column<StrategySummary>[]>(
    () => [
      { id: 'strategy', header: 'Strategy', accessor: nameOf, cell: (s) => <Name s={s} basis={basis} />, sticky: true },
      {
        id: 'cagr_pre_tax', header: 'Before tax', headerTitle: 'Compound annual growth before tax, after trading costs.',
        accessor: (s) => s.cagr_pre_tax, cell: (s) => pct(s.cagr_pre_tax), align: 'right', sortDescFirst: true,
      },
      {
        id: 'cagr_after_tax', header: 'After tax', headerTitle: 'Compound annual growth after Indian capital-gains tax, with everything sold at the end.',
        accessor: (s) => s.cagr_after_tax, cell: (s) => <AfterTax s={s} max={max} />, align: 'right', sortDescFirst: true,
      },
      {
        id: 'tax', header: 'Lost to tax', headerTitle: 'Before-tax minus after-tax growth, in percentage points a year.',
        accessor: (s) => -taxCost(s), cell: (s) => <span className="text-fg-2">{fmtPts(-taxCost(s))}</span>, align: 'right', sortDescFirst: true,
      },
      {
        id: 'sharpe', header: 'Sharpe', headerTitle: 'Return per unit of volatility, from daily returns before tax. Higher is better.',
        accessor: (s) => s.sharpe, cell: (s) => (s.sharpe === null ? dash : fmtNum(s.sharpe, 2)), align: 'right', sortDescFirst: true,
      },
      {
        id: 'max_drawdown', header: 'Max drawdown', headerTitle: 'Deepest fall from a peak, on daily closes.',
        accessor: (s) => s.max_drawdown, cell: (s) => (s.max_drawdown === null ? dash : fmtPct(s.max_drawdown)), align: 'right',
        sortDescFirst: true,
      },
      {
        id: 'volatility', header: 'Volatility', headerTitle: 'Annualised standard deviation of daily returns.',
        accessor: (s) => s.volatility, cell: (s) => (s.volatility === null ? dash : fmtPct(s.volatility)), align: 'right',
      },
      {
        id: 'turnover', header: 'Turnover a year', headerTitle: 'How many times the portfolio is traded in a year. Not measured for the funds.',
        accessor: (s) => s.turnover, cell: (s) => (s.turnover === null ? dash : fmtX(s.turnover)), align: 'right', sortDescFirst: true,
      },
    ],
    [max, basis],
  )
  const top = perf.summary.reduce<StrategySummary | null>((a, s) => (a === null || s.cagr_after_tax > a.cagr_after_tax ? s : a), null)
  const y0 = perf.period[0].slice(0, 4)
  const y1 = perf.period[1].slice(0, 4)

  return (
    <Card padding="none" className="overflow-hidden">
      <CardHeader
        className="mb-0 px-4 pb-4 pt-4 sm:px-5 sm:pt-5"
        title="Before and after tax"
        badge={<Badge tone="neutral" variant="outline">Backtest</Badge>}
        description={
          top && top.key !== 'plan'
            ? `Sorted by what you keep after tax. ${nameOf(top)} is on top; the plan is the marked row.`
            : 'Sorted by what you keep after tax. The plan is the marked row.'
        }
      />
      <div className="border-t border-line-subtle">
        <DataTable
          columns={columns}
          rows={perf.summary}
          rowKey={(s) => s.key}
          caption="Strategy summary: growth before and after tax, Sharpe, drawdown, volatility and turnover"
          initialSort={{ id: 'cagr_after_tax', dir: 'desc' }}
          stickyHeader={false}
          rowTone={(s) => (s.key === 'plan' ? 'accent' : undefined)}
          mobileCard={(s) => <MobileCard s={s} basis={basis} />}
          mobileSort
          footer={
            <>
              Compound annual growth, {y0}–{y1}. Funds pay long-term tax at the end and an expense ratio. Sharpe, drawdown and
              volatility use daily returns before tax.
            </>
          }
        />
      </div>
    </Card>
  )
}
