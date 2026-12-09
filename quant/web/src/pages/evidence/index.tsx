import { lazy } from 'react'
import { Page, Skeleton } from '@/components/ui'
import { RouteTabs, useRouteTab } from '@/app/RouteTabs'

// Each tab keeps its own chunk: the page shell loads first, the open tab's code second.
const Performance = lazy(() => import('@/pages/performance'))
const Research = lazy(() => import('@/pages/research'))

const fallback = (
  <div className="flex flex-col gap-6 lg:gap-8">
    <Skeleton variant="block" height={40} />
    <Skeleton variant="chart" height={320} />
  </div>
)

const DESCRIPTION: Record<string, string> = {
  performance: "The backtest against index funds, measured first on NSE's point-in-time universe (delisted companies included).",
  research: 'What is running, what was adopted, and what was tried and rejected.',
}

/** Evidence: why the engine is where it is. Performance and Research are its two tabs. */
export default function EvidencePage() {
  const tab = useRouteTab() ?? 'performance'
  return (
    <Page title="Evidence" docTitle={tab === 'research' ? 'Research · Evidence' : 'Performance · Evidence'} description={DESCRIPTION[tab]}>
      <RouteTabs
        ariaLabel="Evidence"
        tabs={[
          { id: 'performance', body: Performance, fallback },
          { id: 'research', body: Research, fallback },
        ]}
      />
    </Page>
  )
}
