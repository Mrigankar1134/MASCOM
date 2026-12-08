import { useMemo } from 'react'
import { fmtDate, isoToT } from '@/lib/dates'
import { fmtNum, fmtPct } from '@/lib/format'
import { useIsLg, useIsSm } from '@/lib/useMediaQuery'
import { clampDates, lastValue, rebase, sliceFrom, toRows } from '@/lib/series'
import { SINCE_ORDER, STRATEGY_META } from '@/data/constants'
import type { Performance, SinceKey } from '@/data/types'
import { ChartCard, ChartLegend } from '@/components/charts'
import { TimeSeriesChart } from '@/components/charts/recharts'
import { StrategySwatch } from '@/components/domain'
import { Badge, Card, EmptyState } from '@/components/ui'
import { ICON, History } from '@/components/ui/icons'
import { isoOf, listAnd, quarterEndRows, rupee } from '../lib'

/** In this block the ETF and NIFTYBEES are funds that really traded; the other two are backtests. */
const REAL: SinceKey[] = ['momentum_etf', 'niftybees']

function EndRow({ k, value }: { k: SinceKey; value: number }) {
  return (
    <li className="flex items-center justify-between gap-3 py-2">
      <StrategySwatch k={k} label className="min-w-0 text-small" />
      <span className="flex shrink-0 items-baseline gap-2.5">
        <span className="text-mono text-[12px] text-fg-3">{fmtPct(value - 1, { digits: 0, signed: true })}</span>
        <span className="tnum w-[52px] text-right text-[15px] font-semibold leading-5 text-fg-1">{rupee(value)}</span>
      </span>
    </li>
  )
}

