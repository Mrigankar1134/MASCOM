// Derived rows and small helpers for the rebalance sheet. Everything here is computed from plan.json.
import type { ReactNode } from 'react'
import { sortBy } from '@/lib/sort'
import { sum } from '@/lib/stats'
import { bare, readFlag, type FlagInfo } from '@/lib/ticker'
import { ACTION_ORDER } from '@/data/constants'
import type { Order, Plan } from '@/data/types'

export { readFlag, type FlagInfo }

export interface BlotterRow {
  order: Order
  /** Ticker without the exchange suffix. */
  ticker: string
  drivers: string[]
  /** Share of portfolio risk; null when the stock is not held after the orders. */
  risk: number | null
  /** Share of the account actually held after whole-share rounding. */
  moneyWeight: number
  /** Rupee value of the target weight. */
  targetValue: number
  /** HOLD with nothing held because the target is worth less than one share (G8). */
  belowOneShare: boolean
  flag: FlagInfo | null
}

export function isBelowOneShare(o: Order, nav: number): boolean {
  return o.qty === 0 && o.target_qty === 0 && o.target_weight > 0 && o.target_weight * nav < o.price
}

/** Blotter rows in the order you would place them: sells, trims, buys, adds, holds; then by weight. */
export function buildRows(plan: Plan): BlotterRow[] {
  const rows = plan.orders.map<BlotterRow>((o) => {
    const risk = plan.risk_contribution[o.ticker]
    return {
      order: o,
      ticker: bare(o.ticker),
      drivers: plan.drivers[o.ticker] ?? [],
      risk: typeof risk === 'number' && Number.isFinite(risk) ? risk : null,
      moneyWeight: plan.nav > 0 ? (o.target_qty * o.price) / plan.nav : 0,
      targetValue: o.target_weight * plan.nav,
      belowOneShare: isBelowOneShare(o, plan.nav),
      flag: readFlag(o.flag),
    }
  })
  const byWeight = sortBy(rows, (r) => r.order.target_weight, 'desc')
  return sortBy(byWeight, (r) => actionRank(r.order.action), 'asc')
}

export function actionRank(action: string): number {
  const i = ACTION_ORDER.indexOf(action as Order['action'])
  return i === -1 ? ACTION_ORDER.length : i
}

export interface Totals {
  invested: number
  investedShare: number | null
  cashLeft: number
  buyValue: number
  sellValue: number
  estCost: number
  orders: number
  positions: number
}

export function totalsOf(plan: Plan): Totals {
  const invested = sum(plan.orders.map((o) => o.target_qty * o.price))
  const live = plan.orders.filter((o) => o.qty !== 0)
  return {
    invested,
    investedShare: plan.nav > 0 ? invested / plan.nav : null,
    cashLeft: plan.nav - invested,
    buyValue: sum(live.filter((o) => o.qty > 0).map((o) => o.qty * o.price)),
    sellValue: sum(live.filter((o) => o.qty < 0).map((o) => -o.qty * o.price)),
    estCost: sum(live.map((o) => o.est_cost)),
    orders: live.length,
    positions: plan.orders.filter((o) => o.target_qty > 0).length,
  }
}

/** The pre-formatted value of a guardrail row by its metric name (G12: rendered as-is). */
export function guardrailValue(plan: Plan, metric: string): string | null {
  return plan.guardrails.find((g) => g.metric === metric)?.value ?? null
}

/** Renders the producer's `**bold**` markers as <strong>; everything else is plain text. */
export function renderBold(text: string): ReactNode {
  const parts = text.split('**')
  if (parts.length < 3) return text
  return parts.map((p, i) =>
    i % 2 === 1 && i < parts.length - 1 ? (
      <strong key={i} className="font-semibold text-fg-1">
        {p}
      </strong>
    ) : (
      <span key={i}>{i % 2 === 1 ? `**${p}` : p}</span>
    ),
  )
}

/** A note without its markdown markers (tooltips, CSV). */
export function plainNote(text: string): string {
  return text.replace(/\*\*/g, '')
}

/**
 * The headline of a note's bold warning, e.g. "**tax cliff: a lot with …**" → "Tax cliff".
 * Null when the note carries no bold warning.
 */
export function noteAlert(text: string): string | null {
  const m = /\*\*([^*:]{2,24})[:*]/.exec(text)
  if (!m) return null
  const label = m[1].trim()
  return label ? label.charAt(0).toUpperCase() + label.slice(1) : null
}

// ---- Drivers: "momentum and trend (+)" → { text, up }
const DRIVER_RE = /^(.*?)\s*\(([+\-−])\)\s*$/

/** Short names for the model's feature groups (blotter cells); the full name stays in the tooltip and the sheet. */
const DRIVER_SHORT: Record<string, string> = {
  'momentum and trend': 'Momentum',
  'recent moves (reversal)': 'Reversal',
  'volatility and risk': 'Volatility',
  'liquidity and size': 'Liquidity',
  "today's bar": "Today's bar",
  'market backdrop': 'Market',
}

export interface Driver {
  full: string
  short: string
  /** true raises the score, false lowers it, null when the producer gave no sign. */
  up: boolean | null
}

export function readDriver(d: string): Driver {
  const m = DRIVER_RE.exec(d)
  const full = (m ? m[1] : d).trim()
  return { full, short: DRIVER_SHORT[full.toLowerCase()] ?? full, up: m ? m[2] === '+' : null }
}
