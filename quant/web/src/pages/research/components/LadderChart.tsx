import type { ReactNode } from 'react'
import { cn } from '@/lib/cn'
import { fmtNum, fmtPct, fmtSignedNum, fmtT } from '@/lib/format'
import { useElementSize } from '@/lib/useElementSize'
import type { LadderRow } from '@/data/types'
import { fmtAxisPct, niceTicks } from '@/components/charts'
import { Badge, Tooltip } from '@/components/ui'
import { splitCurrent } from './tidy'

// A local variant of the shared Dumbbell: the same marks (hollow dot = raw, filled dot = size-neutral,
// connector) but laid out as a real table with value columns beside the plot, so each variant's
// t-statistics, IC and size tilt read on the same row. See NOTES.md ("Promote to shared").

export interface LadderGroup { key: string; label: string; rows: LadderRow[] }

export interface LadderChartProps {
  groups: LadderGroup[]
  /** Shared x domain of the dumbbell (fractions). */
  domain: [number, number]
  /** Domain of the size-tilt mini bar. */
  tiltDomain: [number, number]
  currentVariant: string | null
  /** "quarter" or "month": the period one figure covers. */
  per: string
  caption: string
}

const STACK_BELOW = 760
const pct2 = (v: number) => fmtPct(v, { digits: 2 })

const HELP = {
  raw: 'Top fifth minus the average stock, as measured.',
  neutral: 'The same edge after the tilt to smaller stocks is removed.',
  ic: 'Rank correlation between the score and the later return. 0 means no skill.',
  tilt: 'How much the picks lean on company size. Negative: towards smaller stocks. 0: no tilt.',
} as const

function Head({ label, help, align = 'right' }: { label: string; help: string; align?: 'left' | 'right' }) {
  return (
    <Tooltip content={help} focusable className={align === 'right' ? 'justify-end' : undefined}>
      <span className="underline decoration-line-strong decoration-dotted underline-offset-[5px]">{label}</span>
    </Tooltip>
  )
}

function DotLegend() {
  return (
    <span className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[12px] font-normal leading-4 text-fg-2">
      <span className="inline-flex items-center gap-1.5">
        <span aria-hidden className="size-[10px] rounded-full" style={{ boxShadow: 'inset 0 0 0 2px var(--chart-muted)' }} />
        Raw
      </span>
      <span className="inline-flex items-center gap-1.5">
        <span aria-hidden className="size-[10px] rounded-full bg-chart-muted" />
        Size-neutral
      </span>
      <span className="inline-flex items-center gap-1.5">
        <span aria-hidden className="size-[10px] rounded-full bg-accent" />
        Current model
      </span>
    </span>
  )
}

