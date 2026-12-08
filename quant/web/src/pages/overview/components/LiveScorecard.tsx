import { fmtInt } from '@/lib/format'
import type { DataState } from '@/data/useData'
import type { Tracker } from '@/data/types'
import { StrategySwatch } from '@/components/domain'
import { Badge, Card, CardHeader } from '@/components/ui'
import { Hourglass, ICON, ICON_SM } from '@/components/ui/icons'

/**
 * The live scorecard is not in the data contract yet (G15), so this block says so plainly:
 * no numbers, no fake series, just what will be measured and why it matters.
 */
export function LiveScorecard({ tracker }: { tracker: DataState<Tracker> }) {
  const liveDays = tracker.status === 'ready' ? tracker.data.live_days.length : 0
  return (
    <Card className="flex h-full flex-col">
      <CardHeader
        title="Live scorecard"
        as="h2"
        badge={<Badge tone="neutral" icon={<Hourglass {...ICON_SM} size={12} />}>Not started</Badge>}
        className="mb-3"
      />
      <p className="text-small text-fg-2">
        Once you trade and save <span className="font-mono text-[12.5px] text-fg-1">holdings.json</span>, the sheet tracks the account
        against NIFTYBEES, the Momentum 30 ETF and the equal-weight basket.{' '}
        <span className="text-fg-1">That record, not the backtest, is the test that matters.</span>
      </p>
      <div className="relative mt-4 flex min-h-[172px] flex-1 flex-col overflow-hidden rounded-md border border-dashed border-line bg-surface-2/50">
        {/* A quiet, empty frame: gridlines with nothing plotted. It will hold the real record. */}
        <svg aria-hidden preserveAspectRatio="none" viewBox="0 0 100 100" className="absolute inset-x-4 inset-y-5 h-[calc(100%-40px)] w-[calc(100%-32px)]">
          {[0, 33.3, 66.6].map((y) => (
            <line key={y} x1="0" x2="100" y1={y} y2={y} stroke="var(--chart-grid)" strokeWidth="1" vectorEffect="non-scaling-stroke" />
          ))}
          <line x1="0" x2="100" y1="100" y2="100" stroke="var(--chart-axis)" strokeWidth="1" vectorEffect="non-scaling-stroke" />
        </svg>
        <div className="relative m-auto my-auto flex max-w-[calc(100%-32px)] flex-col items-center gap-2 rounded-md border border-line-subtle bg-surface-1 px-5 py-4 text-center">
          <span aria-hidden className="flex size-9 items-center justify-center rounded-md bg-surface-2 text-fg-3">
            <Hourglass {...ICON} size={18} />
          </span>
          <p className="text-h3 text-fg-1">No live record yet</p>
          <p className="text-[12.5px] leading-[18px] text-fg-3">The first point appears after the first saved trade.</p>
        </div>
      </div>
      <table className="mt-4 w-full text-small">
        <caption className="sr-only">Live scorecard: no values yet</caption>
        <thead>
          <tr className="text-[12px] text-fg-3">
            <th scope="col" className="pb-1.5 text-left font-medium">Will be measured against</th>
            <th scope="col" className="pb-1.5 text-right font-medium">Since start</th>
          </tr>
        </thead>
        <tbody>
          <tr className="border-t border-line-subtle">
            <th scope="row" className="py-2 text-left font-medium text-fg-1">Your account</th>
            <td className="text-mono py-2 text-right text-fg-3">—</td>
          </tr>
          {(['niftybees', 'momentum_etf', 'ew100'] as const).map((k) => (
            <tr key={k} className="border-t border-line-subtle">
              <th scope="row" className="py-2 text-left font-normal text-fg-2">
                <StrategySwatch k={k} label className="[&>span:last-child]:font-normal [&>span:last-child]:text-fg-2" />
              </th>
              <td className="text-mono py-2 text-right text-fg-3">—</td>
            </tr>
          ))}
        </tbody>
      </table>
      {liveDays > 0 ? (
        <p className="mt-3 text-[12.5px] leading-[18px] text-fg-3">
          Intraday tracker: <span className="tnum text-fg-1">{fmtInt(liveDays)}</span> live {liveDays === 1 ? 'day' : 'days'} recorded.
        </p>
      ) : null}
    </Card>
  )
}
