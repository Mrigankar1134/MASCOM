import { cn } from '@/lib/cn'
import { DASH, fmtINR, fmtNum, fmtPct, fmtPts, fmtSignedNum } from '@/lib/format'

type Maybe = number | null | undefined
const isBad = (v: Maybe): v is null | undefined => v === null || v === undefined || !Number.isFinite(v)

/** ₹5,00,000 / ₹5.00 L / ₹1.25 Cr. */
export function Money({ value, compact, digits = 0, className }: { value: Maybe; compact?: boolean; digits?: 0 | 2; className?: string }) {
  return <span className={cn('tnum whitespace-nowrap', className)}>{fmtINR(value, { compact, digits })}</span>
}

/** A fraction as a percentage; optionally signed and coloured by direction. */
export function Percent({ value, digits = 1, signed = false, colored = false, className }: {
  value: Maybe; digits?: number; signed?: boolean; colored?: boolean; className?: string
}) {
  const tone = !colored || isBad(value) || Number((value * 100).toFixed(digits)) === 0 ? '' : value > 0 ? 'text-pos' : 'text-neg'
  return <span className={cn('tnum whitespace-nowrap', tone, className)}>{fmtPct(value, { digits, signed })}</span>
}

/** A plain number in mono, tabular figures. */
export function Num({ value, digits = 2, suffix, signed = false, className }: {
  value: Maybe; digits?: number; suffix?: string; signed?: boolean; className?: string
}) {
  const text = signed ? fmtSignedNum(value, digits) : fmtNum(value, digits)
  return (
    <span className={cn('text-mono whitespace-nowrap', className)}>
      {text}
      {suffix && text !== DASH ? suffix : ''}
    </span>
  )
}

export interface DeltaProps {
  value: Maybe
  format?: 'pct' | 'pts' | 'num'
  digits?: number
  /** Keep the sign and arrow but drop the pos/neg colour (when up is not "good"). */
  neutral?: boolean
  className?: string
}

/** Sign + arrow glyph + direction colour. "—" for null. */
export function Delta({ value, format = 'pct', digits, neutral = false, className }: DeltaProps) {
  if (isBad(value)) return <span className={cn('tnum text-fg-3', className)}>{DASH}</span>
  const d = digits ?? (format === 'num' ? 2 : 1)
  const scaled = format === 'num' ? value : value * 100
  const zero = Number(Math.abs(scaled).toFixed(d)) === 0
  const text = format === 'pct' ? fmtPct(value, { digits: d, signed: true }) : format === 'pts' ? fmtPts(value, d) : fmtSignedNum(value, d)
  const tone = neutral || zero ? 'text-fg-2' : value > 0 ? 'text-pos' : 'text-neg'
  return (
    <span className={cn('tnum inline-flex items-baseline gap-1 whitespace-nowrap', tone, className)}>
      {zero ? null : (
        <svg aria-hidden width="8" height="8" viewBox="0 0 8 8" className="shrink-0 self-center">
          {value > 0 ? <path d="M4 1 7.5 7h-7z" fill="currentColor" /> : <path d="M4 7 .5 1h7z" fill="currentColor" />}
        </svg>
      )}
      {text}
    </span>
  )
}
