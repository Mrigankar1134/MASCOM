import { cn } from '@/lib/cn'

export interface SparklineProps {
  values: (number | null)[]
  width?: number
  height?: number
  /** CSS colour; defaults to the de-emphasis hue. */
  color?: string
  /** Draw a hairline at zero. */
  zero?: boolean
  className?: string
}

/** Tiny axis-less trend line; nulls break the line; the last point gets a dot in the accent. */
export function Sparkline({ values, width = 80, height = 24, color = 'var(--chart-muted)', zero = false, className }: SparklineProps) {
  const nums = values.filter((v): v is number => typeof v === 'number' && Number.isFinite(v))
  if (nums.length < 2) return null
  let lo = Math.min(...nums)
  let hi = Math.max(...nums)
  if (zero) { lo = Math.min(lo, 0); hi = Math.max(hi, 0) }
  if (hi === lo) { hi += 1; lo -= 1 }
  const pad = 3
  const x = (i: number) => pad + (i / (values.length - 1)) * (width - pad * 2)
  const y = (v: number) => pad + (1 - (v - lo) / (hi - lo)) * (height - pad * 2)
  let d = ''
  let pen = false
  let lastI = -1
  values.forEach((v, i) => {
    if (typeof v !== 'number' || !Number.isFinite(v)) { pen = false; return }
    d += `${pen ? 'L' : 'M'}${x(i).toFixed(1)} ${y(v).toFixed(1)}`
    pen = true
    lastI = i
  })
  const last = values[lastI] as number
  return (
    <svg aria-hidden width={width} height={height} viewBox={`0 0 ${width} ${height}`} className={cn('overflow-visible', className)}>
      {zero ? <line x1={0} x2={width} y1={y(0)} y2={y(0)} stroke="var(--chart-axis)" strokeWidth={1} /> : null}
      <path d={d} fill="none" stroke={color} strokeWidth={1.5} strokeLinejoin="round" strokeLinecap="round" />
      <circle cx={x(lastI)} cy={y(last)} r={2.5} fill="var(--accent)" stroke="var(--surface-1)" strokeWidth={1.5} />
    </svg>
  )
}
