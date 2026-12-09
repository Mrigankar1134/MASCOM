import type { ComponentType } from 'react'
import { Activity, ChartLine, ClipboardList, Server, Table2, type LucideIcon } from '@/components/ui/icons'

export interface NavTab { id: string; label: string }

export interface NavItem {
  /** Router path ("/" for the index route). */
  path: string
  label: string
  icon: LucideIcon
  /** The question the page answers (nav tooltips). */
  question: string
  /** Sections of the page that have their own address: `/evidence/research`. The first is the default. */
  tabs?: NavTab[]
  load: () => Promise<{ default: ComponentType }>
}

/** Five destinations. Performance and Research are tabs of Evidence; Intraday and News are tabs of Live signals. */
export const NAV: NavItem[] = [
  {
    path: '/', label: 'Today', icon: ClipboardList,
    question: "Today's sheet: the mode, the checks and the orders",
    load: () => import('@/pages/today'),
  },
  {
    path: '/universe', label: 'Universe', icon: Table2,
    question: 'Where every stock ranks today',
    load: () => import('@/pages/universe'),
  },
  {
    path: '/evidence', label: 'Evidence', icon: ChartLine,
    question: 'The backtest against index funds, and what was tried',
    tabs: [{ id: 'performance', label: 'Performance' }, { id: 'research', label: 'Research' }],
    load: () => import('@/pages/evidence'),
  },
  {
    path: '/signals', label: 'Live signals', icon: Activity,
    question: 'The intraday tracker and material filings',
    tabs: [{ id: 'intraday', label: 'Intraday' }, { id: 'news', label: 'News' }],
    load: () => import('@/pages/signals'),
  },
  {
    path: '/system', label: 'System', icon: Server,
    question: 'Server jobs, data freshness and horizons',
    load: () => import('@/pages/system'),
  },
]

const segments = (pathname: string): string[] => pathname.split('/').filter(Boolean)

/** The destination a path belongs to: "/evidence/research" → Evidence. */
export function navItemFor(pathname: string): NavItem | undefined {
  const first = `/${segments(pathname)[0] ?? ''}`
  return NAV.find((n) => n.path === first)
}

/** The open tab of a tabbed page; the first tab when the path names none (or one that does not exist). */
export function tabFor(item: NavItem, pathname: string): NavTab | undefined {
  if (!item.tabs || item.tabs.length === 0) return undefined
  const id = segments(pathname)[1]
  return item.tabs.find((t) => t.id === id) ?? item.tabs[0]
}

export function tabPath(item: NavItem, tabId: string): string {
  return `${item.path}/${tabId}`
}
