import { Link, useLocation, useNavigation } from 'react-router'
import { useData } from '@/data/useData'
import { hasPlan } from '@/data/types'
import { FreshnessChip, ModePill } from '@/components/domain'
import { ThemeToggle } from '@/components/ui/ThemeToggle'
import { BrandMark } from './Brand'
import { navItemFor, tabFor } from './routes'

/** Sticky translucent bar: where you are, the mode (on every page), data freshness, theme. */
export function TopBar() {
  const { pathname } = useLocation()
  const navigation = useNavigation()
  const item = navItemFor(pathname)
  const tab = item ? tabFor(item, pathname) : undefined
  const plan = useData('plan')
  const meta = useData('meta')
  const sheet = plan.status === 'ready' && hasPlan(plan.data) ? plan.data : null
  const title = item?.label ?? (pathname.startsWith('/_kit') ? 'Component kit' : 'quantmodel')

  return (
    <header className="sticky top-0 z-20 border-b border-line-subtle bg-topbar backdrop-blur-md backdrop-saturate-150">
      <div className="mx-auto flex h-[52px] w-full max-w-[1320px] items-center gap-3 px-4 lg:h-14 lg:px-8">
        <Link to="/" aria-label="quantmodel: Today" className="tap rounded-md lg:hidden">
          <BrandMark size={26} />
        </Link>
        <div className="flex min-w-0 flex-1 items-center gap-2 text-[13.5px]">
          <span className="truncate font-semibold text-fg-1 max-lg:text-[15px] lg:font-medium">{title}</span>
          {tab ? (
            <>
              <span aria-hidden className="text-fg-disabled max-sm:hidden">/</span>
              <span className="truncate text-fg-3 max-sm:hidden">{tab.label}</span>
            </>
          ) : null}
        </div>
        <div className="flex shrink-0 items-center gap-2">
          {plan.status === 'loading' ? (
            <span aria-hidden className="qm-skeleton h-6 w-[88px] rounded-full lg:h-7" />
          ) : (
            <Link to="/" className="tap rounded-full" title="Open today's sheet">
              <ModePill
                mode={sheet ? sheet.mode ?? null : undefined}
                compact
                fallback={plan.status === 'error' ? 'Plan unavailable' : undefined}
                className="lg:h-7 lg:px-2.5 lg:text-[12.5px]"
              />
            </Link>
          )}
          {meta.status === 'ready' ? <FreshnessChip stamp={meta.data.generated_at} className="max-md:hidden" /> : null}
          <ThemeToggle className="-mr-1.5 lg:mr-0" />
        </div>
      </div>
      {navigation.state === 'loading' ? (
        <div aria-hidden data-loading className="absolute inset-x-0 bottom-[-1px] h-px overflow-hidden">
          <div className="qm-skeleton h-full w-full rounded-none" style={{ background: 'linear-gradient(90deg, transparent 25%, var(--accent) 50%, transparent 75%)', backgroundSize: '200% 100%' }} />
        </div>
      ) : null}
    </header>
  )
}
