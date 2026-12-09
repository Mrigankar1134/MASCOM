import { fmtNum, fmtPct, fmtPts } from '@/lib/format'
import { STRATEGY_META } from '@/data/constants'
import type { PerformanceView, StrategyKey } from '@/data/types'
import { StrategySwatch } from '@/components/domain'
import { KpiCard, StaggerGroup } from '@/components/ui'
import { summaryOf } from '../lib'

const Fig = ({ children }: { children: string }) => <span className="tnum text-fg-1">{children}</span>

/** Headline figures of the survivor view (today's stock list). Every card is a backtest number and says so. */
export function Headline({ perf }: { perf: PerformanceView }) {
  const plan = summaryOf(perf, 'plan')
  if (!plan) return null
  const m30 = summaryOf(perf, 'momentum30')
  const nifty = summaryOf(perf, 'niftybees')
  const vsM30 = m30 ? plan.cagr_after_tax - m30.cagr_after_tax : null
  const vsNifty = nifty ? plan.cagr_after_tax - nifty.cagr_after_tax : null
  const pct = (v: number | null | undefined) => fmtPct(v, { signed: true })

  return (
    <div className="flex flex-col gap-3">
      <StaggerGroup className="grid grid-cols-2 gap-3 lg:grid-cols-4 lg:gap-4">
        <KpiCard
          label="The plan, after tax"
          caveat="Backtest"
          value={
            <>
              {pct(plan.cagr_after_tax)}
              <span className="ml-1.5 text-h3 font-medium text-fg-3 max-sm:block max-sm:ml-0">a year</span>
            </>
          }
          sub={
            plan.sharpe !== null && plan.volatility !== null ? (
              <>Sharpe <Fig>{fmtNum(plan.sharpe, 2)}</Fig> · volatility <Fig>{fmtPct(plan.volatility)}</Fig></>
            ) : (
              'Compound annual growth'
            )
          }
        />
        {m30 && vsM30 !== null ? (
          <KpiCard
            label="Vs Momentum 30"
            caveat="Backtest"
            value={fmtPts(vsM30)}
            tone={vsM30 < 0 ? 'neg' : 'pos'}
            sub={<>The fund replica made <Fig>{pct(m30.cagr_after_tax)}</Fig> after tax</>}
          />
        ) : null}
        {nifty && vsNifty !== null ? (
          <KpiCard
            label="Vs NIFTYBEES"
            caveat="Backtest"
            value={fmtPts(vsNifty)}
            tone={vsNifty < 0 ? 'neg' : 'pos'}
            sub={<>NIFTYBEES, a real fund, made <Fig>{pct(nifty.cagr_after_tax)}</Fig> after tax</>}
          />
        ) : null}
        <KpiCard
          label="Worst fall"
          caveat="Backtest"
          value={fmtPct(plan.max_drawdown)}
          sub={
            nifty ? (
              <>Peak to trough, daily closes. NIFTYBEES <Fig>{fmtPct(nifty.max_drawdown)}</Fig></>
            ) : (
              'Daily closes, peak to trough'
            )
          }
        />
      </StaggerGroup>
      <p className="text-small text-fg-2">
        Before tax the plan made <Fig>{pct(plan.cagr_pre_tax)}</Fig> a year; tax and costs are already in the after-tax figure.
      </p>
    </div>
  )
}

const PIT_CARDS: StrategyKey[] = ['plan', 'momentum30', 'niftybees', 'ew100']

/**
 * The point-in-time headline: one card for each of the four series, after tax, and one sentence that
 * says what happened. Nothing is typed in: the sentence is computed from the summary rows.
 */
export function PitHeadline({ perf }: { perf: PerformanceView }) {
  const pct = (v: number | null | undefined) => fmtPct(v)
  const rows = PIT_CARDS.map((k) => summaryOf(perf, k)).filter((s) => s !== undefined)
  const plan = summaryOf(perf, 'plan')
  const m30 = summaryOf(perf, 'momentum30')
  const nifty = summaryOf(perf, 'niftybees')
  if (rows.length === 0) return null
  const y0 = perf.period[0].slice(0, 4)
  const y1 = perf.period[1].slice(0, 4)
  const gap = (a: number, b: number) => `${fmtNum(Math.abs(a - b) * 100, 1)} pts ${a < b ? 'behind' : 'ahead of'}`

  return (
    <div className="flex flex-col gap-3">
      <StaggerGroup className="grid grid-cols-2 gap-3 lg:grid-cols-4 lg:gap-4">
        {rows.map((s) => {
          const isPlan = s.key === 'plan'
          const vs = isPlan && m30 ? s.cagr_after_tax - m30.cagr_after_tax : null
          return (
            <KpiCard
              key={s.key}
              label={s.key === 'momentum30' ? 'Momentum 30 fund' : STRATEGY_META[s.key].label}
              caveat={s.key === 'niftybees' ? 'Real fund' : 'Backtest'}
              icon={<StrategySwatch k={s.key} />}
              value={
                <>
                  {pct(s.cagr_after_tax)}
                  <span className="ml-1.5 text-h3 font-medium text-fg-3 max-sm:ml-0 max-sm:block">a year</span>
                </>
              }
              delta={vs !== null ? { value: vs, format: 'pts', label: 'against Momentum 30' } : undefined}
              sub={
                s.max_drawdown !== null && s.sharpe !== null ? (
                  <>Worst fall <Fig>{fmtPct(s.max_drawdown)}</Fig> · Sharpe <Fig>{fmtNum(s.sharpe, 2)}</Fig></>
                ) : (
                  'After tax and costs'
                )
              }
            />
          )
        })}
      </StaggerGroup>
      {plan ? (
        <p className="max-w-[110ch] text-small text-fg-2">
          After tax and costs, {y0}–{y1}, with delisted companies included: the plan made <Fig>{pct(plan.cagr_after_tax)}</Fig> a year
          {m30 ? <>, <Fig>{gap(plan.cagr_after_tax, m30.cagr_after_tax)}</Fig> a Momentum 30 fund</> : null}
          {nifty ? <> and <Fig>{gap(plan.cagr_after_tax, nifty.cagr_after_tax)}</Fig> NIFTYBEES</> : null}.
          {m30 && plan.cagr_after_tax < m30.cagr_after_tax ? ' That is why the engine is paper-only and the default allocation is the fund.' : null}
        </p>
      ) : null}
    </div>
  )
}
