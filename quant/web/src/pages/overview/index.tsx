import { fmtDate, fmtWeekday } from '@/lib/dates'
import { hasPlan } from '@/data/types'
import { readyOr, useData } from '@/data/useData'
import { StatusBanner } from '@/components/domain'
import { DataBoundary, EmptyState, Page, Reveal, Section, Skeleton } from '@/components/ui'
import { ClipboardList, ICON } from '@/components/ui/icons'
import { BacktestTeaser } from './components/BacktestTeaser'
import { HorizonsStrip } from './components/Horizons'
import { LatestFilings } from './components/LatestFilings'
import { LiveScorecard } from './components/LiveScorecard'
import { NextOrdersCard } from './components/NextOrders'
import { AssumedAccountNote, DataChecksCard, KpiRow, RegimeCard } from './components/PlanSummary'

function PlanSkeleton() {
  return (
    <div className="flex flex-col gap-3 lg:gap-4">
      <Skeleton variant="block" height={132} />
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4 lg:gap-4">
        {[0, 1, 2, 3].map((i) => (
          <Skeleton key={i} variant="kpi" />
        ))}
      </div>
      <div className="grid gap-3 lg:grid-cols-12 lg:gap-4">
        <Skeleton variant="chart" height={180} className="lg:col-span-5" />
        <Skeleton variant="chart" height={180} className="lg:col-span-7" />
      </div>
    </div>
  )
}

/** Overview: is the system healthy, what changed, what to do next. Each file fails on its own. */
export default function OverviewPage() {
  const plan = useData('plan')
  const meta = useData('meta')
  const performance = useData('performance')
  const tracker = useData('tracker')
  const news = useData('news')

  const planData = readyOr(plan)
  const sheetDate = planData && hasPlan(planData) ? planData.date : null

  return (
    <Page
      title="Overview"
      description={
        sheetDate
          ? `The sheet for ${fmtWeekday(sheetDate)} ${fmtDate(sheetDate)}: system health, what changed, and what to do next.`
          : 'System health, what changed, and what to do next.'
      }
    >
      {/* ---- Today: status, account, regime, checks (plan.json) */}
      <DataBoundary state={plan} file="plan" skeleton={<PlanSkeleton />}>
        {(p) =>
          hasPlan(p) ? (
            <div className="flex flex-col gap-3 lg:gap-4">
              <Reveal>
                <StatusBanner plan={p} />
              </Reveal>
              <AssumedAccountNote plan={p} />
              <KpiRow plan={p} />
              <div className="grid gap-3 lg:grid-cols-12 lg:gap-4">
                <Reveal className="lg:col-span-5" delay={0.06}>
                  <RegimeCard plan={p} />
                </Reveal>
                <Reveal className="lg:col-span-7" delay={0.09}>
                  <DataChecksCard plan={p} />
                </Reveal>
              </div>
            </div>
          ) : (
            <EmptyState
              variant="card"
              icon={<ClipboardList {...ICON} size={18} />}
              title="No rebalance sheet yet"
              body="The server writes it at 20:15 IST. Status, orders and guardrails appear here after the first run."
            />
          )
        }
      </DataBoundary>

      {/* ---- Action and evidence */}
      <div className="grid gap-3 lg:grid-cols-12 lg:gap-4">
        <Reveal className="lg:col-span-7" delay={0.1}>
          <NextOrdersCard state={plan} />
        </Reveal>
        <div className="lg:col-span-5">
          <DataBoundary state={performance} file="performance" skeleton={<Skeleton variant="chart" height={260} />}>
            {(perf) => (
              <Reveal className="h-full" delay={0.12}>
                <BacktestTeaser perf={perf} />
              </Reveal>
            )}
          </DataBoundary>
        </div>
      </div>

      {/* ---- Horizons */}
      <Section title="Horizons" description="Only the 3-month plan is live. The rest are tracked or gated until they clear costs and survivorship.">
        <DataBoundary
          state={meta}
          file="meta"
          skeleton={
            <div className="grid grid-cols-2 gap-3 lg:grid-cols-3 lg:gap-4 xl:grid-cols-6">
              {[0, 1, 2, 3, 4, 5].map((i) => (
                <Skeleton key={i} variant="block" height={112} />
              ))}
            </div>
          }
        >
          {(m) =>
            m.horizons.length > 0 ? (
              <HorizonsStrip horizons={m.horizons} />
            ) : (
              <EmptyState variant="card" title="No horizons listed" body="meta.json has no horizons block yet." />
            )
          }
        </DataBoundary>
      </Section>

      {/* ---- News and the live record */}
      <div className="grid gap-3 lg:grid-cols-12 lg:gap-4">
        <div className="lg:col-span-7">
          <DataBoundary state={news} file="news" skeleton={<Skeleton variant="table" rows={5} />}>
            {(n) => (
              <Reveal className="h-full">
                <LatestFilings news={n} plan={planData} />
              </Reveal>
            )}
          </DataBoundary>
        </div>
        <Reveal className="lg:col-span-5">
          <LiveScorecard tracker={tracker} />
        </Reveal>
      </div>
    </Page>
  )
}
