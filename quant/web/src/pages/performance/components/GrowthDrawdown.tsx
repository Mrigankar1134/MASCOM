import { useMemo, useState } from 'react'
import { fmtDate, isoToT } from '@/lib/dates'
import { fmtPct } from '@/lib/format'
import { clampDates, lastValue, sliceFrom, toRows } from '@/lib/series'
import { useIsSm } from '@/lib/useMediaQuery'
import { DEFAULT_VISIBLE, STRATEGY_META } from '@/data/constants'
import type { PerformanceView, StrategyKey } from '@/data/types'
import { ChartCard, ChartLegend, fmtAxisPct, fmtAxisRupee } from '@/components/charts'
import { TimeSeriesChart } from '@/components/charts/recharts'
import { Section, Segmented } from '@/components/ui'
import {
  growthForRange, isoOf, listAnd, minPoint, rangesFor, rupee, seriesKeys, startOfRange, summaryOf, yearEndRows, type Basis, type PerfRange,
} from '../lib'

type Scale = 'log' | 'linear'

const RANGE_LABEL: Record<PerfRange, string> = { all: 'All', '10y': '10Y', '5y': '5Y', '3y': '3Y', etf: 'Since ETF' }
const SCALES: { value: Scale; label: string }[] = [{ value: 'log', label: 'Log' }, { value: 'linear', label: 'Linear' }]

