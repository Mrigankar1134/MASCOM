import { useMemo } from 'react'
import { fmtDate, tToIso } from '@/lib/dates'
import { fmtInt, fmtNum, fmtPct, fmtPts } from '@/lib/format'
import { toRows } from '@/lib/series'
import type { TrackerCurrent } from '@/data/types'
import { ChartCard, ChartLegend, fmtAxisPct } from '@/components/charts'
import { TimeSeriesChart } from '@/components/charts/recharts'


/**
 * The honest chart of the page: the running sum of the daily spread against what it would
 * cost to trade it. tmb_cum is a sum of daily average spreads (not a compounded, tradable
 * return), and the cost line is cost_floor × (number of sessions so far), summed the same way.
 */
export function CumulativeSpread({ current, costFloor }: { current: TrackerCurrent; costFloor: number }) {
  const dates = current.dates ?? []
  const tmb = current.tmb_cum ?? []

  const rows = useMemo(
    () => toRows(dates, { tmb, cost: dates.map((_, i) => costFloor * (i + 1)) }),
    [dates, tmb, costFloor],
  )
  const n = rows.length
  const endTmb = n ? rows[n - 1].tmb : null
  const endCost = n ? rows[n - 1].cost : null
  const below = endTmb !== null && endCost !== null && endTmb < endCost

  return (
    <ChartCard
      title={below ? 'The signal does not cover its costs' : 'The spread against the cost floor'}
      subtitle="Running sum of the daily spread between predicted winners and losers."
      honesty="backtest"
      legend={
        <ChartLegend
          items={[
            { key: 'tmb', label: 'Top fifth minus bottom fifth, before costs', color: 'var(--accent)', emphasis: true },
            { key: 'cost', label: 'Cost of one round trip a day', color: 'var(--chart-muted)', shape: 'dash' },
          ]}
        />
      }
      summary={
        `Over ${fmtInt(n)} sessions the summed daily spread reached ${fmtPct(endTmb)}, ` +
        `${below ? 'below' : 'against'} the ${fmtPct(endCost)} it would have cost to trade one round trip a day.`
      }
      caption={
        <>
          A sum of daily average spreads, not a tradable return. The dashed line is one round trip a day at{' '}
          {fmtPct(costFloor, { digits: 2 })}, summed the same way.
          {endTmb !== null && endCost !== null ? (
            <>
              {' '}After {fmtInt(n)} sessions the spread sums to <span className="tnum text-fg-2">{fmtPct(endTmb)}</span> against{' '}
              <span className="tnum text-fg-2">{fmtPct(endCost)}</span> of costs
              {below ? (
                <>
                  : <span className="tnum text-fg-2">{fmtNum(Math.abs(endTmb - endCost) * 100, 1)} pts</span> short. That gap is why this
                  stays a tracker.
                </>
              ) : (
                '.'
              )}
            </>
          ) : null}
        </>
      }
      table={{
        columns: [
          { key: 'date', label: 'Session', format: (v) => fmtDate(String(v)) },
          { key: 'tmb', label: 'Summed spread', format: (v) => fmtPct(v as number, { digits: 2 }) },
          { key: 'cost', label: 'Summed cost', format: (v) => fmtPct(v as number, { digits: 2 }) },
          { key: 'gap', label: 'Spread minus cost', format: (v) => fmtPts(v as number, 2) },
        ],
        rows: rows.map((r) => ({
          date: tToIso(r.t), tmb: r.tmb, cost: r.cost,
          gap: typeof r.tmb === 'number' && typeof r.cost === 'number' ? r.tmb - r.cost : null,
        })),
      }}
    >
      <TimeSeriesChart
        height={320}
        data={rows}
        series={[
          { key: 'cost', label: 'Cost floor', color: 'var(--chart-muted)', dashed: true },
          { key: 'tmb', label: 'Spread', color: 'var(--accent)', emphasis: true },
        ]}
        yFormat={fmtAxisPct}
        // The spread is a signed result; the cost line is a plain amount.
        tooltipFormat={(v, key) => fmtPct(v, { digits: 2, signed: key === 'tmb' })}
        refLines={[{ y: 0 }]}
        endLabels
        endLabelFormat={(v, key) => fmtPct(v, { signed: key === 'tmb' })}
      />
    </ChartCard>
  )
}
