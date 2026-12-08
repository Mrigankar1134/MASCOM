import { useId } from 'react'
import { cn } from '@/lib/cn'
import { TONE_VAR, type Tone } from './tone'

export interface MeterProps {
  /** 0–1. */
  value: number
  label: string
  valueLabel: string
  /** Optional tick on the track, 0–1 (e.g. a median or limit). */
  marker?: number
  tone?: Tone
  /** Hide the label row and keep only the track (the label is still read out). */
  bare?: boolean
  className?: string
}

/** Thin 6px meter for percentiles and breadth. The track is a lighter step of the fill's own hue. */
export function Meter({ value, label, valueLabel, marker, tone = 'accent', bare = false, className }: MeterProps) {
  const id = useId()
  const v = Math.max(0, Math.min(1, Number.isFinite(value) ? value : 0))
  const color = TONE_VAR[tone]
  return (
    <div className={cn('min-w-0', className)}>
      {bare ? null : (
        <div className="mb-1.5 flex items-baseline justify-between gap-3">
          <span id={id} className="text-small text-fg-2">{label}</span>
          <span className="tnum text-small text-fg-1">{valueLabel}</span>
        </div>
      )}
      <div
        role="meter"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(v * 100)}
        aria-valuetext={valueLabel}
        {...(bare ? { 'aria-label': label } : { 'aria-labelledby': id })}
        className="relative h-1.5 w-full rounded-full"
        style={{ background: `color-mix(in oklab, ${color} 18%, var(--surface-2))` }}
      >
        <div className="h-full rounded-full" style={{ width: `${v * 100}%`, background: color }} />
        {marker !== undefined ? (
          <span
            aria-hidden
            className="absolute top-1/2 h-3 w-0.5 -translate-x-1/2 -translate-y-1/2 rounded-full bg-fg-1"
            style={{ left: `${Math.max(0, Math.min(1, marker)) * 100}%`, boxShadow: '0 0 0 2px var(--surface-1)' }}
          />
        ) : null}
      </div>
    </div>
  )
}
