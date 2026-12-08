import { cn } from '@/lib/cn'
import type { Horizon } from '@/data/types'
import { HorizonBadge } from '@/components/domain'
import { StaggerGroup } from '@/components/ui'
import { useIsLg } from '@/lib/useMediaQuery'

/** One chip per horizon: what is live, what is only tracked, what stays gated. Scrolls sideways on mobile. */
export function HorizonsStrip({ horizons }: { horizons: Horizon[] }) {
  const desktop = useIsLg()
  return (
    <div
      // Below 1024px this row scrolls sideways, so it must be reachable by keyboard.
      {...(desktop ? {} : { tabIndex: 0, role: 'region', 'aria-label': 'Horizons, scrolls sideways' })}
      className="-mx-4 overflow-x-auto px-4 pb-1 no-scrollbar focus-visible:outline-offset-[-2px] lg:mx-0 lg:overflow-visible lg:px-0 lg:pb-0"
    >
      <StaggerGroup className="flex gap-3 lg:grid lg:grid-cols-3 lg:gap-4 xl:grid-cols-6" itemClassName="min-w-[208px] flex-1 lg:min-w-0">
        {horizons.map((h) => {
          const live = h.status.toLowerCase() === 'live'
          return (
            <article
              key={h.horizon}
              className={cn('card flex h-full flex-col gap-2 p-4', live && 'border-line')}
            >
              <div className="flex items-start justify-between gap-2">
                <h3 className="text-h3 text-fg-1">{h.horizon}</h3>
              </div>
              <HorizonBadge status={h.status} className="self-start" />
              <p className="text-[12.5px] leading-[18px] text-fg-3">{h.note}</p>
            </article>
          )
        })}
      </StaggerGroup>
    </div>
  )
}
