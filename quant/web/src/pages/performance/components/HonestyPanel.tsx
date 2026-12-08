import type { ReactNode } from 'react'
import { fmtDate } from '@/lib/dates'
import { fmtPct, fmtPts } from '@/lib/format'
import type { Performance } from '@/data/types'
import { HONESTY_COPY } from '@/components/domain'
import { Callout } from '@/components/ui'
import { summaryOf } from '../lib'

function Point({ label, figure, children }: { label: string; figure: ReactNode; children: ReactNode }) {
  return (
    <div className="min-w-0 md:px-5 md:first:pl-0 md:last:pr-0">
      <p className="text-overline text-fg-3">{label}</p>
      <p className="mt-1.5 text-h2 text-fg-1">{figure}</p>
      <p className="mt-1.5 max-w-[46ch] text-small text-fg-2">{children}</p>
    </div>
  )
}

/**
 * The honesty layer, before any chart: what flatters these numbers, what the plan failed to beat,
 * and what a backtest is. The figures are read from the file; the copy falls back to the fixed
 * honesty lines if the export carries no notes.
 */
export function HonestyPanel({ perf }: { perf: Performance }) {
  const method = perf.notes[0] ?? HONESTY_COPY.backtest
  const survivorship = perf.notes[1] ?? HONESTY_COPY.survivorship
  // "about 7% a year": quoted from the note, never typed in here.
  const rate = /about\s+(\d+(?:\.\d+)?)\s*%\s+a\s+year/i.exec(survivorship)?.[1]

  const plan = summaryOf(perf, 'plan')
  const m30 = summaryOf(perf, 'momentum30')
  const gap = plan && m30 ? plan.cagr_after_tax - m30.cagr_after_tax : null
  const period = `${fmtDate(perf.period[0])} – ${fmtDate(perf.period[1])}`

  return (
    <Callout tone="warn" title="Read this before the charts" className="py-4 sm:pr-5">
      <div className="mt-3 grid gap-y-5 md:grid-cols-3 md:divide-x md:divide-line-subtle">
        <Point label="Survivorship" figure={rate ? `About ${rate}% a year too good` : 'Flattered by survivorship'}>
          {survivorship}
        </Point>
        {plan && m30 && gap !== null ? (
          <Point
            label="Against an index fund"
            figure={
              gap < 0 ? (
                <>
                  <span className="tnum">{fmtPts(gap)}</span> a year behind Momentum 30
                </>
              ) : (
                <>
                  <span className="tnum">{fmtPts(gap)}</span> a year ahead of Momentum 30
                </>
              )
            }
          >
            {gap < 0 ? 'The plan did not beat a Momentum 30 fund after tax' : 'The plan beat a Momentum 30 fund after tax'} over the full
            period, {period}: <span className="tnum text-fg-1">{fmtPct(plan.cagr_after_tax, { signed: true })}</span> a year against{' '}
            <span className="tnum text-fg-1">{fmtPct(m30.cagr_after_tax, { signed: true })}</span> for the fund replica.
          </Point>
        ) : null}
        <Point label="Backtest" figure="Not a promise">
          {method} No line on this page is a forecast.
        </Point>
      </div>
    </Callout>
  )
}
