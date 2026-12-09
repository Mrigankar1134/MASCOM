// Fixed vocabularies: strategy palette and order, sector names, event classes, statuses.
// Colour follows the entity, never its rank; these maps are the single place it is assigned.
import {
  Activity, Ban, Check, CircleCheck, CircleMinus, CirclePause, FileChartColumn, FileText, Flag, FlaskConical, Lock,
  OctagonAlert, Radio, ShieldHalf, TrendingDown, TrendingUp, X, type LucideIcon,
} from '@/components/ui/icons'
import type { Tone } from '@/components/ui/tone'
import type { EventClass, OrderAction, PitKey, PlanStatus, SinceKey, StrategyKey } from './types'

// ---- Strategies (fixed legend order everywhere)
export const STRATEGY_ORDER: StrategyKey[] = ['plan', 'momentum30', 'niftybees', 'ew100', 'optimiser', 'old_plan']
export const SINCE_ORDER: SinceKey[] = ['plan', 'momentum_etf', 'niftybees', 'ew100']
export const DEFAULT_VISIBLE: StrategyKey[] = ['plan', 'momentum30', 'niftybees', 'ew100']
/** The four series of the point-in-time view, in legend order. */
export const PIT_ORDER: PitKey[] = ['plan', 'momentum30', 'niftybees', 'ew100']

export interface StrategyMeta { label: string; color: string; emphasis?: boolean }
export const STRATEGY_META: Record<StrategyKey | 'momentum_etf', StrategyMeta> = {
  plan: { label: 'The plan', color: 'var(--s-plan)', emphasis: true },
  momentum30: { label: 'Momentum 30 (replica)', color: 'var(--s-momentum)' },
  momentum_etf: { label: 'Momentum 30 ETF (actual)', color: 'var(--s-momentum)' },
  niftybees: { label: 'NIFTYBEES', color: 'var(--s-nifty)' },
  ew100: { label: 'Equal-weight 100', color: 'var(--s-ew100)' },
  optimiser: { label: 'Optimiser (no tax rules)', color: 'var(--s-optimiser)' },
  old_plan: { label: 'Old plan: top 15', color: 'var(--s-oldplan)' },
}

// ---- Sectors (text only: 11 sectors exceed the hue ceiling, so no colour mapping)
export const SECTOR_LABEL: Record<string, string> = {
  Financials: 'Financials',
  ConsDisc: 'Consumer discretionary',
  Industrials: 'Industrials',
  Materials: 'Materials',
  Tech: 'Technology',
  Health: 'Healthcare',
  Utilities: 'Utilities',
  Staples: 'Consumer staples',
  Energy: 'Energy',
  RealEstate: 'Real estate',
  Comms: 'Communication',
  Other: 'Other',
}
export const sectorLabel = (code: string | null | undefined): string => (code ? SECTOR_LABEL[code] ?? code : 'Other')

// ---- Event classes (News domain; never co-plotted with strategies)
export interface EventClassMeta { label: string; color: string; icon: LucideIcon; tone: Tone; effect: string }
export const EVENT_CLASS_ORDER: EventClass[] = ['HARD_VETO', 'CATALYST_NEG', 'CATALYST_POS', 'EARNINGS', 'MATERIAL']
export const EVENT_CLASS_META: Record<EventClass, EventClassMeta> = {
  HARD_VETO: {
    label: 'Hard veto', color: 'var(--e-veto)', icon: OctagonAlert, tone: 'neg',
    effect: 'No adding for 10 sessions; read the filing. No forced sale.',
  },
  CATALYST_NEG: { label: 'Negative catalyst', color: 'var(--e-neg)', icon: TrendingDown, tone: 'warn', effect: 'Flag only.' },
  CATALYST_POS: { label: 'Positive catalyst', color: 'var(--e-pos)', icon: TrendingUp, tone: 'pos', effect: 'Flag only.' },
  EARNINGS: {
    label: 'Earnings', color: 'var(--e-earnings)', icon: FileChartColumn, tone: 'neutral',
    effect: 'Flag only: rules cannot tell a beat from a miss.',
  },
  MATERIAL: { label: 'Material', color: 'var(--e-material)', icon: FileText, tone: 'neutral', effect: 'Flag only.' },
}

