import { fmtDate } from '@/lib/dates'
import type { Performance } from '@/data/types'
import { readyOr, useData } from '@/data/useData'
import { DataBoundary, EmptyState, Page, Reveal, Section, Skeleton } from '@/components/ui'
import { ChartLine, ICON } from '@/components/ui/icons'
import { GrowthDrawdown } from './components/GrowthDrawdown'
import { Headline } from './components/Headline'
import { HonestyPanel } from './components/HonestyPanel'
import { SinceEtf } from './components/SinceEtf'
import { SummaryTable } from './components/SummaryTable'
import { YearByYear } from './components/YearByYear'

function PerformanceSkeleton() {
  return (
    <div className="flex flex-col gap-6 lg:gap-8">
      <Skeleton variant="block" height={148} />
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4 lg:gap-4">
        {[0, 1, 2, 3].map((i) => (
          <Skeleton key={i} variant="kpi" />
        ))}
      </div>
      <div className="flex flex-col gap-3 lg:gap-4">
        <Skeleton variant="chart" height={360} />
        <Skeleton variant="chart" height={220} />
      </div>
      <Skeleton variant="table" rows={6} />
      <Skeleton variant="chart" height={240} />
      <Skeleton variant="chart" height={320} />
    </div>
  )
}

function Body({ perf }: { perf: Performance }) {
  const hasBacktest = perf.summary.length > 0 && perf.growth.dates.length > 0
  if (!hasBacktest) {
    return (
      <EmptyState
        variant="card"
        icon={<ChartLine {...ICON} size={18} />}
        title="No backtest in this export yet"
        body="performance.json has no summary or growth series. The evening web job rebuilds it at 20:40 IST."
      />
    )
  }
  return (
    <>
      <Reveal>
        <HonestyPanel perf={perf} />
      </Reveal>
      <Headline perf={perf} />
      <Reveal delay={0.06}>
        <GrowthDrawdown perf={perf} />
      </Reveal>
      <Section
        title="Returns in detail"
        description="Every strategy in the backtest: what it made before and after tax, what it risked, and how each calendar year went."
      >
        <div className="flex flex-col gap-3 lg:gap-4">
          <SummaryTable perf={perf} />
          {perf.yearly.years.length > 0 ? <YearByYear perf={perf} /> : null}
        </div>
      </Section>
      <Section
        title="The real-fund test"
        description="A backtest can only be checked against funds that actually traded. This is the stretch where a Momentum 30 fund did."
      >
        <SinceEtf perf={perf} />
      </Section>
    </>
  )
}

/** Performance: the out-of-sample backtest against index funds, with its caveats stated first. */
export default function PerformancePage() {
  const state = useData('performance')
  const perf = readyOr(state)
  const period = perf && perf.period[0] && perf.period[1] ? `${fmtDate(perf.period[0])} – ${fmtDate(perf.period[1])}` : null

  return (
    <Page
      title="Performance"
      description={period ? `Out-of-sample backtest, ${period}, against index funds.` : 'The out-of-sample backtest against index funds.'}
    >
      <DataBoundary state={state} file="performance" skeleton={<PerformanceSkeleton />}>
        {(p) => <Body perf={p} />}
      </DataBoundary>
    </Page>
  )
}
