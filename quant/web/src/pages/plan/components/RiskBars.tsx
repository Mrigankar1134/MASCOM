import { cn } from '@/lib/cn'
import { fmtPct } from '@/lib/format'
import { sectorLabel } from '@/data/constants'
import type { BlotterRow } from '../lib'

/**
 * Ranked bars (share of risk) with a tick (share of money) on one scale, and both numbers in
 * labelled columns. Local twin of HBarList for the two-measure case: the tick's value is printed,
 * not left to a tooltip. Kept local: see "Decisions on the builders' notes" in README.md.
 */
export function RiskBars({ rows, max }: { rows: BlotterRow[]; max: number }) {
  const pct = (v: number) => `${Math.max(0, Math.min(1, v / (max || 1))) * 100}%`
  const head = 'pb-1.5 text-[11.5px] font-medium leading-4 text-fg-3'
  return (
    <div
      role="table"
      aria-label="Share of portfolio risk and weight by stock"
      className="grid items-center gap-x-3 sm:gap-x-4"
      style={{ gridTemplateColumns: 'minmax(0, max-content) minmax(56px, 1fr) max-content max-content' }}
    >
      <div role="row" className="contents">
        <span role="columnheader" className={head}>Stock</span>
        <span role="columnheader" className={head}>
          <span className="sr-only">Chart</span>
        </span>
        <span role="columnheader" className={cn(head, 'inline-flex items-center justify-end gap-1.5')}>
          <span aria-hidden className="h-2 w-3 rounded-r-[3px] bg-chart-muted" />
          Risk
        </span>
        <span role="columnheader" className={cn(head, 'inline-flex items-center justify-end gap-1.5')}>
          <span aria-hidden className="h-3 w-0.5 rounded-full bg-fg-1" />
          Weight
        </span>
      </div>
      {rows.map((r, i) => {
        const risk = r.risk ?? 0
        const over = risk > r.moneyWeight
        return (
          <div
            key={r.order.ticker}
            role="row"
            className="group/risk contents"
            title={`${r.ticker} (${sectorLabel(r.order.sector)}): ${fmtPct(risk)} of the risk, ${fmtPct(r.moneyWeight)} of the money`}
          >
            <span role="cell" className="truncate py-1.5 font-mono text-[13px] font-medium leading-5 text-fg-1">
              {r.ticker}
            </span>
            <span role="cell" className="relative h-8">
              <span aria-hidden className="absolute inset-y-0 left-0 w-px bg-chart-axis" />
              <span
                aria-hidden
                className={cn(
                  'absolute left-0 top-1/2 h-2.5 -translate-y-1/2 rounded-r-[4px] transition-[filter] duration-[120ms] ease-standard group-hover/risk:brightness-125',
                  i === 0 ? 'bg-accent' : 'bg-chart-muted',
                )}
                style={{ width: pct(risk), minWidth: risk > 0 ? 2 : 0 }}
              />
              <span
                aria-hidden
                className="absolute top-1/2 h-4 w-0.5 -translate-x-1/2 -translate-y-1/2 rounded-full bg-fg-1"
                style={{ left: pct(r.moneyWeight), boxShadow: '0 0 0 2px var(--surface-1)' }}
              />
            </span>
            <span role="cell" className="text-mono text-right text-fg-1">
              {fmtPct(risk)}
              <span className="sr-only">{over ? ' (more than its weight)' : ''}</span>
            </span>
            <span role="cell" className="text-mono text-right text-fg-2">{fmtPct(r.moneyWeight)}</span>
          </div>
        )
      })}
    </div>
  )
}
