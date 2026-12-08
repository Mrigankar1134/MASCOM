import { fmtNum, fmtPct, fmtPts } from '@/lib/format'
import type { Performance } from '@/data/types'
import { KpiCard, StaggerGroup } from '@/components/ui'
import { summaryOf } from '../lib'

const Fig = ({ children }: { children: string }) => <span className="tnum text-fg-1">{children}</span>

/** Headline figures from `summary`. Every card is a backtest number and says so. */
export function Headline({ perf }: { perf: Performance }) {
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