/** The only stretch with a real Momentum 30 fund to compare against: actual ETF, NIFTYBEES, the plan, equal weight. */
export function SinceEtf({ perf }: { perf: Performance }) {
  const block = perf.since_etf
  const isLg = useIsLg()
  const isSm = useIsSm()
  const chartHeight = isLg ? 392 : isSm ? 320 : 260
  const end = perf.period[1]
  const keys = useMemo(
    () => SINCE_ORDER.filter((k) => Array.isArray(block[k]) && block[k]!.length === block.dates.length && block.dates.length > 0),
    [block],
  )
  const rows = useMemo(() => toRows(clampDates(block.dates, end), block), [block, end])

  // The replica used in the full-period charts, over the same weeks as the real ETF.
  const replicaEnd = useMemo(() => {
    const col = perf.growth.momentum30
    if (!Array.isArray(col) || rows.length === 0 || !keys.includes('momentum_etf')) return null
    const all = toRows(clampDates(perf.growth.dates, end), { momentum30: col })
    return lastValue(rebase(sliceFrom(all, rows[0].t), ['momentum30']), 'momentum30')?.v ?? null
  }, [perf, rows, keys, end])

  if (keys.length === 0 || rows.length === 0) {
    return (
      <EmptyState
        variant="card"
        icon={<History {...ICON} size={18} />}
        title="No real-fund comparison in this export"
        body="performance.json has no since_etf block yet."
      />
    )
  }

  // Axis: ₹0.50 steps, with the domain hugging the data so the plot is not half empty.
  let lo = 1
  let hi = 1
  for (const r of rows) for (const k of keys) {
    const v = r[k]
    if (typeof v === 'number') { lo = Math.min(lo, v); hi = Math.max(hi, v) }
  }
  const domain: [number, number] = [Math.floor(lo * 10 - 0.5) / 10, Math.ceil((hi + 0.03) * 2) / 2]
  const ticks: number[] = []
  for (let v = Math.ceil(domain[0] * 2) / 2; v <= domain[1] + 1e-9; v += 0.5) ticks.push(v)

  const firstIso = isoOf(rows[0].t)
  const lastIso = isoOf(rows[rows.length - 1].t)
  const endOf = (k: SinceKey) => lastValue(rows, k)?.v ?? null
  const real = keys.filter((k) => REAL.includes(k))
  const tests = keys.filter((k) => !REAL.includes(k))
  const etfEnd = endOf('momentum_etf')
  const listed = Number.isFinite(isoToT(block.start)) ? fmtDate(block.start) : fmtDate(firstIso)

  return (
    <div className="grid gap-3 lg:grid-cols-12 lg:gap-4">
      <ChartCard
        className="lg:col-span-8"
        title="Since a real Momentum 30 ETF has traded"
        subtitle={`Growth of ₹1 from ${fmtDate(firstIso)}, before tax.`}
        height={chartHeight}
        legend={
          <ChartLegend
            className="md:hidden"
            items={keys.map((k) => ({ key: k, label: STRATEGY_META[k].label, color: STRATEGY_META[k].color, emphasis: k === 'plan' }))}
          />
        }
        summary={`From ${fmtDate(firstIso)} to ${fmtDate(lastIso)}, ₹1 grew to ${listAnd(keys.map((k) => `${rupee(endOf(k))} in ${STRATEGY_META[k].label}`))}, before tax.`}
        caption="The ETF and NIFTYBEES are real funds with real costs. The plan and the equal-weight basket are backtests on today's stock list, so their lead is overstated."
        table={{
          columns: [
            { key: 'date', label: 'Quarter end', format: (v) => fmtDate(String(v)) },
            ...keys.map((k) => ({ key: k, label: block.labels[k] ?? STRATEGY_META[k].label, format: (v: string | number | null) => rupee(v as number) })),
          ],
          rows: quarterEndRows(rows).map((r) => ({ date: isoOf(r.t), ...Object.fromEntries(keys.map((k) => [k, r[k] ?? null])) })),
        }}
      >
        <TimeSeriesChart
          height={chartHeight}
          yDomain={domain}
          yTicks={ticks}
          data={rows}
          series={keys.map((k) => ({ key: k, label: STRATEGY_META[k].label, color: STRATEGY_META[k].color, emphasis: k === 'plan' }))}
          yFormat={(v) => `₹${fmtNum(v, 1)}`}
          tooltipFormat={rupee}
          refLines={[{ y: 1, label: 'Start: ₹1' }]}
          endLabels
          endLabelFormat={rupee}
        />
      </ChartCard>

      <Card className="flex flex-col lg:col-span-4">
        <h3 className="text-h3 text-fg-1">Where ₹1 ended</h3>
        <p className="mt-0.5 text-small text-fg-3">
          {fmtDate(firstIso)} to {fmtDate(lastIso)}, before tax.
        </p>

        {real.length > 0 ? (
          <div className="mt-4">
            <div className="flex items-center justify-between gap-2">
              <p className="text-overline text-fg-3">Real funds</p>
              <Badge tone="pos" variant="outline">Actually traded</Badge>
            </div>
            <ul className="mt-1 divide-y divide-line-subtle">
              {real.map((k) => {
                const v = endOf(k)
                return v === null ? null : <EndRow key={k} k={k} value={v} />
              })}
            </ul>
          </div>
        ) : null}

        {tests.length > 0 ? (
          <div className="mt-4">
            <div className="flex items-center justify-between gap-2">
              <p className="text-overline text-fg-3">Backtests</p>
              <Badge tone="neutral" variant="outline">Today's stock list</Badge>
            </div>
            <ul className="mt-1 divide-y divide-line-subtle">
              {tests.map((k) => {
                const v = endOf(k)
                return v === null ? null : <EndRow key={k} k={k} value={v} />
              })}
            </ul>
          </div>
        ) : null}

        {replicaEnd !== null && etfEnd !== null ? (
          <p className="mt-4 rounded-md border border-line-subtle bg-surface-2 px-3.5 py-3 text-small text-fg-2">
            <span className="font-medium text-fg-1">Replica check.</span> Over the same weeks, the Momentum 30 replica used in the charts
            above turned ₹1 into <span className="tnum text-fg-1">{rupee(replicaEnd)}</span>. The real ETF made{' '}
            <span className="tnum text-fg-1">{rupee(etfEnd)}</span>.
            {replicaEnd > etfEnd ? ' A replica on today\'s stock list runs ahead of the real thing: one more reason to discount every backtest line here.' : null}
          </p>
        ) : null}

        <p className="mt-auto pt-4 text-[12.5px] leading-[18px] text-fg-3">
          Here the plan and the equal-weight basket start from cash on {listed}, so they differ a little from the Since ETF range
          above, which carries on the portfolio from {perf.period[0].slice(0, 4)}.
        </p>
      </Card>
    </div>
  )
}
