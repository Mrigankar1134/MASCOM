import type { ComponentType } from 'react'
import {
  Activity, ChartLine, ClipboardList, FlaskConical, LayoutDashboard, Newspaper, Server, Table2, type LucideIcon,
} from '@/components/ui/icons'

export type NavGroup = 'Today' | 'Evidence' | 'System'

export interface NavItem {
  /** Router path ("/" for the index route). */
  path: string
  label: string
  group: NavGroup
  icon: LucideIcon
  /** The question the page answers (nav tooltips, the "More" sheet). */
  question: string
  load: () => Promise<{ default: ComponentType }>
}

export const NAV: NavItem[] = [
  { path: '/', label: 'Overview', group: 'Today', icon: LayoutDashboard, question: 'Is the system healthy? What do I do next?', load: () => import('@/pages/overview') },
  { path: '/plan', label: 'Plan', group: 'Today', icon: ClipboardList, question: 'Exactly what to buy and sell, and why', load: () => import('@/pages/plan') },
  { path: '/universe', label: 'Universe', group: 'Today', icon: Table2, question: 'Where every stock ranks today', load: () => import('@/pages/universe') },
  { path: '/performance', label: 'Performance', group: 'Evidence', icon: ChartLine, question: 'The backtest against index funds, after tax', load: () => import('@/pages/performance') },
  { path: '/research', label: 'Research', group: 'Evidence', icon: FlaskConical, question: 'What was tried, adopted and rejected', load: () => import('@/pages/research') },
  { path: '/intraday', label: 'Intraday', group: 'Evidence', icon: Activity, question: 'Is the intraday signal real? Why it is not traded', load: () => import('@/pages/intraday') },
  { path: '/news', label: 'News', group: 'Evidence', icon: Newspaper, question: 'Material filings and what they do to the plan', load: () => import('@/pages/news') },
  { path: '/system', label: 'System', group: 'System', icon: Server, question: 'Server jobs, data freshness, what is live', load: () => import('@/pages/system') },
]

export const NAV_GROUPS: NavGroup[] = ['Today', 'Evidence', 'System']

/** Bottom tab bar on mobile: four destinations + "More". */
export const MOBILE_TABS = ['/', '/plan', '/performance', '/news']

export function navItemFor(pathname: string): NavItem | undefined {
  const p = pathname.replace(/\/+$/, '') || '/'
  return NAV.find((n) => n.path === p)
}
