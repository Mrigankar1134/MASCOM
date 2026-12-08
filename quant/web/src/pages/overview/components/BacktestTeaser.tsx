import { Link } from 'react-router'
import { fmtDate } from '@/lib/dates'
import { fmtNum, fmtPct } from '@/lib/format'
import { clampDates, downsample } from '@/lib/series'
import { STRATEGY_META, STRATEGY_ORDER } from '@/data/constants'
import type { Performance, StrategyKey } from '@/data/types'
import { ChartLegend, MiniLine } from '@/components/charts'
import { HonestyNote, StrategySwatch } from '@/components/domain'
import { Badge, Card, CardHeader } from '@/components/ui'
import { ArrowRight, ICON_SM } from '@/components/ui/icons'

const TEASER_KEYS: StrategyKey[] = ['plan', 'momentum30', 'niftybees']

/** The sentence is computed from the data: it says "did not beat" when that is what happened. */
export function teaserSentence(perf: Performance): string | null {
  const cagr = (k: StrategyKey) => perf.summary.find((s) => s.key === k)?.cagr_after_tax
  const plan = cagr('plan')
  const m30 = cagr('momentum30')
  const ew = cagr('ew100')
  if (plan === undefined) return null
  const pts = (d: number) => `${fmtNum(Math.abs(d) * 100, 1)} pts`
  const pct = (v: number) => fmtPct(v, { signed: true })
  let s = ''
  if (m30 !== undefined) {
    s = plan < m30
      ? `In the backtest the plan did not beat a Momentum 30 index fund after tax (${pct(plan)} vs ${pct(m30)} a year).`
      : `In the backtest the plan beat a Momentum 30 index fund after tax by ${pts(plan - m30)}.`
  } else {
    s = `In the backtest the plan made ${pct(plan)} a year after tax.`
  }
  if (ew !== undefined && m30 !== undefined && plan < m30) {
    s += plan >= ew ? ` It beat the equal-weight basket by ${pts(plan - ew)}.` : ` It also trailed the equal-weight basket by ${pts(plan - ew)}.`
  }
  return s
}

export function BacktestTeaser({ perf }: { perf: Performance }) {
  const present = STRATEGY_ORDER.filter((k) => TEASER_KEYS.includes(k) && Array.isArray(perf.growth[k]) && perf.growth[k]!.length > 0)
  // A teaser, not the full chart: thin 722 weekly points to ~240 so the line reads calmly.
  const POINTS = 240
  const dates = downsample(clampDates(perf.growth.dates, perf.period[1]), POINTS)
  const series = present.map((k) => {
    const values = downsample(perf.growth[k] as number[], POINTS)
    return {
      key: k,
      values,
      color: STRATEGY_META[k].color,
      emphasis: k === 'plan',
      label: STRATEGY_META[k].label,
      endLabel: `₹${fmtNum(values[values.length - 1], 2)}`,
    }
  })
  const sentence = teaserSentence(perf)
  const end = (k: StrategyKey) => {
    const v = perf.growth[k]
    return v && v.length ? `₹${fmtNum(v[v.length - 1], 2)}` : null
  }
  const aria =
    `Growth of ₹1 before tax from ${fmtDate(perf.period[0])} to ${fmtDate(perf.period[1])}: ` +
    present.map((k) => `${STRATEGY_META[k].label} ${end(k)}`).join(', ') + '.'

  return (
    <Card className="flex h-full flex-col">
      <CardHeader
        title="Backtest vs index funds"
        as="h2"
        badge={<Badge tone="neutral" variant="outline">Backtest</Badge>}
        description={`Growth of ₹1 before tax, log scale, ${perf.period[0].slice(0, 4)}–${perf.period[1].slice(0, 4)}.`}
      />
      {series.length > 0 ? (
        <>
          <ChartLegend
            className="mb-1"
            items={present.map((k) => ({ key: k, label: STRATEGY_META[k].label, color: STRATEGY_META[k].color, emphasis: k === 'plan' }))}
          />
          <MiniLine
            series={series}
            height={140}
            log
            endLabels
            baseline={1}
            ariaLabel={aria}
            labels={dates.map(fmtDate)}
            format={(v) => `₹${fmtNum(v, 2)}`}
          />
        </>
      ) : null}
      <dl className="mt-3 grid grid-cols-3 gap-3 border-t border-line-subtle pt-3.5">
        {present.map((k) => {
          const s = perf.summary.find((x) => x.key === k)
          return (
            <div key={k} className="min-w-0">
              <dt className="flex items-center gap-1.5 text-[12px] leading-4 text-fg-3 max-sm:text-[11.5px]">
                <StrategySwatch k={k} className="max-sm:[&>span]:w-2.5" />
                <span className="whitespace-nowrap">{k === 'momentum30' ? 'Momentum 30' : STRATEGY_META[k].label}</span>
              </dt>
              <dd className="tnum mt-1 text-h2 text-fg-1">{fmtPct(s?.cagr_after_tax, { signed: true })}</dd>
            </div>
          )
        })}
      </dl>
      <p className="mt-1 text-[12px] leading-4 text-fg-3">A year, after tax and costs.</p>
      {sentence ? <p className="mt-3 text-small text-fg-1">{sentence}</p> : null}
      <HonestyNote kind="survivorship" compact className="mt-2" />
      <div className="mt-auto flex justify-end pt-3">
        <Link
          to="/performance"
          className="tap group inline-flex items-center gap-1 whitespace-nowrap rounded-xs text-small font-medium text-accent-fg hover:underline"
        >
          Performance
          <ArrowRight {...ICON_SM} className="transition-transform duration-[120ms] ease-standard group-hover:translate-x-0.5" />
        </Link>
      </div>
    </Card>
  )
}
