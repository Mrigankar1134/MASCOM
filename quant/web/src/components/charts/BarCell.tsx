import { cn } from '@/lib/cn'
import { DASH } from '@/lib/format'

export interface BarCellProps {
  value: number | null
  /** Value that fills half the track (larger values are clipped). */
  max: number
  format: (v: number) => string
  className?: string
}

/** Diverging mini-bar from a centre zero line plus the signed number (table cells). */
export function BarCell({ value, max, format, className }: BarCellProps) {
  if (value === null || !Number.isFinite(value)) {
    return <span className={cn('text-mono text-fg-3', className)}>{DASH}</span>
  }
  const frac = Math.min(1, Math.abs(value) / (max || 1))
  const pos = value >= 0
  return (
    // A block-level flex row: an inline-flex box takes its baseline from the (empty) bar, which sets the
    // number 2px above the plain numbers in the same table row.
    <span className={cn('flex items-center justify-end gap-2', className)}>
      <span aria-hidden className="relative h-3.5 w-14 shrink-0">
        <span className="absolute inset-y-0 left-[calc(50%-0.5px)] w-px bg-line-strong" />
        <span
          className={cn('absolute top-1/2 h-2 -translate-y-1/2', pos ? 'rounded-r-[3px] bg-pos' : 'rounded-l-[3px] bg-neg')}
          style={pos ? { left: '50%', width: `${frac * 50}%` } : { right: '50%', width: `${frac * 50}%` }}
        />
      </span>
      <span className="text-mono min-w-[6.5ch] text-right text-fg-1">{format(value)}</span>
    </span>
  )
}
