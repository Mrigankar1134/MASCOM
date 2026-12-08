import { cn } from '@/lib/cn'
import { useElementSize } from '@/lib/useElementSize'

export interface HBarRow {
  key: string
  label: string
  value: number
  valueLabel: string
  /** Tick on the bar's scale (e.g. the weight beside a risk share). */
  marker?: number
  markerLabel?: string
  /** The marker's value as text; joins the marker's tooltip ("Weight: 7.6%"). */
  markerValueLabel?: string
  emphasis?: boolean
  sub?: string
}

export interface HBarListProps {
  rows: HBarRow[]
  /** Scale maximum; defaults to the largest value, marker or reference line. */
  max?: number
  refLine?: { value: number; label: string }
  ariaLabel: string
  className?: string
}

const STACK_BELOW = 440

/** Ranked horizontal bars in one hue; the emphasis row takes the accent. Rendered as a list. */
export function HBarList({ rows, max, refLine, ariaLabel, className }: HBarListProps) {
  const [ref, { width }] = useElementSize<HTMLDivElement>()
  const stacked = width > 0 && width < STACK_BELOW
  const scaleMax =
    max ?? Math.max(1e-9, ...rows.map((r) => Math.max(r.value, r.marker ?? 0)), refLine?.value ?? 0)
  const pct = (v: number) => `${Math.max(0, Math.min(1, v / scaleMax)) * 100}%`
  const markerLabel = rows.find((r) => r.marker !== undefined && r.markerLabel)?.markerLabel

  const track = (r: HBarRow, h: string) => (
    <div className={cn('relative w-full', h)}>
      <span aria-hidden className="absolute inset-y-0 left-0 w-px bg-chart-axis" />
      {refLine ? <span aria-hidden className="absolute inset-y-0 w-px bg-line-strong" style={{ left: pct(refLine.value) }} /> : null}
      <span
        aria-hidden
        className={cn('absolute left-0 top-1/2 h-2.5 -translate-y-1/2 rounded-r-[4px]', r.emphasis ? 'bg-accent' : 'bg-chart-muted')}
        style={{ width: pct(r.value), minWidth: r.value > 0 ? 2 : 0 }}
      />
      {r.marker !== undefined ? (
        <span
          title={r.markerValueLabel ? `${r.markerLabel ?? 'Marker'}: ${r.markerValueLabel}` : (r.markerLabel ?? 'Marker')}
          className="absolute top-1/2 h-4 w-0.5 -translate-x-1/2 -translate-y-1/2 rounded-full bg-fg-1"
          style={{ left: pct(r.marker), boxShadow: '0 0 0 2px var(--surface-1)' }}
        />
      ) : null}
    </div>
  )

  const refHeader = refLine ? (
    <div className="relative h-5 w-full" aria-hidden>
      <span
        className={cn(
          'absolute bottom-0.5 whitespace-nowrap text-[11.5px] leading-4 text-fg-3',
          refLine.value / scaleMax > 0.7 ? '-translate-x-full pr-1.5' : 'pl-1.5',
        )}
        style={{ left: pct(refLine.value) }}
      >
        {refLine.label}
      </span>
      <span className="absolute inset-y-0 w-px bg-line-strong" style={{ left: pct(refLine.value) }} />
    </div>
  ) : null

  return (
    <div ref={ref} className={cn('min-w-0', className)}>
      {stacked ? (
        <>
          {refHeader}
          <ul aria-label={ariaLabel} className="flex flex-col">
            {rows.map((r) => (
              <li key={r.key} className="py-1.5">
                <div className="flex items-baseline justify-between gap-3">
                  <span title={r.label} className={cn('min-w-0 truncate text-small', r.emphasis ? 'font-medium text-fg-1' : 'text-fg-1')}>
                    {r.label}
                    {r.sub ? <span className="ml-2 text-[12px] text-fg-3">{r.sub}</span> : null}
                  </span>
                  <span className="text-mono shrink-0 text-fg-1">{r.valueLabel}</span>
                </div>
                {track(r, 'mt-1 h-4')}
              </li>
            ))}
          </ul>
        </>
      ) : (
        <ul
          aria-label={ariaLabel}
          className="grid items-center gap-x-4"
          style={{ gridTemplateColumns: 'minmax(0, max-content) minmax(80px, 1fr) max-content' }}
        >
          {refHeader ? (
            <li aria-hidden className="contents">
              <span />
              {refHeader}
              <span />
            </li>
          ) : null}
          {rows.map((r) => (
            <li key={r.key} className="group/bar contents">
              <span className="flex min-w-0 max-w-[15rem] flex-col justify-center py-1.5">
                <span title={r.label} className={cn('truncate text-small', r.emphasis ? 'font-medium text-fg-1' : 'text-fg-1')}>{r.label}</span>
                {r.sub ? <span title={r.sub} className="truncate text-[12px] leading-4 text-fg-3">{r.sub}</span> : null}
              </span>
              {track(r, 'h-full min-h-8')}
              <span className={cn('text-mono whitespace-nowrap text-right', r.emphasis ? 'text-fg-1' : 'text-fg-1')}>{r.valueLabel}</span>
            </li>
          ))}
        </ul>
      )}
      {markerLabel ? (
        <p className="mt-2 flex items-center gap-4 text-[12px] leading-4 text-fg-3">
          <span className="inline-flex items-center gap-1.5">
            <span aria-hidden className="h-2 w-3.5 rounded-r-[3px] bg-chart-muted" /> Bar: value
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span aria-hidden className="h-3.5 w-0.5 rounded-full bg-fg-1" /> Tick: {markerLabel.toLowerCase()}
          </span>
        </p>
      ) : null}
    </div>
  )
}
