import { useLayoutEffect, useMemo, useRef, useState } from 'react'
import { fmtDate } from '@/lib/dates'
import { fmtPct, fmtPts, fmtSignedInt } from '@/lib/format'
import { STRATEGY_META } from '@/data/constants'
import type { PerformanceView, StrategyKey } from '@/data/types'
import { ChartCard, HeatGrid } from '@/components/charts'
import { StrategySwatch } from '@/components/domain'
import { Segmented } from '@/components/ui'
import { listAnd, summaryKeys } from '../lib'

type Mode = 'returns' | 'excess'

const MODES: { value: Mode; label: string }[] = [
  { value: 'returns', label: 'Returns' },
  { value: 'excess', label: 'Minus NIFTYBEES' },
]
/** |value| at which a cell's tint saturates. */
const MAX_ABS: Record<Mode, number> = { returns: 0.6, excess: 0.4 }
/** Row names that fit beside a scrolling grid on a phone. */
const NARROW_LABEL: Partial<Record<StrategyKey, string>> = {
  momentum30: 'Momentum 30', ew100: 'Equal-wt 100', optimiser: 'Optimiser', old_plan: 'Old plan',
}

const signed0 = (v: number) => fmtPct(v, { digits: 0, signed: true })
/** Differences are percentage points: a bare signed number, with the unit in the subtitle. */
const points0 = (v: number) => fmtSignedInt(v * 100)
const signed1 = (v: number | null) => fmtPct(v, { digits: 1, signed: true })

/** Same tint rule as HeatGrid, for the scale key under the grid. */
function tint(v: number, maxAbs: number): string {
  const k = Math.min(1, Math.abs(v) / maxAbs)
  if (k < 0.02) return 'var(--surface-2)'
  return `color-mix(in oklab, ${v > 0 ? 'var(--pos)' : 'var(--neg)'} ${Math.round(k * 450) / 10}%, var(--surface-2))`
}

function ScaleKey({ maxAbs, points }: { maxAbs: number; points: boolean }) {
  const stops = [-1, -0.5, 0, 0.5, 1].map((f) => f * maxAbs)
  return (
    <span className="inline-flex items-center gap-2 whitespace-nowrap" aria-hidden>
      <span className="text-mono text-[11.5px] text-fg-3">{points ? `${points0(-maxAbs)} pts` : fmtPct(-maxAbs, { digits: 0 })} or worse</span>
      <span className="inline-flex gap-0.5">
        {stops.map((v) => (
          <span key={v} className="h-2.5 w-5 rounded-[2px]" style={{ background: tint(v, maxAbs) }} />
        ))}
      </span>
      <span className="text-mono text-[11.5px] text-fg-3">{points ? `${points0(maxAbs)} pts` : fmtPct(maxAbs, { digits: 0, signed: true })} or better</span>
    </span>
  )
}

