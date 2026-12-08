import { cn } from '@/lib/cn'
import { useElementSize } from '@/lib/useElementSize'

export interface DumbbellRow {
  key: string
  label: string
  sub?: string
  a: number
  b: number
  emphasis?: boolean
}

export interface DumbbellProps {
  rows: DumbbellRow[]
  /** Name of the hollow dot. */
  aLabel: string
  /** Name of the filled dot. */
  bLabel: string
  format: (v: number) => string
  domain: [number, number]
  zeroLine?: boolean
  ariaLabel: string
  className?: string
}

const STACK_BELOW = 520

/** Two values per row on one shared scale: hollow dot = a, filled dot = b, joined by a connector. */
export function Dumbbell({ rows, aLabel, bLabel, format, domain, zeroLine = false, ariaLabel, className }: DumbbellProps) {
  const [ref, { width }] = useElementSize<HTMLDivElement>()
  const stacked = width > 0 && width < STACK_BELOW
  const [lo, hi] = domain
  const pos = (v: number) => `${Math.max(0, Math.min(1, (v - lo) / (hi - lo || 1))) * 100}%`
  const ticks = [lo, lo + (hi - lo) / 2, hi]

  const track = (r: DumbbellRow) => {
    const color = r.emphasis ? 'var(--accent)' : 'var(--chart-muted)'
    const left = Math.min(r.a, r.b)
    const right = Math.max(r.a, r.b)
    return (
      <div className="relative h-8 w-full px-[7px]">
        <div className="relative h-full w-full">
          <span aria-hidden className="absolute inset-x-0 top-1/2 h-px -translate-y-1/2 bg-chart-grid" />
          {zeroLine && lo <= 0 && hi >= 0 ? (
            <span aria-hidden className="absolute inset-y-0 w-px bg-chart-axis" style={{ left: pos(0) }} />
          ) : null}
          <span
            aria-hidden
            className="absolute top-1/2 h-0.5 -translate-y-1/2 rounded-full"
            style={{ left: pos(left), width: `calc(${pos(right)} - ${pos(left)})`, background: color, opacity: 0.55 }}
          />
          <span
            aria-hidden
            className="absolute top-1/2 size-[11px] -translate-x-1/2 -translate-y-1/2 rounded-full bg-surface-1"
            style={{ left: pos(r.a), boxShadow: `inset 0 0 0 2px ${color}, 0 0 0 2px var(--surface-1)` }}
          />
          <span
            aria-hidden
            className="absolute top-1/2 size-[11px] -translate-x-1/2 -translate-y-1/2 rounded-full"
            style={{ left: pos(r.b), background: color, boxShadow: '0 0 0 2px var(--surface-1)' }}
          />
        </div>
      </div>
    )
  }

  const axis = (
    <div aria-hidden className="relative h-5 w-full px-[7px]">
      <div className="relative h-full w-full">
        {ticks.map((t, i) => (
          <span
            key={i}
            className={cn(
              'text-mono absolute top-1 whitespace-nowrap text-[11.5px] leading-4 text-fg-3',
              i === 0 ? '' : i === ticks.length - 1 ? '-translate-x-full' : '-translate-x-1/2',
            )}
            style={{ left: pos(t) }}
          >
            {format(t)}
          </span>
        ))}
      </div>
    </div>
  )

  const legend = (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[12.5px] leading-4 text-fg-2">
      <span className="inline-flex items-center gap-1.5">
        <span aria-hidden className="size-[10px] rounded-full" style={{ boxShadow: 'inset 0 0 0 2px var(--chart-muted)' }} />
        {aLabel}
      </span>
      <span className="inline-flex items-center gap-1.5">
        <span aria-hidden className="size-[10px] rounded-full bg-chart-muted" />
        {bLabel}
      </span>
    </div>
  )

  const rowLabel = (r: DumbbellRow) => `${r.label}: ${aLabel} ${format(r.a)}, ${bLabel} ${format(r.b)}`

  return (
    <div ref={ref} className={cn('min-w-0', className)}>
      <div className="mb-2">{legend}</div>
      {stacked ? (
        <ul aria-label={ariaLabel} className="flex flex-col">
          {rows.map((r) => (
            <li key={r.key} aria-label={rowLabel(r)} className="py-1">
              <div className="flex items-baseline justify-between gap-3">
                <span className="min-w-0 truncate text-small text-fg-1">
                  <span className={cn('font-mono text-[13px]', r.emphasis && 'font-semibold text-accent-fg')}>{r.label}</span>
                  {r.sub ? <span className="ml-2 text-[12px] text-fg-3">{r.sub}</span> : null}
                </span>
                <span className="text-mono shrink-0 text-fg-1">{format(r.b)}</span>
              </div>
              {track(r)}
            </li>
          ))}
          <li aria-hidden>{axis}</li>
        </ul>
      ) : (
        <ul
          aria-label={ariaLabel}
          className="grid items-center gap-x-4"
          style={{ gridTemplateColumns: 'minmax(0, max-content) minmax(120px, 1fr) max-content max-content' }}
        >
          <li aria-hidden className="contents text-[12px] leading-4 text-fg-3">
            <span />
            <span />
            <span className="pb-1 text-right">{aLabel}</span>
            <span className="pb-1 text-right">{bLabel}</span>
          </li>
          {rows.map((r) => (
            <li key={r.key} aria-label={rowLabel(r)} className="contents">
              <span className="flex min-w-0 max-w-[18rem] items-baseline gap-2 py-1">
                <span className={cn('font-mono text-[13px] leading-5', r.emphasis ? 'font-semibold text-accent-fg' : 'text-fg-1')}>{r.label}</span>
                {r.sub ? <span className="truncate text-[12.5px] leading-5 text-fg-3">{r.sub}</span> : null}
              </span>
              {track(r)}
              <span className="text-mono text-right text-fg-3">{format(r.a)}</span>
              <span className={cn('text-mono text-right text-fg-1', r.emphasis && 'font-semibold')}>{format(r.b)}</span>
            </li>
          ))}
          <li aria-hidden className="contents">
            <span />
            {axis}
            <span />
            <span />
          </li>
        </ul>
      )}
    </div>
  )
}