/** Growth of ₹1 and drawdowns. One range and one set of series scope both charts. */
export function GrowthDrawdown({ perf, basis, etfStart = '' }: { perf: PerformanceView; basis: Basis; etfStart?: string }) {
  const keys = useMemo(() => seriesKeys(perf, perf.growth), [perf])
  const ddKeys = useMemo(() => seriesKeys(perf, perf.drawdown), [perf])
  const [visible, setVisible] = useState<StrategyKey[]>(() => {
    const d = DEFAULT_VISIBLE.filter((k) => keys.includes(k))
    return d.length > 0 ? d : keys.slice(0, 1)
  })
  const [range, setRange] = useState<PerfRange>('all')
  const [scale, setScale] = useState<Scale>('log')
  const isSm = useIsSm()

  const end = perf.period[1]
  const hasEtfRange = Number.isFinite(isoToT(etfStart))

  const shown = keys.filter((k) => visible.includes(k))
  const toggle = (key: string) => {
    const k = key as StrategyKey
    // At least one series stays on; the order is always the fixed legend order.
    setVisible((v) => (v.includes(k) ? (v.length > 1 ? v.filter((x) => x !== k) : v) : keys.filter((x) => x === k || v.includes(x))))
  }
  const seriesOf = (list: StrategyKey[]) =>
    list.map((k) => ({ key: k, label: STRATEGY_META[k].label, color: STRATEGY_META[k].color, emphasis: k === 'plan' }))
  // Drawdowns are spiky: on a phone a 2.5px line over 700 weekly points turns into a solid block,
  // so there the plan keeps its wash and its place on top but drops to the standard weight.
  const ddSeriesOf = (list: StrategyKey[]) =>
    [...list.filter((k) => k !== 'plan'), ...list.filter((k) => k === 'plan')].map((k) => ({
      key: k, label: STRATEGY_META[k].label, color: STRATEGY_META[k].color, emphasis: k === 'plan' && isSm, area: k === 'plan',
    }))

  // ---- Growth
  const growthAll = useMemo(() => toRows(clampDates(perf.growth.dates, end), perf.growth), [perf, end])
  const ranges = useMemo(() => {
    if (growthAll.length === 0) return [{ value: 'all' as PerfRange, label: RANGE_LABEL.all }]
    return rangesFor(growthAll[0].t, growthAll[growthAll.length - 1].t, isoToT(etfStart)).map((r) => ({ value: r, label: RANGE_LABEL[r] }))
  }, [growthAll, etfStart])
  const growth = useMemo(() => growthForRange(growthAll, range, keys, etfStart), [growthAll, range, keys, etfStart])
  const firstIso = growth.length ? isoOf(growth[0].t) : perf.period[0]
  const fromIso = range === 'all' ? perf.period[0] : firstIso
  const lastIso = growth.length ? isoOf(growth[growth.length - 1].t) : end
  const endOf = (k: StrategyKey) => lastValue(growth, k)?.v ?? null
  // A short range spans less than one step of the 1-2-5 log ladder: give it a finer one.
  const logTicksFine = useMemo(() => {
    if (scale !== 'log') return undefined
    let lo = 1
    let hi = 1
    for (const r of growth) for (const k of keys) {
      if (!visible.includes(k)) continue
      const v = r[k]
      if (typeof v === 'number' && v > 0) { lo = Math.min(lo, v); hi = Math.max(hi, v) }
    }
    if (hi / lo >= 6) return undefined
    return [0.4, 0.5, 0.6, 0.8, 1, 1.25, 1.5, 2, 2.5, 3, 4, 5].filter((v) => v >= lo / 1.06 && v <= hi * 1.06)
  }, [growth, keys, visible, scale])
  const etfT = isoToT(etfStart)
  const showEtfLine = hasEtfRange && range !== 'etf' && growth.length > 0 && etfT > growth[0].t + (growth[growth.length - 1].t - growth[0].t) * 0.35

  const growthTable = useMemo(
    () => ({
      columns: [
        { key: 'date', label: 'Year end', format: (v: string | number | null) => fmtDate(String(v)) },
        ...shown.map((k) => ({ key: k, label: STRATEGY_META[k].label, format: (v: string | number | null) => rupee(v as number) })),
      ],
      rows: yearEndRows(growth).map((r) => ({ date: isoOf(r.t), ...Object.fromEntries(shown.map((k) => [k, r[k] ?? null])) })),
    }),
    // `shown` is derived from keys + visible.
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [growth, keys, visible],
  )

  // ---- Drawdown (same range; never rebased: a fall is measured from the all-time peak)
  const ddAll = useMemo(() => toRows(clampDates(perf.drawdown.dates, end), perf.drawdown), [perf, end])
  const dd = useMemo(() => {
    if (range === 'all' || ddAll.length === 0) return ddAll
    const start = startOfRange(range, ddAll[ddAll.length - 1].t, etfStart)
    return start === null ? ddAll : sliceFrom(ddAll, start)
  }, [ddAll, range, etfStart])
  const ddShown = ddKeys.filter((k) => visible.includes(k))
  const lows = useMemo(
    () => new Map(ddKeys.map((k) => [k, minPoint(dd, k)] as const)),
    [dd, ddKeys],
  )
  const planLow = ddShown.includes('plan') ? lows.get('plan') ?? null : null
  const deepest = Math.min(0, ...ddShown.map((k) => lows.get(k)?.v ?? 0))
  const ddFloor = Math.min(-0.1, Math.floor((deepest - 0.02) * 10 + 1e-9) / 10)
  // The floor label sits at one edge, just above the hairline: take the edge where fewer lines reach that deep.
  const labelLeft = useMemo(() => {
    if (!planLow || dd.length < 8) return false
    const reach = planLow.v + Math.abs(ddFloor) * 0.14
    const edge = Math.ceil(dd.length * 0.3)
    const crowd = (rows: typeof dd) =>
      rows.reduce((n, r) => n + ddShown.reduce((m, k) => m + (typeof r[k] === 'number' && (r[k] as number) <= reach ? 1 : 0), 0), 0)
    const left = crowd(dd.slice(0, edge))
    const right = crowd(dd.slice(-edge))
    if (left !== right) return left < right
    return (planLow.t - dd[0].t) / (dd[dd.length - 1].t - dd[0].t) > 0.5
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [dd, planLow, ddFloor, ddKeys, visible])
  const dailyWorst = summaryOf(perf, 'plan')?.max_drawdown ?? null

  const ddTable = useMemo(() => {
    const byYear = new Map<number, Record<string, number>>()
    for (const r of dd) {
      const y = new Date(r.t).getUTCFullYear()
      const row = byYear.get(y) ?? {}
      for (const k of ddShown) {
        const v = r[k]
        if (typeof v === 'number') row[k] = Math.min(row[k] ?? 0, v)
      }
      byYear.set(y, row)
    }
    return {
      columns: [
        { key: 'year', label: 'Year' },
        ...ddShown.map((k) => ({ key: k, label: STRATEGY_META[k].label, format: (v: string | number | null) => fmtPct(v as number) })),
      ],
      rows: [...byYear.entries()].map(([y, row]) => ({ year: String(y), ...Object.fromEntries(ddShown.map((k) => [k, row[k] ?? null])) })),
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [dd, ddKeys, visible])

  const windowNote = range === 'all' ? '' : ` since ${fmtDate(firstIso)}`

  return (
    <Section
      title="Growth and drawdowns"
      description="The range and the series you pick apply to both charts."
    >
      <div className="flex flex-col gap-3 lg:gap-4">
        <div className="flex flex-wrap items-center gap-x-5 gap-y-3">
          {ranges.length > 1 ? <Segmented ariaLabel="Range" value={range} onChange={setRange} options={ranges} /> : null}
          <ChartLegend
            onToggle={toggle}
            items={keys.map((k) => ({
              key: k, label: STRATEGY_META[k].label, color: STRATEGY_META[k].color, emphasis: k === 'plan', hidden: !visible.includes(k),
            }))}
          />
        </div>

        <ChartCard
          title="Growth of ₹1"
          subtitle={
            scale === 'log'
              ? `₹1 put in on ${fmtDate(fromIso)}. Before tax, after costs. Log scale: equal distances are equal percentage moves.`
              : `₹1 put in on ${fmtDate(fromIso)}. Before tax, after costs. Linear scale: recent moves look bigger than equal moves early on.`
          }
          honesty="backtest"
          height={360}
          actions={<Segmented size="sm" ariaLabel="Scale" value={scale} onChange={setScale} options={SCALES} />}
          summary={`From ${fmtDate(fromIso)} to ${fmtDate(lastIso)}, ₹1 grew to ${listAnd(shown.map((k) => `${rupee(endOf(k))} in ${STRATEGY_META[k].label}`))}, before tax.`}
          caption={
            <>
              Weekly closes to {fmtDate(lastIso)}.{' '}
              {basis === 'pit'
                ? "NSE's point-in-time universe: companies that were later delisted are in every line."
                : "Every line except NIFTYBEES uses today's stock list, so it is flattered by survivorship."}
              {range === 'all' ? null : ' Each line is rebased to ₹1 at the start of the range.'}
            </>
          }
          table={growthTable}
        >
          <TimeSeriesChart
            data={growth}
            series={seriesOf(shown)}
            yScale={scale}
            yTicks={logTicksFine}
            yFormat={fmtAxisRupee}
            tooltipFormat={rupee}
            refLines={[
              { y: 1, label: 'Start: ₹1' },
              ...(showEtfLine ? [{ x: etfT, label: isSm ? 'Real Momentum 30 ETF from here' : 'Real ETF from here', labelPosition: 'left' as const }] : []),
            ]}
            endLabels
            endLabelFormat={rupee}
          />
        </ChartCard>

        <ChartCard
          title="Drawdown"
          subtitle="Fall from the previous peak, before tax."
          honesty="backtest"
          height={220}
          legend={
            <ChartLegend items={ddShown.map((k) => ({ key: k, label: STRATEGY_META[k].label, color: STRATEGY_META[k].color, emphasis: k === 'plan' }))} />
          }
          summary={
            `Deepest weekly fall from a peak${windowNote}: ` +
            listAnd(ddShown.map((k) => {
              const low = lows.get(k)
              return `${STRATEGY_META[k].label} ${fmtPct(low?.v ?? null)}${low ? ` (${fmtDate(isoOf(low.t))})` : ''}`
            })) + '.'
          }
          caption={
            <>
              Weekly closes, so shallower than the daily worst in the table
              {dailyWorst !== null ? <> (<span className="tnum">{fmtPct(dailyWorst)}</span> for the plan)</> : null}.
              {range === 'all' ? null : ' Peaks from before the range still count.'}
            </>
          }
          table={ddTable}
        >
          <TimeSeriesChart
            height={220}
            data={dd}
            series={ddSeriesOf(ddShown)}
            yFormat={fmtAxisPct}
            tooltipFormat={(v) => fmtPct(v)}
            yDomain={[ddFloor, 0]}
            // The plan's floor: a dot at the low and a hairline at that depth, labelled at the far edge
            // (the label carries a surface halo, so it stays legible whatever crosses it).
            refLines={[
              { y: 0 },
              ...(planLow
                ? [{
                    y: planLow.v,
                    label: `${isSm ? "The plan's deepest: " : ''}${fmtPct(planLow.v)} · ${fmtDate(isoOf(planLow.t))}`,
                    labelPosition: labelLeft ? ('left' as const) : ('right' as const),
                  }]
                : []),
            ]}
            points={planLow ? [{ t: planLow.t, y: planLow.v, color: STRATEGY_META.plan.color, label: '' }] : []}
          />
        </ChartCard>
      </div>
    </Section>
  )
}