/** Local dumbbell + value table for the model ladder. A table at width, a labelled list when narrow. */
export function LadderChart({ groups, domain, tiltDomain, currentVariant, per, caption }: LadderChartProps) {
  const [ref, { width }] = useElementSize<HTMLDivElement>()
  const stacked = width > 0 && width < STACK_BELOW
  const [lo, hi] = domain
  const pos = (v: number) => `${Math.max(0, Math.min(1, (v - lo) / (hi - lo || 1))) * 100}%`
  const ticks = niceTicks(lo, hi, 4).filter((t) => t >= lo - 1e-12 && t <= hi + 1e-12)

  const [tLo, tHi] = tiltDomain
  const tPos = (v: number) => Math.max(0, Math.min(1, (v - tLo) / (tHi - tLo || 1))) * 100

  const track = (r: LadderRow, current: boolean, h: string) => {
    const color = current ? 'var(--accent)' : 'var(--chart-muted)'
    const left = Math.min(r.top_vs_avg, r.size_neutral)
    const right = Math.max(r.top_vs_avg, r.size_neutral)
    return (
      <div
        className={cn('relative w-full px-[7px]', h)}
        title={`${r.variant}: raw ${pct2(r.top_vs_avg)}, size-neutral ${pct2(r.size_neutral)} a ${per}`}
      >
        <div className="relative h-full w-full">
          {ticks.map((t) => (
            <span
              key={t}
              aria-hidden
              className={cn('absolute inset-y-0 w-px', Math.abs(t) < 1e-12 ? 'bg-chart-axis' : 'bg-chart-grid')}
              style={{ left: pos(t) }}
            />
          ))}
          <span
            aria-hidden
            className="absolute top-1/2 h-0.5 -translate-y-1/2 rounded-full"
            style={{ left: pos(left), width: `calc(${pos(right)} - ${pos(left)})`, background: color, opacity: 0.55 }}
          />
          <span
            aria-hidden
            className="absolute top-1/2 size-[11px] -translate-x-1/2 -translate-y-1/2 rounded-full bg-surface-1"
            style={{ left: pos(r.top_vs_avg), boxShadow: `inset 0 0 0 2px ${color}, 0 0 0 2px var(--surface-1)` }}
          />
          <span
            aria-hidden
            className="absolute top-1/2 size-[11px] -translate-x-1/2 -translate-y-1/2 rounded-full"
            style={{ left: pos(r.size_neutral), background: color, boxShadow: '0 0 0 2px var(--surface-1)' }}
          />
        </div>
      </div>
    )
  }

  const axis = (
    <div aria-hidden className="relative h-6 w-full px-[7px]">
      <div className="relative h-full w-full">
        {ticks.map((t, i) => (
          <span
            key={t}
            className={cn(
              'text-mono absolute top-1.5 whitespace-nowrap text-[11.5px] leading-4 text-fg-3',
              i === 0 ? '' : i === ticks.length - 1 && (t - lo) / (hi - lo || 1) > 0.94 ? '-translate-x-full' : '-translate-x-1/2',
            )}
            style={{ left: pos(t) }}
          >
            {fmtAxisPct(t)}
          </span>
        ))}
      </div>
    </div>
  )

  const tiltBar = (v: number, w: string) => {
    const zero = tPos(0)
    const at = tPos(v)
    const neg = v < 0
    return (
      <span aria-hidden className={cn('relative h-3.5 shrink-0', w)}>
        <span
          className={cn('absolute top-1/2 h-2 -translate-y-1/2 bg-chart-muted', neg ? 'rounded-l-[3px]' : 'rounded-r-[3px]')}
          style={{ left: `${Math.min(zero, at)}%`, width: `${Math.abs(at - zero)}%` }}
        />
        <span className="absolute inset-y-0 w-px bg-line-strong" style={{ left: `${zero}%` }} />
      </span>
    )
  }

  const name = (r: LadderRow, current: boolean): ReactNode => (
    <span className="flex items-center gap-2">
      <span className={cn('font-mono text-[13px] leading-5', current ? 'font-semibold text-accent-fg' : 'font-medium text-fg-1')}>{r.variant}</span>
      {current ? <Badge tone="accent" dot={false} className="h-[18px] px-1.5 text-[11px]">Current</Badge> : null}
    </span>
  )

  if (stacked) {
    return (
      <div ref={ref} className="min-w-0">
        <div className="mb-1"><DotLegend /></div>
        <ul aria-label={caption} className="flex flex-col">
          {groups.map((g) => (
            <li key={g.key}>
              <p className="mt-3 border-b border-line-subtle pb-1.5 text-overline text-fg-3">{g.label}</p>
              <ul>
                {g.rows.map((r) => {
                  const current = r.variant === currentVariant
                  const d = splitCurrent(r.description)
                  return (
                    <li
                      key={r.variant}
                      className={cn('-mx-2 rounded-sm px-2 pb-2 pt-2.5', current && 'bg-accent-soft/50')}
                    >
                      <div className="flex items-baseline justify-between gap-3">
                        {name(r, current)}
                        <span className="text-mono shrink-0 text-fg-1">
                          <span className={cn(current && 'font-semibold')}>{pct2(r.size_neutral)}</span>
                          <span className="ml-1.5 text-[12px] text-fg-3">{fmtT(r.size_neutral_t)}</span>
                        </span>
                      </div>
                      <p className="mt-0.5 text-[12.5px] leading-[18px] text-fg-3">{d.text}</p>
                      {track(r, current, 'h-7')}
                      <p className="flex flex-wrap items-center gap-x-3 gap-y-0.5 font-mono text-[12px] leading-4 text-fg-3">
                        <span>raw {pct2(r.top_vs_avg)}</span>
                        <span className="inline-flex items-center gap-1.5">
                          size tilt {fmtSignedNum(r.size_exposure, 2)}
                          {tiltBar(r.size_exposure, 'w-12')}
                        </span>
                      </p>
                    </li>
                  )
                })}
              </ul>
            </li>
          ))}
          <li aria-hidden>{axis}</li>
        </ul>
      </div>
    )
  }

  const th = 'whitespace-nowrap pb-2 text-[12px] font-medium leading-4 text-fg-3'
  const num = 'whitespace-nowrap py-1.5 pl-5 text-right align-middle'

  return (
    <div ref={ref} className="min-w-0">
      <table className="w-full border-separate border-spacing-0">
        <caption className="sr-only">{caption}</caption>
        <thead>
          <tr>
            <th scope="col" className={cn(th, 'w-px pl-3 text-left')}>Variant</th>
            <th scope="col" className={cn(th, 'pl-5 text-left')}>
              <span className="sr-only">Raw and size-neutral edge on one scale</span>
              <DotLegend />
            </th>
            <th scope="col" className={cn(th, 'w-px pl-5 text-right')}><Head label="Raw" help={HELP.raw} /></th>
            <th scope="col" className={cn(th, 'w-px pl-5 text-right')}><Head label="Size-neutral" help={HELP.neutral} /></th>
            <th scope="col" className={cn(th, 'w-px pl-5 text-right')}><Head label="IC" help={HELP.ic} /></th>
            <th scope="col" className={cn(th, 'w-px pl-5 pr-3 text-right')}><Head label="Size tilt" help={HELP.tilt} /></th>
          </tr>
        </thead>
        {groups.map((g, gi) => (
          <tbody key={g.key}>
            <tr>
              <th
                scope="colgroup"
                colSpan={6}
                className={cn('border-b border-line-subtle pb-1.5 pl-3 text-left text-overline text-fg-3', gi === 0 ? 'pt-1' : 'pt-4')}
              >
                {g.label}
              </th>
            </tr>
            {g.rows.map((r) => {
              const current = r.variant === currentVariant
              const d = splitCurrent(r.description)
              const bg = current ? 'bg-accent-soft/50' : 'group-hover/row:bg-surface-2'
              const cell = cn('transition-colors duration-[120ms] ease-standard', bg)
              return (
                <tr key={r.variant} className="group/row">
                  <th
                    scope="row"
                    className={cn(cell, 'w-px whitespace-nowrap rounded-l-sm py-1.5 pl-3 text-left align-middle font-normal', current && 'shadow-[inset_2px_0_0_var(--accent)]')}
                  >
                    {name(r, current)}
                    <span className="block text-[12.5px] leading-[18px] text-fg-3">{d.text}</span>
                  </th>
                  <td className={cn(cell, 'pl-5 align-middle')}>{track(r, current, 'h-12')}</td>
                  <td className={cn(cell, num)}>
                    <span className="text-mono block text-fg-2">{pct2(r.top_vs_avg)}</span>
                    <span className="block font-mono text-[12px] leading-[18px] text-fg-3">{fmtT(r.top_t)}</span>
                  </td>
                  <td className={cn(cell, num)}>
                    <span className={cn('text-mono block text-fg-1', current && 'font-semibold')}>{pct2(r.size_neutral)}</span>
                    <span className="block font-mono text-[12px] leading-[18px] text-fg-3">{fmtT(r.size_neutral_t)}</span>
                  </td>
                  <td className={cn(cell, num)}>
                    <span className="text-mono block text-fg-1">{fmtNum(r.ic, 3)}</span>
                    <span className="block font-mono text-[12px] leading-[18px] text-fg-3">{fmtT(r.ic_t)}</span>
                  </td>
                  <td className={cn(cell, num, 'rounded-r-sm pr-3')}>
                    <span className="inline-flex items-center justify-end gap-2.5">
                      {tiltBar(r.size_exposure, 'w-[72px]')}
                      <span className="text-mono min-w-[5ch] text-right text-fg-1">{fmtSignedNum(r.size_exposure, 2)}</span>
                    </span>
                  </td>
                </tr>
              )
            })}
          </tbody>
        ))}
        <tfoot aria-hidden>
          <tr>
            <td />
            <td className="pl-5">{axis}</td>
            <td colSpan={4} />
          </tr>
        </tfoot>
      </table>
    </div>
  )
}
