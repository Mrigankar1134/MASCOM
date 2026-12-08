import { Skeleton } from '@/components/ui/States'

/** Shown while a lazy route's code loads: the shape of a page, no spinner. */
export function RouteFallback() {
  return (
    <div data-loading aria-busy="true" role="status" aria-label="Loading page" className="flex flex-col gap-6 lg:gap-8">
      <div>
        <div className="qm-skeleton h-6 w-44" />
        <div className="qm-skeleton mt-3 h-3.5 w-80 max-w-full" />
      </div>
      <Skeleton variant="block" height={128} />
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4 lg:gap-4">
        {[0, 1, 2, 3].map((i) => (
          <Skeleton key={i} variant="kpi" />
        ))}
      </div>
      <Skeleton variant="chart" height={240} />
    </div>
  )
}
