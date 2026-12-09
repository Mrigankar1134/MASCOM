import { useMemo } from 'react'
import { fmtDate } from '@/lib/dates'
import { readyOr, useData } from '@/data/useData'
import { Callout, DataBoundary, EmptyState, Page, Reveal, Section, Skeleton } from '@/components/ui'
import { ICON, Table2 } from '@/components/ui/icons'
import { Screener } from './components/Screener'
import { PlanByTier, TopTiersBySector } from './components/TopTiers'
import { planFlags, planTickers } from './lib'

function UniverseSkeleton() {
  return (
    <div className="flex flex-col gap-3 lg:gap-4">
      <Skeleton variant="block" height={40} />
      <Skeleton variant="table" rows={14} />
      <Skeleton variant="chart" height={280} />
    </div>
  )
}

/** Universe: where every stock ranks today under the 3-month model. Works without plan.json (no "In plan" join). */
export default function UniversePage() {
  const universe = useData('universe')
  const plan = useData('plan')
  const u = readyOr(universe)
  const planFile = readyOr(plan)
  const inPlan = useMemo(() => planTickers(planFile), [planFile])
  const flags = useMemo(() => planFlags(planFile), [planFile])

  return (
    <Page
      title="Universe"
      description={
        u ? (
          <>
            {u.stocks.length} stocks ranked by the 3-month model · as of {fmtDate(u.as_of)}
            {u.model ? <span className="mt-0.5 block text-small text-fg-3">Model: {u.model}</span> : null}
          </>
        ) : (
          'Where every stock ranks today under the 3-month model.'
        )
      }
    >
      <DataBoundary state={universe} file="universe" skeleton={<UniverseSkeleton />}>
        {(data) =>
          data.stocks.length === 0 ? (
            <EmptyState
              variant="card"
              icon={<Table2 {...ICON} size={18} />}
              title="No stocks in the universe file yet"
              body="The server writes universe.json with the evening export at 20:40 IST."
            />
          ) : (
            <>
              {plan.status === 'error' ? (
                <Callout tone="neutral">
                  <span className="text-fg-1">plan.json did not load,</span> so the “In plan” marks and filter are hidden. The
                  ranking itself is complete.
                </Callout>
              ) : null}
              <Reveal>
                <Screener stocks={data.stocks} inPlan={inPlan} flags={flags} />
              </Reveal>
              <Section
                title="Where the top-ranked stocks sit"
                description={inPlan ? 'The same ranking by sector, and how much of each tenth of it the plan holds.' : 'The same ranking by sector.'}
              >
                <div className={inPlan ? 'grid gap-3 lg:grid-cols-2 lg:gap-4' : undefined}>
                  <Reveal>
                    <TopTiersBySector stocks={data.stocks} />
                  </Reveal>
                  {inPlan ? (
                    <Reveal delay={0.03}>
                      <PlanByTier stocks={data.stocks} inPlan={inPlan} />
                    </Reveal>
                  ) : null}
                </div>
              </Section>
            </>
          )
        }
      </DataBoundary>
    </Page>
  )
}
