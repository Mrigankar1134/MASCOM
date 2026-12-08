import type { ReactNode } from 'react'
import { cn } from '@/lib/cn'
import { fmtOrdinal, fmtPct } from '@/lib/format'
import { bare } from '@/lib/ticker'
import type { Plan } from '@/data/types'
import { StatusPill } from '@/components/domain'
import { Card, CardHeader, type Tone } from '@/components/ui'
import { Check, ICON_SM, TriangleAlert } from '@/components/ui/icons'

interface Gate {
  label: string
  /** Today's reading, in the sheet's own words. */
  text: ReactNode
  tone: Tone
  /** What a failure does. */
  effect: string
  /** Stocks named by the check (bare tickers, optionally with a note). */
  names?: { ticker: string; note?: string }[]
}

const MAX_NAMES = 12

function buildGates(plan: Plan): Gate[] {
  const c = plan.checks
  const k = plan.coefficients
  const r = plan.regime
  const bands = Object.entries(c.bands)
  const surv = c.surveillance ? Object.entries(c.surveillance) : []
  const regimeLine =
    `NIFTY ${fmtPct(r.nifty_vs_200d, { signed: true })} vs its 200-day average; 20-day volatility ${fmtPct(r.vol_20d)} ` +
    `(${fmtOrdinal(r.vol_pctile_3y * 100)} percentile of 3 years); ${fmtPct(r.breadth_50d, { digits: 0 })} of stocks above their 50-day average.`
  return [
    {
      label: 'Closes',
      text: c.missing.length === 0 ? 'All eligible stocks have a close.' : `${c.missing.length} eligible stocks have no close.`,
      tone: c.missing.length === 0 ? 'pos' : 'warn',
      effect: 'Too many pause the plan',
      names: c.missing.map((t) => ({ ticker: bare(t) })),
    },
    {
      label: 'NSE cross-check',
      text: c.nse_checked
        ? `Yahoo vs NSE bhavcopy: max difference ${fmtPct(c.max_diff, { digits: 2 })}; ${c.mismatch.length} excluded.`
        : 'NSE bhavcopy not available yet (cross-check not done).',
      tone: c.nse_checked && c.mismatch.length === 0 ? 'pos' : 'warn',
      effect: 'Too many pause the plan',
      names: c.mismatch.map((t) => ({ ticker: bare(t) })),
    },
    {
      label: 'Model stability',
      text:
        k.flips === null
          ? 'First run: nothing to compare yet.'
          : `${fmtPct(k.flips, { digits: 0 })} of the main coefficients changed sign since the last run; size ratio ${k.norm_ratio === null ? '—' : k.norm_ratio.toFixed(2)}.`,
      tone: k.flips === null ? 'neutral' : k.alert ? 'neg' : 'pos',
      effect: 'A sharp move pauses the plan',
    },
    {
      label: 'Crash-risk state',
      text: (
        <>
          <span className="font-medium text-fg-1">{r.crash_state ? 'On.' : 'Off.'}</span> {regimeLine}
        </>
      ),
      tone: r.crash_state ? 'warn' : 'pos',
      effect: 'On means half size',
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
      names: bands.map(([t, v]) => ({ ticker: bare(t), note: `${v.toFixed(0)}% band` })),
    },
  ]
}

const MARK: Record<Tone, { box: string; word: string }> = {
  pos: { box: 'bg-pos-soft text-pos', word: 'Clear' },
  warn: { box: 'bg-warn-soft text-warn', word: 'Check' },
  neg: { box: 'bg-neg-soft text-neg', word: 'Alert' },
  neutral: { box: 'bg-neutral-soft text-fg-3', word: 'Not yet' },
  accent: { box: 'bg-accent-soft text-accent-fg', word: 'Note' },
}

/** The checks behind the status word: what was looked at, what it read today, and what a failure does. */
export function StatusGate({ plan }: { plan: Plan }) {
  const gates = buildGates(plan)
  const clear = gates.filter((g) => g.tone === 'pos').length
  return (
    <Card>
      <CardHeader
        as="h2"
        title="Status gate"
        description="Run before the sheet is written. Data and model checks can pause the plan; the crash guard can halve it."
        actions={
          <span className="flex items-center gap-3">
            <span className="tnum whitespace-nowrap text-small text-fg-3 max-sm:hidden">{clear} of {gates.length} clear</span>
            <StatusPill status={plan.status} />
          </span>
        }
      />
      <ul className="flex flex-col">
        {gates.map((g) => {
          const m = MARK[g.tone]
          const names = g.names ?? []
          return (
            <li
              key={g.label}
              className="grid grid-cols-[1.25rem_minmax(0,1fr)] gap-x-3 gap-y-1 border-b border-line-subtle py-3 last:border-b-0 last:pb-0 md:grid-cols-[1.25rem_9.5rem_minmax(0,1fr)_auto] md:items-baseline"
            >
              <span className={cn('flex size-5 items-center justify-center self-start rounded-full', m.box)}>
                {g.tone === 'pos' ? (
                  <Check {...ICON_SM} size={12} strokeWidth={2.5} />
                ) : g.tone === 'neutral' ? (
                  <span aria-hidden className="size-1.5 rounded-full bg-current" />
                ) : (
                  <TriangleAlert {...ICON_SM} size={12} />
                )}
                <span className="sr-only">{m.word}:</span>
              </span>
              <span className="text-small font-medium text-fg-1">{g.label}</span>
              <div className="min-w-0 max-md:col-start-2">
                <p className="text-small text-fg-2">{g.text}</p>
                {names.length > 0 ? (
                  <ul className="mt-1.5 flex flex-wrap gap-1.5">
                    {names.slice(0, MAX_NAMES).map((n) => (
                      <li key={n.ticker} className="inline-flex h-5 items-center gap-1.5 rounded-sm bg-neutral-soft px-1.5 text-[12px] leading-4 text-fg-2">
                        <span className="font-mono font-medium text-fg-1">{n.ticker}</span>
                        {n.note ? <span>{n.note}</span> : null}
                      </li>
                    ))}
                    {names.length > MAX_NAMES ? (
                      <li className="inline-flex h-5 items-center text-[12px] text-fg-3">and {names.length - MAX_NAMES} more</li>
                    ) : null}
                  </ul>
                ) : null}
              </div>
              <span className="whitespace-nowrap text-[12.5px] leading-[18px] text-fg-3 max-md:col-start-2">{g.effect}</span>
            </li>
          )
        })}
      </ul>
    </Card>
  )
}
