import { lazy } from 'react'
import { Page, Skeleton } from '@/components/ui'
import { RouteTabs, useRouteTab } from '@/app/RouteTabs'

// Each tab keeps its own chunk: the page shell loads first, the open tab's code second.
const Intraday = lazy(() => import('@/pages/intraday'))
const News = lazy(() => import('@/pages/news'))

const fallback = (
  <div className="flex flex-col gap-6 lg:gap-8">
    <div className="grid grid-cols-2 gap-3 lg:grid-cols-4 lg:gap-4">
      {[0, 1, 2, 3].map((i) => (
        <Skeleton key={i} variant="kpi" />
      ))}
    </div>
    <Skeleton variant="chart" height={320} />
  </div>
)

const DESCRIPTION: Record<string, string> = {
  intraday: 'The same-day tracker: a real signal that is smaller than trading costs. Tracked, not traded.',
  news: 'NSE corporate announcements, classified by transparent rules. Flags inform the sheet; they never trade by themselves.',
}

/** Live signals: what arrives during the day. The intraday tracker and the filings feed are its two tabs. */
export default function SignalsPage() {
  const tab = useRouteTab() ?? 'intraday'
  return (
    <Page title="Live signals" docTitle={tab === 'news' ? 'News · Live signals' : 'Intraday · Live signals'} description={DESCRIPTION[tab]}>
      <RouteTabs
        ariaLabel="Live signals"
        tabs={[
          { id: 'intraday', body: Intraday, fallback },
          { id: 'news', body: News, fallback },
        ]}
      />
    </Page>
  )
}