/** Calendar-year returns as a heat table; the first and last years are part years and say so. */
export function YearByYear({ perf }: { perf: PerformanceView }) {
  const [mode, setMode] = useState<Mode>('returns')
  // On a narrow screen the grid scrolls sideways: open it on the latest years, not on 2013.
  const wrap = useRef<HTMLDivElement>(null)
  useLayoutEffect(() => {
    const region = wrap.current?.querySelector<HTMLElement>('[role="region"]')
    if (region) region.scrollLeft = region.scrollWidth
  }, [])
  const years = perf.yearly.years
  const keys = useMemo(
    () => summaryKeys(perf).filter((k) => Array.isArray(perf.yearly[k]) && perf.yearly[k]!.length === years.length),
    [perf, years.length],
  )
  const base = keys.includes('niftybees') ? perf.yearly.niftybees! : null
  const excess = mode === 'excess' && base !== null
  const rows = excess ? keys.filter((k) => k !== 'niftybees') : keys
  const valueOf = (k: StrategyKey, i: number): number | null => {
    const v = perf.yearly[k]?.[i]
    if (typeof v !== 'number') return null
    return excess && base ? v - base[i] : v
  }

  // Part years, from the backtest period: a year that starts after 1 Jan or ends before 31 Dec.
  const [p0, p1] = perf.period
  const colNotes: Record<string, string> = {}
  const partial: string[] = []
  if (years.length > 0 && p0.slice(0, 4) === String(years[0]) && p0.slice(5) !== '01-01') {
    colNotes[String(years[0])] = `Part year: from ${fmtDate(p0)}`
    partial.push(`${years[0]} starts ${fmtDate(p0).replace(/ \d{4}$/, '')}`)
  }
  const lastYear = years[years.length - 1]
  if (years.length > 0 && p1.slice(0, 4) === String(lastYear) && p1.slice(5) !== '12-31') {
    colNotes[String(lastYear)] = `Part year: to ${fmtDate(p1)}`
    partial.push(`${lastYear} runs to ${fmtDate(p1).replace(/ \d{4}$/, '')}`)
  }

  // Summary sentence: the plan's record against the two funds, counted from the data.
  const plan = perf.yearly.plan
  const count = (other: number[] | undefined) =>
    plan && other ? plan.reduce((n, v, i) => n + (v > other[i] ? 1 : 0), 0) : null
  const beatNifty = count(perf.yearly.niftybees)
  const beatM30 = count(perf.yearly.momentum30)
  let best = 0
  let worst = 0
  plan?.forEach((v, i) => {
    if (v > plan[best]) best = i
    if (v < plan[worst]) worst = i
  })
  const summary = plan && plan.length > 0
    ? `Calendar-year returns before tax, ${years[0]} to ${lastYear}. The plan beat ` +
      listAnd([
        ...(beatNifty !== null ? [`NIFTYBEES in ${beatNifty} of ${years.length} years`] : []),
        ...(beatM30 !== null ? [`the Momentum 30 replica in ${beatM30}`] : []),
      ]) +
      `; its best year was ${years[best]} (${signed0(plan[best])}) and its worst ${years[worst]} (${signed0(plan[worst])}).`
    : `Calendar-year returns before tax, ${years[0]} to ${lastYear}.`

  const maxAbs = MAX_ABS[excess ? 'excess' : 'returns']

  return (
    <ChartCard
      title="Year by year"
      subtitle={excess ? 'Calendar-year return before tax minus the NIFTYBEES return that year, in percentage points.' : 'Calendar-year return before tax.'}
      honesty="backtest"
      actions={base ? <Segmented size="sm" ariaLabel="Show" value={mode} onChange={setMode} options={MODES} /> : undefined}
      summary={summary}
      caption={
        <span className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2">
          <span>
            {partial.length > 0 ? <>* Part years: {partial.join('; ')}. </> : null}
            {beatNifty !== null && beatM30 !== null
              ? `The plan beat NIFTYBEES in ${beatNifty} of ${years.length} years and the Momentum 30 replica in ${beatM30}.`
              : null}
          </span>
          <ScaleKey maxAbs={maxAbs} points={excess} />
        </span>
      }
      table={{
        columns: [
          { key: 'year', label: 'Year' },
          ...rows.map((k) => ({ key: k, label: STRATEGY_META[k].label, format: (v: string | number | null) => (excess ? fmtPts(v as number) : signed1(v as number)) })),
        ],
        rows: years.map((y, i) => ({
          year: `${y}${colNotes[String(y)] ? '*' : ''}`,
          ...Object.fromEntries(rows.map((k) => [k, valueOf(k, i)])),
        })),
      }}
    >
      <div ref={wrap}>
      <HeatGrid
        rowLabels={rows.map((k) => ({
          key: k,
          text: STRATEGY_META[k].label,
          label: (
            <span className="inline-flex items-center gap-2">
              <StrategySwatch k={k} />
              <span className={k === 'plan' ? 'font-medium' : undefined}>
                <span className="max-sm:hidden">{STRATEGY_META[k].label}</span>
                <span className="sm:hidden">{NARROW_LABEL[k] ?? STRATEGY_META[k].label}</span>
              </span>
            </span>
          ),
        }))}
        colLabels={years.map(String)}
        values={rows.map((k) => years.map((_, i) => valueOf(k, i)))}
        format={excess ? points0 : signed0}
        maxAbs={maxAbs}
        colNotes={colNotes}
        caption={excess ? 'Calendar-year return minus NIFTYBEES, by strategy' : 'Calendar-year return by strategy'}
      />
      </div>
    </ChartCard>
  )
}
