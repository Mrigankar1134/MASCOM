import { useLayoutEffect, useRef, useState } from 'react'
import { Link, NavLink, useLocation } from 'react-router'
import { cn } from '@/lib/cn'
import { ICON_NAV } from '@/components/ui/icons'
import { BrandMark } from './Brand'
import { NAV, NAV_GROUPS } from './routes'

/** Desktop navigation: fixed 232px rail, three labelled groups, one accent bar that slides to the active item. */
export function Sidebar() {
  const { pathname } = useLocation()
  const navRef = useRef<HTMLElement>(null)
  const [bar, setBar] = useState<{ top: number; height: number } | null>(null)

  useLayoutEffect(() => {
    const nav = navRef.current
    if (!nav) return
    const measure = () => {
      const el = nav.querySelector<HTMLElement>('a[aria-current="page"]')
      setBar(el ? { top: el.offsetTop, height: el.offsetHeight } : null)
    }
    measure()
    const ro = new ResizeObserver(measure)
    ro.observe(nav)
    return () => ro.disconnect()
  }, [pathname])

  return (
    <aside className="fixed inset-y-0 left-0 z-30 hidden w-[232px] flex-col border-r border-line-subtle bg-bg lg:flex">
      <Link to="/" className="mx-3 mt-3 flex items-center gap-2.5 rounded-md px-2 py-2">
        <BrandMark />
        <span className="flex flex-col">
          <span className="text-[15px] font-semibold leading-5 tracking-[-0.01em] text-fg-1">quantmodel</span>
          <span className="text-[10.5px] font-semibold uppercase leading-4 tracking-[0.08em] text-fg-3">NSE India</span>
        </span>
      </Link>

      <nav ref={navRef} aria-label="Primary" className="relative mt-4 flex-1 overflow-y-auto px-3 pb-4">
        {bar ? (
          <span
            aria-hidden
            className="absolute left-0 w-0.5 rounded-r-full bg-accent transition-[transform,height] duration-[180ms] ease-standard"
            style={{ top: 0, height: bar.height - 16, transform: `translateY(${bar.top + 8}px)` }}
          />
        ) : null}
        {NAV_GROUPS.map((group) => (
          <div key={group} className="mb-5 last:mb-0">
            <p id={`nav-${group}`} className="mb-1.5 px-3 text-overline text-fg-3">{group}</p>
            <ul aria-labelledby={`nav-${group}`} className="flex flex-col gap-0.5">
              {NAV.filter((n) => n.group === group).map((item) => {
                const Icon = item.icon
                return (
                  <li key={item.path}>
                    <NavLink
                      to={item.path}
                      end={item.path === '/'}
                      title={item.question}
                      className={({ isActive }) =>
                        cn(
                          'group flex h-9 items-center gap-3 rounded-sm px-3 text-[13.5px] font-medium',
                          'transition-colors duration-[120ms] ease-standard',
                          isActive ? 'bg-surface-2 text-fg-1' : 'text-fg-2 hover:bg-neutral-soft hover:text-fg-1',
                        )
                      }
                    >
                      {({ isActive }) => (
                        <>
                          <Icon {...ICON_NAV} className={cn('shrink-0', isActive ? 'text-accent-fg' : 'text-fg-3 group-hover:text-fg-2')} />
                          {item.label}
                        </>
                      )}
                    </NavLink>
                  </li>
                )
              })}
            </ul>
          </div>
        ))}
      </nav>

      <div className="border-t border-line-subtle px-6 py-4">
        <p className="text-[12px] leading-[18px] text-fg-3">Research output, not advice.</p>
        <p className="text-[12px] leading-[18px] text-fg-3">The system never places orders.</p>
      </div>
    </aside>
  )
}
