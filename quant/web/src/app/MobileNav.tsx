import { NavLink } from 'react-router'
import { cn } from '@/lib/cn'
import { NAV } from './routes'

const TAB =
  'flex h-14 min-w-0 flex-1 flex-col items-center justify-center gap-0.5 text-[11px] font-medium leading-4 ' +
  'transition-colors duration-[120ms] ease-standard'

/** Mobile navigation: the five destinations in a bottom bar, labels always shown. */
export function MobileNav() {
  return (
    <nav
      aria-label="Primary"
      className="no-print fixed inset-x-0 bottom-0 z-30 border-t border-line-subtle bg-topbar backdrop-blur-md backdrop-saturate-150 safe-bottom lg:hidden"
    >
      <ul className="mx-auto flex max-w-[560px] items-stretch px-1">
        {NAV.map((item) => {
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
                    <span className="max-w-full truncate px-0.5">{item.label}</span>
                  </>
                )}
              </NavLink>
            </li>
          )
        })}
      </ul>
    </nav>
  )
}
