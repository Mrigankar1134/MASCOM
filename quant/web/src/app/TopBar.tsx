import { Link, useLocation, useNavigation } from 'react-router'
import { useData } from '@/data/useData'
import { hasPlan } from '@/data/types'
import { FreshnessChip, StatusPill } from '@/components/domain'
import { ThemeToggle } from '@/components/ui/ThemeToggle'
import { BrandMark } from './Brand'
import { navItemFor } from './routes'

/** Sticky translucent bar: where you are, the plan status (on every page), data freshness, theme. */
export function TopBar() {
  const { pathname } = useLocation()
  const navigation = useNavigation()
  const item = navItemFor(pathname)
  const plan = useData('plan')
  const meta = useData('meta')
  const status = plan.status === 'ready' && hasPlan(plan.data) ? plan.data.status : null
  const title = item?.label ?? (pathname.startsWith('/_kit') ? 'Component kit' : 'quantmodel')

  return (
    <header className="sticky top-0 z-20 border-b border-line-subtle bg-topbar backdrop-blur-md backdrop-saturate-150">
      <div className="mx-auto flex h-[52px] w-full max-w-[1320px] items-center gap-3 px-4 lg:h-14 lg:px-8">
        <Link to="/" aria-label="quantmodel: Overview" className="tap rounded-md lg:hidden">
          <BrandMark size={26} />
        </Link>
        <div className="flex min-w-0 flex-1 items-center gap-2 text-[13.5px]">
          {/* "System / System" would say the same thing twice. */}
          {item && item.group !== item.label ? (
            <>
              <span className="hidden text-fg-3 lg:inline">{item.group}</span>
              <span aria-hidden className="hidden text-fg-disabled lg:inline">/</span>
            </>
          ) : null}
          <span className="truncate font-semibold text-fg-1 max-lg:text-[15px] lg:font-medium">{title}</span>
        </div>
        <div className="flex shrink-0 items-center gap-2">
          {plan.status === 'loading' ? (
            <span aria-hidden className="qm-skeleton h-6 w-[76px] rounded-full lg:h-7" />
          ) : (
            <Link to="/plan" className="tap rounded-full" title="Open today's plan">
              <StatusPill
                status={status}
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
        <div aria-hidden className="absolute inset-x-0 bottom-[-1px] h-px overflow-hidden">
          <div className="qm-skeleton h-full w-full rounded-none" style={{ background: 'linear-gradient(90deg, transparent 25%, var(--accent) 50%, transparent 75%)', backgroundSize: '200% 100%' }} />
        </div>
      ) : null}
    </header>
  )
}
