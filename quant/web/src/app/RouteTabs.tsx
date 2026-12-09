import { Suspense, useEffect, useRef, type ComponentType, type LazyExoticComponent, type ReactNode } from 'react'
import { useLocation, useNavigate } from 'react-router'
import { navItemFor, tabFor, tabPath } from './routes'
import { TabPanel, Tabs } from '@/components/ui'

export interface RouteTab {
  id: string
  /** The tab's content: a lazy component, so each tab keeps its own chunk. */
  body: LazyExoticComponent<ComponentType>
  /** Shown while the tab's code loads. */
  fallback: ReactNode
}

export interface RouteTabsProps {
  ariaLabel: string
  tabs: RouteTab[]
}

/** The id of the open tab of the current page ("research" on /evidence/research). */
export function useRouteTab(): string | undefined {
  const { pathname } = useLocation()
  const item = navItemFor(pathname)
  return item ? tabFor(item, pathname)?.id : undefined
}

/**
 * Tabs whose state is the address: /evidence/research opens the Research tab, so a tab can be
 * linked to, bookmarked and reached by the old site's hashes. Only the open tab is rendered.
 */
export function RouteTabs({ ariaLabel, tabs }: RouteTabsProps) {
  const { pathname } = useLocation()
  const navigate = useNavigate()
  const item = navItemFor(pathname)
  const open = (item ? tabFor(item, pathname)?.id : undefined) ?? tabs[0].id
  const labels = new Map((item?.tabs ?? []).map((t) => [t.id, t.label]))
  // A click selects a tab twice (on mouse-down and again on focus) before the address has changed:
  // remember what was asked for, so one click is one history entry and Back returns to the last tab.
  const asked = useRef(open)
  useEffect(() => { asked.current = open }, [open])
  const go = (id: string) => {
    if (!item || id === asked.current) return
    asked.current = id
    navigate(tabPath(item, id))
  }
  return (
    <Tabs
      ariaLabel={ariaLabel}
      value={open}
      onChange={go}
      items={tabs.map((t) => ({ id: t.id, label: labels.get(t.id) ?? t.id }))}
    >
      {tabs.map((t) => {
        const Body = t.body
        return (
          <TabPanel key={t.id} id={t.id} className="flex flex-col gap-6 pt-5! focus-visible:outline-offset-4 lg:gap-8 lg:pt-6!">
            {t.id === open ? (
              <Suspense fallback={<div data-loading aria-busy="true" role="status" aria-label="Loading">{t.fallback}</div>}>
                <Body />
              </Suspense>
            ) : null}
          </TabPanel>
        )
      })}
    </Tabs>
  )
}
