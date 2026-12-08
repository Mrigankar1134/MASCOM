import { fmtNum } from '@/lib/format'
import type { TrackerCurrent } from '@/data/types'
import { ChartCard, niceTicks } from '@/components/charts'
import { ColumnChart } from '@/components/charts/recharts'
import { EmptyState } from '@/components/ui'
import { useIsLg } from '@/lib/useMediaQuery'

const mean = (xs: number[]) => (xs.length ? xs.reduce((s, v) => s + v, 0) / xs.length : 0)

/** Average IC by the time of the prediction. The title states the pattern only when the data shows it. */
export function SnapshotIc({ current }: { current: TrackerCurrent }) {
  const snaps = current.by_snapshot ?? []
  const desktop = useIsLg()
  if (snaps.length === 0) {
    return <EmptyState variant="card" title="No snapshot breakdown yet" body="tracker.json has no by_snapshot rows." />
  }
  const first = snaps[0]
  const last = snaps[snaps.length - 1]
  const low = snaps.reduce((m, s) => (s.ic < m.ic ? s : m), first)
  const third = Math.max(1, Math.floor(snaps.length / 3))
  const rises = mean(snaps.slice(-third).map((s) => s.ic)) > mean(snaps.slice(0, third).map((s) => s.ic))
  const ticks = niceTicks(0, Math.max(...snaps.map((s) => s.ic)) * 1.12, 4)

  return (
    <ChartCard
      className="h-full"
      title={rises ? 'Later snapshots predict the close better' : 'IC by snapshot time'}
      subtitle="Average IC by time of prediction (IST)."
      honesty="backtest"
      summary={
        `Average rank correlation by snapshot time: ${fmtNum(first.ic, 3)} at ${first.snapshot}, ${fmtNum(last.ic, 3)} at ${last.snapshot}, ` +
        `lowest ${fmtNum(low.ic, 3)} at ${low.snapshot}.`
      }
      caption="Each snapshot predicts the move from that time to the close, against NIFTY. Later ones have less of the day left to guess."
      table={{
        columns: [
          { key: 'snapshot', label: 'Snapshot (IST)' },
          { key: 'ic', label: 'Average IC', format: (v) => fmtNum(v as number, 3) },
        ],
        rows: snaps.map((s) => ({ snapshot: s.snapshot, ic: s.ic })),
      }}
    >
      <ColumnChart
        height={desktop ? 352 : 240}
        data={snaps.map((s) => ({ snapshot: s.snapshot, ic: s.ic }))}
        xKey="snapshot"
        series={[{ key: 'ic', label: 'Average IC', color: 'var(--chart-muted)' }]}
        yFormat={(v) => fmtNum(v, 3)}
        xTicks={snaps.filter((_, i) => i % 2 === 0).map((s) => s.snapshot)}
        yDomain={[0, ticks[ticks.length - 1]]}
        yTicks={ticks}
        tooltipFormat={(v) => fmtNum(v, 3)}
        tooltipLabelFormat={(x) => `${x} IST`}
        labelLastAndExtremes
      />
    </ChartCard>
  )
}
