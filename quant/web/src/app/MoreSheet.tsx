import { NavLink } from 'react-router'
import { cn } from '@/lib/cn'
import { ChevronRight, ICON, ICON_NAV } from '@/components/ui/icons'
import { Sheet } from '@/components/ui/Overlay'
import type { NavItem } from './routes'

export interface MoreSheetProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  items: NavItem[]
  disclaimer: string
}

/** The mobile "More" bottom sheet: the pages that do not fit the tab bar, plus the disclaimer. */
export default function MoreSheet({ open, onOpenChange, items, disclaimer }: MoreSheetProps) {
  return (
    <Sheet open={open} onOpenChange={onOpenChange} title="More" description="Evidence and system pages">
      <ul className="flex flex-col gap-1">
        {items.map((item) => {
          const Icon = item.icon
          return (
            <li key={item.path}>
              <NavLink
                to={item.path}
                onClick={() => onOpenChange(false)}
                className={({ isActive }) =>
                  cn(
                    'flex min-h-14 items-center gap-3 rounded-md border px-3 py-2',
                    isActive ? 'border-line bg-surface-2' : 'border-transparent active:bg-surface-2',
                  )
                }
              >
                {({ isActive }) => (
                  <>
                    <span className={cn('flex size-9 shrink-0 items-center justify-center rounded-md border border-line-subtle bg-surface-2', isActive ? 'text-accent-fg' : 'text-fg-2')}>
                      <Icon {...ICON_NAV} />
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block text-h3 text-fg-1">{item.label}</span>
                      <span className="block truncate text-[12.5px] leading-[18px] text-fg-3">{item.question}</span>
                    </span>
                    <ChevronRight {...ICON} className="shrink-0 text-fg-disabled" />
                  </>
                )}
              </NavLink>
            </li>
          )
        })}
      </ul>
      <p className="mt-4 border-t border-line-subtle pt-4 text-[12.5px] leading-[18px] text-fg-3">{disclaimer}</p>
    </Sheet>
  )
}
