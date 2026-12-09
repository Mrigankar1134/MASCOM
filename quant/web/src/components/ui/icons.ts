// Every icon the app uses, re-exported once so names are verified in one place (lucide-react 1.x).
export {
  LayoutDashboard, ClipboardList, Table2, ChartLine, FlaskConical, Activity, Newspaper, Server,
  CircleCheck, ShieldHalf, CirclePause, TriangleAlert, OctagonAlert, Flag, Lock, Radio, Ban,
  CircleMinus, CircleDot, Sun, Moon, ArrowUpRight, ArrowUp, ArrowDown, ArrowRight, ChevronsUpDown,
  ChevronDown, ChevronRight, ChevronUp, Info, TrendingUp, TrendingDown, FileText, FileChartColumn,
  Search, X, Check, Menu, Ellipsis, Copy, Download, Table, Clock, Database, ExternalLink, Scale,
  CalendarClock, ShieldCheck, ListFilter, History, RefreshCw, Minus, Wallet, Layers, CircleAlert,
  Hourglass, Hammer, Upload, FileUp, CircleX, Landmark, Gauge,
} from 'lucide-react'
export type { LucideIcon, LucideProps } from 'lucide-react'

/** Shared icon sizing: 16px in text, 18px in navigation, stroke 1.75. */
export const ICON = { size: 16, strokeWidth: 1.75, 'aria-hidden': true } as const
export const ICON_NAV = { size: 18, strokeWidth: 1.75, 'aria-hidden': true } as const
export const ICON_SM = { size: 14, strokeWidth: 1.75, 'aria-hidden': true } as const
