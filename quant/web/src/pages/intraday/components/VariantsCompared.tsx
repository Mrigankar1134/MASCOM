import { cn } from '@/lib/cn'
import { fmtInt, fmtNum, fmtPct, fmtT } from '@/lib/format'
import type { TrackerVariant } from '@/data/types'
import { ChartCard } from '@/components/charts'
import { Badge, EmptyState } from '@/components/ui'

// A local variant of HBarList: two measures per row (IC and the top-minus-bottom spread), each on
// its own zero-based scale, with full-width labels that wrap instead of truncating. Kept local: see README.md.

function split(label: string): { text: string; current: boolean } {
  const current = /\(current\)/i.test(label)
  return { text: current ? label.replace(/\s*\(current\)\s*/i, ' ').trim() : label, current }
}

function Measure({ name, value, max, label, t, current }: { name: string; value: number; max: number; label: string; t: string; current: boolean }) {
  const w = `${Math.max(0, Math.min(1, value / (max || 1))) * 100}%`
  return (
    <div className="grid grid-cols-[84px_minmax(40px,1fr)_auto] items-center gap-x-2.5">
      <span className="text-[12px] leading-4 text-fg-3">{name}</span>
      <span aria-hidden className="relative h-4">
        <span className="absolute inset-y-0 left-0 w-px bg-chart-axis" />
        <span
          className={cn('absolute left-0 top-1/2 h-2.5 -translate-y-1/2 rounded-r-[4px]', current ? 'bg-accent' : 'bg-chart-muted')}
          style={{ width: w, minWidth: value > 0 ? 2 : 0 }}
        />
      </span>
      <span className="whitespace-nowrap text-right">
        <span className={cn('text-mono text-fg-1', current && 'font-semibold')}>{label}</span>
        <span className="ml-2 inline-block min-w-[4.5ch] text-right font-mono text-[12px] leading-4 text-fg-3">{t}</span>
      </span>
    </div>
  )
}

/** Every tracker variant on the same sessions: rank correlation and the daily top-minus-bottom spread. */
export function VariantsCompared({ comparison, currentKey }: { comparison: TrackerVariant[]; currentKey: string | undefined }) {
  if (comparison.length === 0) {
    return <EmptyState variant="card" title="No variants to compare yet" body="tracker.json has no comparison rows." />
  }
  const icMax = Math.max(...comparison.map((v) => v.ic), 1e-9)
  const tmbMax = Math.max(...comparison.map((v) => v.tmb), 1e-9)
  const days = [...new Set(comparison.map((v) => v.days))]
  const cur = comparison.find((v) => v.key === currentKey)
  const pct2 = (v: number) => fmtPct(v, { digits: 2, signed: true })

  return (
    <ChartCard
      className="h-full"
      title="Variants compared"
      subtitle={days.length === 1 ? `Same ${fmtInt(days[0])} sessions.` : 'Each variant over its own sessions.'}
      honesty="backtest"
      summary={
        cur
          ? `${comparison.length} tracker variants. The current one, ${split(cur.label).text}, has the highest rank correlation at ${fmtNum(cur.ic, 3)} (${fmtT(cur.ic_t)}) and a daily top-minus-bottom spread of ${pct2(cur.tmb)} (${fmtT(cur.tmb_t)}).`
          : `${comparison.length} tracker variants compared on rank correlation and the daily top-minus-bottom spread.`
      }
      caption="IC: rank correlation of predictions with the move to the close. Top − bottom: top fifth minus bottom fifth, a day, before costs."
      table={{
        columns: [
          { key: 'label', label: 'Variant' },
          { key: 'ic', label: 'IC', format: (v) => fmtNum(v as number, 3) },
          { key: 'ic_t', label: 'IC t', format: (v) => fmtNum(v as number, 1) },
          { key: 'tmb', label: 'Top − bottom, a day', format: (v) => pct2(v as number) },
          { key: 'tmb_t', label: 'Top − bottom t', format: (v) => fmtNum(v as number, 1) },
          { key: 'pos', label: 'Days with IC above 0', format: (v) => fmtPct(v as number, { digits: 0 }) },
          { key: 'days', label: 'Sessions', format: (v) => fmtInt(v as number) },
        ],
        rows: comparison.map((v) => ({ label: v.label, ic: v.ic, ic_t: v.ic_t, tmb: v.tmb, tmb_t: v.tmb_t, pos: v.ic_pos_share, days: v.days })),
      }}
    >
      <ul aria-label="Tracker variants: rank correlation and top-minus-bottom spread">
        {comparison.map((v) => {
          const current = v.key === currentKey
          const { text } = split(v.label)
          return (
            <li
              key={v.key}
              className={cn(
                '-mx-2 px-2 py-3',
                current ? 'rounded-sm bg-accent-soft/50 shadow-[inset_2px_0_0_var(--accent)]' : 'border-t border-line-subtle first:border-t-0',
              )}
            >
              <div className="mb-2 flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
                <span className="flex min-w-0 items-center gap-2">
                  <span className={cn('text-small', current ? 'font-semibold text-fg-1' : 'font-medium text-fg-1')}>{text}</span>
                  {current ? <Badge tone="accent" dot={false} className="h-[18px] px-1.5 text-[11px]">Current</Badge> : null}
                </span>
                <span className="whitespace-nowrap text-[12px] leading-4 text-fg-3">
                  <span className="tnum text-fg-2">{fmtPct(v.ic_pos_share, { digits: 0 })}</span> of days positive
                </span>
              </div>
              <div className="flex flex-col gap-1">
                <Measure name="IC" value={v.ic} max={icMax} label={fmtNum(v.ic, 3)} t={fmtT(v.ic_t)} current={current} />
                <Measure name="Top − bottom" value={v.tmb} max={tmbMax} label={pct2(v.tmb)} t={fmtT(v.tmb_t)} current={current} />
              </div>
            </li>
          )
        })}
      </ul>
    </ChartCard>
  )
}
