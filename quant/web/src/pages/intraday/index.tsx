import { fmtPct } from '@/lib/format'
import { useData } from '@/data/useData'
import type { Tracker } from '@/data/types'
import { HONESTY_COPY } from '@/components/domain'
import { Callout, DataBoundary, EmptyState, Page, Reveal, Section, Skeleton } from '@/components/ui'
import { Database, ICON } from '@/components/ui/icons'
import { CumulativeSpread } from './components/CumulativeSpread'
import { DailyIc } from './components/DailyIc'
import { LiveDays } from './components/LiveDays'
import { Schedule } from './components/Schedule'
import { SnapshotIc } from './components/SnapshotIc'
import { TrackerKpis } from './components/TrackerKpis'
import { VariantsCompared } from './components/VariantsCompared'

function IntradaySkeleton() {
  return (
    <div className="flex flex-col gap-6 lg:gap-8">
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4 lg:gap-4">
        {[0, 1, 2, 3].map((i) => (
          <Skeleton key={i} variant="kpi" />
        ))}
      </div>
      <Skeleton variant="chart" height={320} />
      <Skeleton variant="chart" height={280} />
      <div className="grid gap-3 lg:grid-cols-2 lg:gap-4">
        <Skeleton variant="chart" height={264} />
        <Skeleton variant="chart" height={264} />
      </div>
    </div>
  )
}

function IntradayBody({ t }: { t: Tracker }) {
  const cur = t.comparison.find((v) => v.key === 'sector_long') ?? t.comparison.at(-1)
  const hasSeries = (t.current.dates?.length ?? 0) > 0

  return (
    <>
      <Callout tone="info">
        <p className="max-w-[92ch]">
          <span className="font-medium text-fg-1">{HONESTY_COPY.intraday}</span>
          {cur && t.cost_floor > 0 ? (
            <>
              {' '}Before costs the predicted winners beat the predicted losers by about{' '}
              <span className="tnum text-fg-1">{fmtPct(cur.tmb, { digits: 2 })}</span> a day; one round trip costs about{' '}
              <span className="tnum text-fg-1">{fmtPct(t.cost_floor, { digits: 2 })}</span>. It is used to follow the day and to time buys
              from the plan, not to trade by itself.
            </>
          ) : null}
        </p>
      </Callout>

      <TrackerKpis cur={cur} tracker={t} />

      <Section id="signal" title="Signal against costs" description="A real ranking signal, measured over the same sessions, and what trading it would cost.">
        {hasSeries ? (
          <div className="flex flex-col gap-3 lg:gap-4">
            <Reveal>
              <CumulativeSpread current={t.current} costFloor={t.cost_floor} />
            </Reveal>
            <Reveal delay={0.03}>
              <DailyIc current={t.current} cur={cur} />
            </Reveal>
          </div>
        ) : (
          <EmptyState
            variant="card"
            icon={<Database {...ICON} size={18} />}
            title="No backtest records on this machine yet"
            body="The charts appear once the tracker's session replay has been exported."
          />
        )}
      </Section>

      <Section id="detail" title="Where the signal is strongest" description="By time of day, and by version of the tracker.">
        <div className="grid gap-3 lg:grid-cols-2 lg:gap-4">
          {hasSeries ? (
            <Reveal>
              <SnapshotIc current={t.current} />
            </Reveal>
          ) : null}
          <Reveal delay={0.03} className={hasSeries ? undefined : 'lg:col-span-2'}>
            <VariantsCompared comparison={t.comparison} currentKey={cur?.key} />
          </Reveal>
        </div>
      </Section>

      <Section id="operations" title="How it runs" description="The server's routine on a trading day, and the live record so far.">
        <div className="grid gap-3 lg:grid-cols-2 lg:gap-4">
          <Reveal>
            <Schedule steps={t.schedule} />
          </Reveal>
          <Reveal delay={0.03}>
            <LiveDays days={t.live_days} replayed={cur?.days} />
          </Reveal>
        </div>
      </Section>
    </>
  )
}

/** Intraday: is the same-day signal real, and why is it not traded. */
export default function IntradayPage() {
  const tracker = useData('tracker')
  return (
    <Page title="Intraday tracker" description="Tracked, not traded.">
      <DataBoundary state={tracker} file="tracker" skeleton={<IntradaySkeleton />}>
        {(t) => <IntradayBody t={t} />}
      </DataBoundary>
    </Page>
  )
}
