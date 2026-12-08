import { Suspense, lazy, useEffect, useState } from 'react'
import { NavLink, useLocation } from 'react-router'
import { cn } from '@/lib/cn'
import { useData } from '@/data/useData'
import { HONESTY_COPY } from '@/components/domain'
import { Ellipsis } from '@/components/ui/icons'
import { MOBILE_TABS, NAV } from './routes'

// The sheet (Radix Dialog) is only needed after a tap on "More": keep it out of the entry chunk.
const loadMoreSheet = () => import('./MoreSheet')
const MoreSheet = lazy(loadMoreSheet)

const TAB =
  'flex h-14 min-w-0 flex-1 flex-col items-center justify-center gap-0.5 text-[11px] font-medium leading-4 ' +
  'transition-colors duration-[120ms] ease-standard'

/** Mobile navigation: five-item bottom bar (labels always shown); "More" opens a bottom sheet. */
export function MobileNav() {
  const { pathname } = useLocation()
  const [open, setOpen] = useState(false)
  const [wanted, setWanted] = useState(false)
  const meta = useData('meta')
  const tabs = NAV.filter((n) => MOBILE_TABS.includes(n.path))
  const more = NAV.filter((n) => !MOBILE_TABS.includes(n.path))
  const moreActive = more.some((n) => n.path === pathname)

  useEffect(() => setOpen(false), [pathname])

  return (
    <>
      <nav
        aria-label="Primary"
        className="no-print fixed inset-x-0 bottom-0 z-30 border-t border-line-subtle bg-topbar backdrop-blur-md backdrop-saturate-150 safe-bottom lg:hidden"
      >
        <ul className="mx-auto flex max-w-[560px] items-stretch px-1">
          {tabs.map((item) => {
            const Icon = item.icon
            return (
              <li key={item.path} className="flex min-w-0 flex-1">
                <NavLink
                  to={item.path}
                  end={item.path === '/'}
                  className={({ isActive }) => cn(TAB, 'relative', isActive ? 'text-fg-1' : 'text-fg-3')}
                >
                  {({ isActive }) => (
                    <>
                      {isActive ? <span aria-hidden className="absolute inset-x-5 top-0 h-0.5 rounded-b-full bg-accent" /> : null}
                      <Icon size={20} strokeWidth={1.75} aria-hidden className={isActive ? 'text-accent-fg' : undefined} />
                      <span className="truncate">{item.label}</span>
                    </>
                  )}
                </NavLink>
              </li>
            )
          })}
          <li className="flex min-w-0 flex-1">
            <button
              type="button"
              aria-haspopup="dialog"
              aria-expanded={open}
              onPointerEnter={() => void loadMoreSheet()}
              onFocus={() => void loadMoreSheet()}
              onClick={() => {
                setWanted(true)
                setOpen(true)
              }}
              className={cn(TAB, 'relative', moreActive ? 'text-fg-1' : 'text-fg-3')}
            >
              {moreActive ? <span aria-hidden className="absolute inset-x-5 top-0 h-0.5 rounded-b-full bg-accent" /> : null}
              <Ellipsis size={20} strokeWidth={1.75} aria-hidden className={moreActive ? 'text-accent-fg' : undefined} />
              <span>More</span>
            </button>
          </li>
        </ul>
      </nav>

      {wanted ? (
        <Suspense fallback={null}>
          <MoreSheet open={open} onOpenChange={setOpen} items={more} disclaimer={meta.status === 'ready' ? meta.data.disclaimer : HONESTY_COPY['not-advice']} />
        </Suspense>
      ) : null}
    </>
  )
}
