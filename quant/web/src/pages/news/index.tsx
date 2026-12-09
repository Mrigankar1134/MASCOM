import { useMemo, useState } from 'react'
import { sum } from '@/lib/stats'
import type { News, PlanFile } from '@/data/types'
import { readyOr, useData, type DataState } from '@/data/useData'
import { DataBoundary, EmptyState, ErrorState, Page, Reveal, Section, Skeleton } from '@/components/ui'
import { ICON, Newspaper } from '@/components/ui/icons'
import { Feed, NO_FILTERS, type FeedFilters } from './components/Feed'
import { NoMonthlyHistory, RareClassesChart, RoutineVolumeChart } from './components/MonthlyCharts'
import { NewsKpis } from './components/NewsKpis'
import { ClassEffects, PlanFlags } from './components/SidePanels'
import { LlmPanel } from './components/LlmPanel'
import { classesIn, flaggedOrders, monthRows, planTickers, toFeed, windowDays } from './lib'

function NewsSkeleton() {
  return (
    <div className="flex flex-col gap-6 lg:gap-8">
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4 lg:gap-4">
        {[0, 1, 2, 3].map((i) => (
          <Skeleton key={i} variant="kpi" />
        ))}
      </div>
      <div className="grid gap-3 lg:grid-cols-12 lg:gap-4">
        <Skeleton variant="table" rows={9} className="lg:col-span-8" />
        <div className="flex flex-col gap-3 lg:col-span-4 lg:gap-4">
          <Skeleton variant="block" height={220} />
          <Skeleton variant="block" height={360} />
        </div>
      </div>
      <Skeleton variant="chart" height={280} />
    </div>
  )
}

function NewsContent({ news, plan }: { news: News; plan: DataState<PlanFile> }) {
  const planData = readyOr(plan)
  const held = useMemo(() => planTickers(planData), [planData])
  const flagged = useMemo(() => flaggedOrders(planData), [planData])
  const items = useMemo(() => toFeed(news, held), [news, held])
  const classes = useMemo(() => classesIn(items), [items])
  const days = useMemo(() => windowDays(news), [news])
  const rows = useMemo(() => monthRows(news.monthly), [news.monthly])

  const [filters, setFilters] = useState<FeedFilters>(NO_FILTERS)

  const since = rows[0]?.month.slice(0, 4) ?? null
  const vetoTotal = rows.length > 0 ? sum(rows.map((r) => r.HARD_VETO)) : null

  return (
    <>
      <NewsKpis news={news} items={items} planKnown={held !== null} windowDays={days} />

      <div className="grid gap-3 lg:grid-cols-12 lg:gap-4">
        {/* On wide screens the feed takes the height of the side column and scrolls inside it. */}
        <Reveal className={items.length > 0 ? 'relative min-w-0 lg:col-span-8 lg:min-h-[720px]' : 'min-w-0 lg:col-span-8'} delay={0.06}>
          <Feed
            items={items}
            classes={classes}
            filters={filters}
            onChange={setFilters}
            planKnown={held !== null}
            windowDays={days}
            className={items.length > 0 ? 'lg:absolute lg:inset-0' : undefined}
          />
        </Reveal>
        <div className="flex min-w-0 flex-col gap-3 lg:col-span-4 lg:gap-4">
          <Reveal delay={0.09}>
            <PlanFlags
              plan={plan}
              flagged={flagged}
              items={items}
              windowDays={days}
              activeTicker={filters.query}
              onPick={(ticker) => setFilters({ ...NO_FILTERS, query: ticker })}
            />
          </Reveal>
          {news.llm ? (
            <Reveal delay={0.1}>
              <LlmPanel llm={news.llm} />
            </Reveal>
          ) : null}
          <Reveal delay={0.12}>
            <ClassEffects vetoTotal={vetoTotal} since={since} />
          </Reveal>
        </div>
      </div>

      <Section
        title="Filings per month"
        description="How much arrives, and how rarely it matters. The risk-relevant classes get their own rows: they would vanish in the stack."
      >
        {rows.length === 0 ? (
          <NoMonthlyHistory />
        ) : (
          <div className="flex flex-col gap-3 lg:gap-4">
            <Reveal>
              <RoutineVolumeChart rows={rows} />
            </Reveal>
            <Reveal>
              <RareClassesChart rows={rows} />
            </Reveal>
          </div>
        )}
      </Section>
    </>
  )
}

/** News: which material filings arrived, and what they do to the plan. plan.json is an optional join. */
export default function NewsPage() {
  const news = useData('news')
  const plan = useData('plan')
  return (
    <Page title="News and filings" description="NSE corporate announcements, classified by transparent rules. Flags inform the sheet; they never trade by themselves.">
      {news.status === 'error' ? (
        // The feed is gone, but how filings act on the plan is fixed copy: keep it on the page.
        <div className="flex flex-col gap-3 lg:gap-4">
          <ErrorState error={news.error} onRetry={news.retry} file="news" />
          <div className="grid gap-3 lg:grid-cols-12 lg:gap-4">
            <EmptyState
              variant="card"
              className="lg:col-span-8"
              icon={<Newspaper {...ICON} size={18} />}
              title="The feed and the monthly counts are unavailable"
              body="Both come from news.json. The rules for each class do not depend on it and are shown alongside."
            />
            <div className="lg:col-span-4">
              <ClassEffects vetoTotal={null} since={null} />
            </div>
          </div>
        </div>
      ) : (
        <DataBoundary state={news} file="news" skeleton={<NewsSkeleton />}>
          {(n) => <NewsContent news={n} plan={plan} />}
        </DataBoundary>
      )}
    </Page>
  )
}
