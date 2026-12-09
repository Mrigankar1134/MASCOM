// Derived rows and small helpers for the rebalance sheet. Everything here is computed from plan.json.
import type { ReactNode } from 'react'
import { fmtNum, fmtPct } from '@/lib/format'
import { sortBy } from '@/lib/sort'
import { sum } from '@/lib/stats'
import { tidy } from '@/lib/text'
import { bare, readFlag, type FlagInfo } from '@/lib/ticker'
import { ACTION_ORDER } from '@/data/constants'
import type { Order, OrderTiming, Plan } from '@/data/types'
import type { Tone } from '@/components/ui/tone'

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
  /** When to place it, as a short tag; null when the sheet gives no advice (old sheets, HOLD lines). */
  timing: TimingTag | null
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
      timing: o.qty === 0 ? null : timingTag(o.timing),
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

// ---- Timing: order.timing.advice → a short tag for the blotter (the full sentence stays in the tooltip and the sheet)
export interface TimingTag {
  /** A few words: "At the open", "Wait for the afternoon". */
  tag: string
  /** The producer's sentence, tidied. */
  full: string
  /** True when the intraday tracker revised the default. */
  tracker: boolean
  /** "10:16" when the advice carries a time. */
  time: string | null
}

const TIMING_RULES: [RegExp, string][] = [
  [/^place at the open/i, 'At the open'],
  [/wait for the afternoon/i, 'Wait for the afternoon'],
  [/gap[- ]?up.*capped|capped.*gap[- ]?up/i, 'Gap-up: limit capped'],
]
const TAG_MAX = 28

function sentenceCase(s: string): string {
  const t = s.trim()
  return t ? t.charAt(0).toUpperCase() + t.slice(1) : t
}

/** The short tag for a piece of timing advice. Unknown wording falls back to its first clause. */
export function timingTag(timing: OrderTiming | null | undefined): TimingTag | null {
  const advice = timing?.advice?.trim()
  if (!timing || !advice) return null
  const known = TIMING_RULES.find(([re]) => re.test(advice))
  let tag = known?.[1]
  if (!tag) {
    const clause = sentenceCase(advice.split(/[:;,(]/)[0])
    tag = clause.length > TAG_MAX ? `${clause.slice(0, TAG_MAX - 1).trimEnd()}…` : clause
  }
  const time = timing.at ? /(\d{1,2}:\d{2})/.exec(timing.at)?.[1] ?? null : null
  return { tag, full: sentenceCase(tidy(advice)), tracker: /tracker/i.test(String(timing.source ?? '')), time }
}

// ---- Data checks behind the sheet (the crash-risk state is the regime's, not a data check)
export interface SheetCheck {
  label: string
  /** Today's reading, in the sheet's own words. */
  text: string
  tone: Tone
  /** What a failure does. */
  effect: string
  /** Stocks named by the check (bare tickers, optionally with a note). */
  names: { ticker: string; note?: string }[]
}

export function buildChecks(plan: Plan): SheetCheck[] {
  const c = plan.checks
  const k = plan.coefficients
  const bands = Object.entries(c.bands)
  const surv = c.surveillance ? Object.entries(c.surveillance) : []
  return [
    {
      label: 'Closes',
      text: c.missing.length === 0 ? 'All eligible stocks have a close.' : `${c.missing.length} eligible ${c.missing.length === 1 ? 'stock has' : 'stocks have'} no close.`,
      tone: c.missing.length === 0 ? 'pos' : 'warn',
      effect: 'Too many pause the sheet',
      names: c.missing.map((t) => ({ ticker: bare(t) })),
    },
    {
      label: 'NSE cross-check',
      text: c.nse_checked
        ? `Yahoo against the NSE bhavcopy: largest difference ${fmtPct(c.max_diff, { digits: 2 })}; ${c.mismatch.length} excluded.`
        : 'NSE bhavcopy not available yet (cross-check not done).',
      tone: c.nse_checked && c.mismatch.length === 0 ? 'pos' : 'warn',
      effect: 'Too many pause the sheet',
      names: c.mismatch.map((t) => ({ ticker: bare(t) })),
    },
    {
      label: 'Surveillance',
      text: c.surveillance === null ? 'ASM/GSM lists not reachable.' : `${surv.length} under ASM/GSM.`,
      tone: c.surveillance === null ? 'warn' : 'pos',
      effect: 'Listed stocks are left out',
      names: surv.map(([t, v]) => ({ ticker: bare(t), note: v })),
    },
    {
      label: 'Price bands',
      text: `${bands.length} on a 2% or 5% price band.`,
      tone: 'pos',
      effect: 'Banded stocks are left out',
      names: bands.map(([t, v]) => ({ ticker: bare(t), note: `${fmtNum(v, 0)}% band` })),
    },
    {
      label: 'Model stability',
      text:
        k.flips === null
          ? 'First run: nothing to compare yet.'
          : `${fmtPct(k.flips, { digits: 0 })} of the main coefficients changed sign since the last run; size ratio ${fmtNum(k.norm_ratio, 2)}.`,
      tone: k.flips === null ? 'neutral' : k.alert ? 'neg' : 'pos',
      effect: 'A sharp move pauses the sheet',
      names: [],
    },
  ]
}

/** "5/5 pass" and the worst tone among the rows (a "not yet" row does not count against the sheet). */
export function tally(rows: { tone: Tone }[]): { pass: number; total: number; tone: Tone } {
  const pass = rows.filter((r) => r.tone === 'pos').length
  const tone: Tone = rows.some((r) => r.tone === 'neg') ? 'neg' : rows.some((r) => r.tone === 'warn') ? 'warn' : rows.length > 0 ? 'pos' : 'neutral'
  return { pass, total: rows.length, tone }
}
