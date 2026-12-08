import { useMemo } from 'react'
import { fmtDate, tToIso } from '@/lib/dates'
import { fmtInt, fmtNum, fmtPct, fmtSignedNum } from '@/lib/format'
import { toRows } from '@/lib/series'
import type { TrackerCurrent, TrackerVariant } from '@/data/types'
import { ChartCard, ChartLegend } from '@/components/charts'
import { TimeSeriesChart } from '@/components/charts/recharts'
import { useIsLg } from '@/lib/useMediaQuery'

// The daily columns sit behind the average: a lighter tint of the muted mark keeps the line readable.
const BAR = 'color-mix(in oklab, var(--chart-muted) 62%, transparent)'

/** Daily rank correlation as thin columns from zero, under its 20-day average. Leading nulls break the line. */
export function DailyIc({ current, cur }: { current: TrackerCurrent; cur: TrackerVariant | undefined }) {
  const dates = current.dates ?? []
  const ic = current.ic ?? []
  const roll = current.ic_roll20 ?? []
  // On a narrow plot the mean label would sit on the line itself; the caption names it instead.
  const desktop = useIsLg()

  const rows = useMemo(() => toRows(dates, { ic, roll }), [dates, ic, roll])
  // Tight tenths around the daily values, so the 20-day line is not flattened by an over-wide axis.
  const axis = useMemo(() => {
    const vals = ic.filter((v) => Number.isFinite(v))
    if (vals.length === 0) return null
    const lo = Math.min(0, Math.floor(Math.min(...vals) * 10) / 10)
    const hi = Math.max(0.1, Math.ceil(Math.max(...vals) * 10) / 10)
    const ticks: number[] = []
    for (let i = Math.round(lo * 10); i <= Math.round(hi * 10); i++) ticks.push(i / 10)
    return { domain: [lo, hi] as [number, number], ticks }
  }, [ic])
  const firstRoll = roll.findIndex((v) => typeof v === 'number')
  const best = rows.reduce<{ t: number; v: number } | null>((m, r) => (typeof r.ic === 'number' && (m === null || r.ic > m.v) ? { t: r.t, v: r.ic } : m), null)
  const worst = rows.reduce<{ t: number; v: number } | null>((m, r) => (typeof r.ic === 'number' && (m === null || r.ic < m.v) ? { t: r.t, v: r.ic } : m), null)

  return (
    <ChartCard
      title="Daily rank correlation"
      subtitle="How well the morning-to-afternoon predictions ranked the close, each day."
      honesty="backtest"
      legend={
        <ChartLegend
          items={[
            { key: 'roll', label: '20-day average', color: 'var(--accent)', emphasis: true },
            { key: 'ic', label: 'Daily IC', color: BAR, shape: 'rect' },
          ]}
        />
      }
      summary={
        `Daily rank correlation over ${fmtInt(rows.length)} sessions` +
        (cur ? `: the mean is ${fmtNum(cur.ic, 3)} and ${fmtPct(cur.ic_pos_share, { digits: 0 })} of days are above zero` : '') +
        (best && worst ? `. The best day was ${fmtSignedNum(best.v, 2)} and the worst ${fmtSignedNum(worst.v, 2)}.` : '.')
      }
      caption={
        <>
          {cur ? (
            <>
              {fmtPct(cur.ic_pos_share, { digits: 0 })} of days above zero; the thin line just above zero is the mean, {fmtNum(cur.ic, 3)}.{' '}
            </>
          ) : null}
          Single days swing widely either way; the edge only shows in the average.
          {firstRoll > 0 ? <> The average needs {fmtInt(firstRoll + 1)} sessions, so its line starts on {fmtDate(dates[firstRoll])}.</> : null}
        </>
      }
      table={{
        columns: [
          { key: 'date', label: 'Session', format: (v) => fmtDate(String(v)) },
          { key: 'ic', label: 'Daily IC', format: (v) => fmtSignedNum(v as number, 3) },
          { key: 'roll', label: '20-day average', format: (v) => fmtSignedNum(v as number, 3) },
        ],
        rows: rows.map((r) => ({ date: tToIso(r.t), ic: r.ic, roll: r.roll })),
      }}
    >
      <TimeSeriesChart
        height={320}
        data={rows}
        series={[{ key: 'roll', label: '20-day average', color: 'var(--accent)', emphasis: true }]}
        bars={{ key: 'ic', color: BAR, label: 'Daily IC' }}
        yDomain={axis?.domain}
        yTicks={axis?.ticks}
        yFormat={(v) => fmtNum(v, 1)}
        tooltipFormat={(v) => fmtSignedNum(v, 3)}
        refLines={[{ y: 0 }, ...(cur ? [{ y: cur.ic, label: desktop ? `Mean ${fmtNum(cur.ic, 3)}` : undefined }] : [])]}
      />
    </ChartCard>
  )
}