// ---- Orders
export const ACTION_ORDER: OrderAction[] = ['SELL', 'TRIM', 'BUY', 'ADD', 'HOLD']
export const LIMIT_BAND = 0.003
export const MARKET_OPEN = '09:15'
export const MARKET_CLOSE = '15:30'

// ---- Mode: whether the engine's orders are more than paper. Only an explicit "live" reads as live.
export type Mode = 'research' | 'live'
export interface ModeMeta { word: string; short: string; sentence: string; tone: Tone; icon: LucideIcon }
export const MODE_META: Record<Mode, ModeMeta> = {
  research: {
    word: 'Research (paper)', short: 'Research', tone: 'warn', icon: FlaskConical,
    sentence: 'The engine has not passed its gate. Its orders are paper-tracked for research.',
  },
  live: {
    word: 'Live', short: 'Live', tone: 'pos', icon: Radio,
    sentence: 'The engine passed its gate. Its orders are the allocation.',
  },
}
export const modeOf = (mode: string | null | undefined): Mode => (mode === 'live' ? 'live' : 'research')
/** What the money is in while the engine is paper-only (used when the sheet does not name it). */
export const DEFAULT_ALLOCATION = 'NIFTY 200 Momentum 30 index fund or ETF'

// ---- Sheet status: the data and regime state of the sheet. It never says whether to trade.
export interface StatusMeta { word: string; sentence: string; tone: Tone; icon: LucideIcon }
export const STATUS_META: Record<PlanStatus, StatusMeta> = {
  ACTIVE: { word: 'Active', sentence: 'The data and model checks passed and the crash guard is off: the sheet is written at its normal size.', tone: 'pos', icon: CircleCheck },
  'HALF-SIZE': {
    word: 'Half size',
    sentence: 'Crash-risk state is on. The sheet targets half its normal size; the other half waits in NIFTYBEES.',
    tone: 'warn', icon: ShieldHalf,
  },
  PAUSED: { word: 'Paused', sentence: 'The sheet wrote no changes: a data or model check failed.', tone: 'neg', icon: CirclePause },
}

// ---- What is running (research.active_rules[].kind)
export function ruleKindMeta(kind: string): { word: string; tone: Tone } {
  switch (kind.trim().toLowerCase()) {
    case 'allocation': return { word: 'Allocation', tone: 'pos' }
    case 'research': return { word: 'Research', tone: 'warn' }
    case 'gate': return { word: 'Gate', tone: 'accent' }
    case 'tracking': return { word: 'Tracking', tone: 'neutral' }
    default: return { word: kind ? kind.charAt(0).toUpperCase() + kind.slice(1) : 'Rule', tone: 'neutral' }
  }
}

// ---- Research verdicts (rejected is neutral grey: rejecting things is the system working)
export interface BadgeMeta { word: string; tone: Tone; icon: LucideIcon }
export function verdictMeta(status: string): BadgeMeta {
  const s = status.trim().toLowerCase()
  if (s === 'adopted') return { word: 'Adopted', tone: 'pos', icon: Check }
  if (s === 'rejected') return { word: 'Rejected', tone: 'neutral', icon: X }
  if (s.startsWith('flag')) return { word: status.charAt(0).toUpperCase() + status.slice(1), tone: 'warn', icon: Flag }
  return { word: status.charAt(0).toUpperCase() + status.slice(1), tone: 'neutral', icon: CircleMinus }
}

// ---- Horizons
export function horizonMeta(status: string): BadgeMeta {
  switch (status.trim().toLowerCase()) {
    case 'live': return { word: 'Live', tone: 'pos', icon: Radio }
    case 'research': return { word: 'Research (paper)', tone: 'warn', icon: FlaskConical }
    case 'tracking': return { word: 'Tracking', tone: 'accent', icon: Activity }
    case 'avoid only': return { word: 'Avoid only', tone: 'warn', icon: Ban }
    case 'gated': return { word: 'Gated', tone: 'neutral', icon: Lock }
    case 'no calls': return { word: 'No calls', tone: 'neutral', icon: CircleMinus }
    default: return { word: status.charAt(0).toUpperCase() + status.slice(1), tone: 'neutral', icon: CircleMinus }
  }
}

// ---- Freshness thresholds (hours)
export const FRESH_HOURS = 30
export const STALE_HOURS = 78
