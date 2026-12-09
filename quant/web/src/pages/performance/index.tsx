import { useState } from 'react'
import { fmtDate } from '@/lib/dates'
import { tidy } from '@/lib/text'
import { useIsSm } from '@/lib/useMediaQuery'
import type { Performance } from '@/data/types'
import { useData } from '@/data/useData'
import { HONESTY_COPY } from '@/components/domain'
import { Callout, DataBoundary, EmptyState, Reveal, Section, Segmented, Skeleton } from '@/components/ui'
import { ChartLine, ICON, ICON_SM, Info } from '@/components/ui/icons'
import { GrowthDrawdown } from './components/GrowthDrawdown'
import { Headline, PitHeadline } from './components/Headline'
import { SinceEtf } from './components/SinceEtf'
import { SummaryTable } from './components/SummaryTable'
import { YearByYear } from './components/YearByYear'
import { defaultBasis, hasPit, viewOf, type Basis } from './lib'

function PerformanceSkeleton() {
  return (
    <div className="flex flex-col gap-6 lg:gap-8">
      <Skeleton variant="block" height={40} />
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
    </div>
  )
}

/** "Point-in-time universe" on a phone is one word too many for the two options to share a row. */
const basisOptions = (roomy: boolean): { value: Basis; label: string }[] => [
  { value: 'pit', label: roomy ? 'Point-in-time universe' : 'Point-in-time' },
  { value: 'legacy', label: "Today's list (survivor view)" },
]

function Body({ perf }: { perf: Performance }) {
  const pit = hasPit(perf)
  const [chosen, setBasis] = useState<Basis>(() => defaultBasis(perf))
  const isSm = useIsSm()
  const basis: Basis = pit ? chosen : 'legacy'
  const view = viewOf(perf, basis)
  const hasBacktest = view.summary.length > 0 && view.growth.dates.length > 0
  const period = view.period[0] && view.period[1] ? `${fmtDate(view.period[0])} – ${fmtDate(view.period[1])}` : null
  const survivorship = perf.notes[1] ?? HONESTY_COPY.survivorship

  return (
    <>
      <div className="flex flex-col gap-3">
        <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2">
          {pit ? (
            <Segmented<Basis> ariaLabel="Universe the backtest is measured on" value={basis} onChange={setBasis} options={basisOptions(isSm)} />
          ) : (
            <p className="text-small font-medium text-fg-1">Today's list (survivor view)</p>
          )}
          {period ? <p className="text-small text-fg-3">Out of sample, {period}</p> : null}
        </div>

        {basis === 'pit' ? (
          <p className="flex max-w-[120ch] items-start gap-1.5 text-small text-fg-2">
            <Info {...ICON_SM} className="mt-[3px] shrink-0 text-fg-3" />
            <span>
              {view.notes.length > 0
                ? view.notes.map(tidy).join(' ')
                : "Measured on NSE's point-in-time universe: the stocks that were actually in the index at the time, delisted companies included. Backtest, not a promise."}
            </span>
          </p>
        ) : (
          <Callout tone="warn" title="Survivor view: these numbers are too good">
            {tidy(survivorship)}
            {pit
              ? ' The point-in-time view is the one to trust.'
              : ' This export has no point-in-time block yet, so the survivor view is the only one that can be shown.'}
          </Callout>
        )}
      </div>

      {hasBacktest ? (
        <>
          {basis === 'pit' ? <PitHeadline perf={view} /> : <Headline perf={view} />}
          <Reveal delay={0.06}>
            <GrowthDrawdown key={basis} perf={view} basis={basis} etfStart={basis === 'legacy' ? perf.since_etf.start : ''} />
          </Reveal>
          <Section
            title="Returns in detail"
            description="Every strategy in this view: what it made before and after tax, what it risked, and how each calendar year went."
          >
            <div className="flex flex-col gap-3 lg:gap-4">
              <SummaryTable key={`summary-${basis}`} perf={view} basis={basis} />
              {view.yearly.years.length > 0 ? <YearByYear key={`yearly-${basis}`} perf={view} /> : null}
            </div>
          </Section>
          {basis === 'legacy' ? (
            <Section
              title="The real-fund test"
              description="A backtest can only be checked against funds that actually traded. This is the stretch where a Momentum 30 fund did."
            >
              <SinceEtf perf={perf} />
            </Section>
          ) : null}
        </>
      ) : (
        <EmptyState
          variant="card"
          icon={<ChartLine {...ICON} size={18} />}
          title="No backtest in this export yet"
          body="performance.json has no summary or growth series. It is rebuilt when the research is re-run."
        />
      )}
    </>
  )
}

/** Evidence → Performance: the backtest against index funds, on the point-in-time universe first. */
export default function PerformanceTab() {
  const state = useData('performance')
  return (
    <DataBoundary state={state} file="performance" skeleton={<PerformanceSkeleton />}>
      {(p) => <Body perf={p} />}
    </DataBoundary>
  )
}
