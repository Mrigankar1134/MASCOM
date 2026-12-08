import { useMemo, useState, type PointerEvent } from 'react'
import { cn } from '@/lib/cn'
import { useElementSize } from '@/lib/useElementSize'
import { layoutLabels, measureText } from './layoutLabels'

export interface MiniLineSeries {
  key: string
  values: (number | null)[]
  /** CSS colour (a token var). */
  color: string
  emphasis?: boolean
  /** Name shown in the hover readout. */
  label?: string
  /** Text printed at the line's end when `endLabels` is on (e.g. "₹14.5"). */
  endLabel?: string
}

export interface MiniLineProps {
  series: MiniLineSeries[]
  height?: number
  log?: boolean
  ariaLabel: string
  endLabels?: boolean
  /** Optional x labels (one per point) for the hover readout. */
  labels?: string[]
  /** Value formatter for the hover readout. */
  format?: (v: number) => string
  /** Draw a hairline at this value (e.g. 1 for "start"). */
  baseline?: number
  className?: string
}

const END_FONT = '500 12px "Inter Variable", system-ui, sans-serif'

/** Axis-less SVG teaser line chart (pure SVG: safe for the shell and Overview). */
export function MiniLine({
  series, height = 120, log = false, ariaLabel, endLabels = false, labels, format, baseline, className,
}: MiniLineProps) {
  const [ref, { width }] = useElementSize<HTMLDivElement>()
  const [hover, setHover] = useState<number | null>(null)

  const geo = useMemo(() => {
    const n = Math.max(0, ...series.map((s) => s.values.length))
    const tf = (v: number) => (log ? Math.log(v) : v)
    let lo = Infinity
    let hi = -Infinity
    for (const s of series) {
      for (const v of s.values) {
        if (typeof v !== 'number' || !Number.isFinite(v) || (log && v <= 0)) continue
        const t = tf(v)
        if (t < lo) lo = t
        if (t > hi) hi = t
      }
    }
    if (baseline !== undefined && (!log || baseline > 0)) {
      lo = Math.min(lo, tf(baseline))
      hi = Math.max(hi, tf(baseline))
    }
    if (!Number.isFinite(lo) || !Number.isFinite(hi)) return null
    if (hi === lo) { hi += 1; lo -= 1 }
    const labelW = endLabels ? Math.max(0, ...series.map((s) => (s.endLabel ? measureText(s.endLabel, END_FONT) : 0))) : 0
    const padR = endLabels && labelW > 0 ? Math.ceil(labelW) + 16 : 6
    const padL = 2
    const padT = 10
    const padB = 10
    const innerW = Math.max(1, width - padL - padR)
    const innerH = Math.max(1, height - padT - padB)
    const x = (i: number) => padL + (n <= 1 ? 0 : (i / (n - 1)) * innerW)
    const y = (v: number) => padT + (1 - (tf(v) - lo) / (hi - lo)) * innerH
    return { n, x, y, padL, padR, padT, padB, innerW, innerH }
  }, [series, log, baseline, endLabels, width, height])

  const drawn = useMemo(() => {
    if (!geo || width === 0) return []
    return series.map((s) => {
      let d = ''
      let pen = false
      let lastI = -1
      s.values.forEach((v, i) => {
        if (typeof v !== 'number' || !Number.isFinite(v) || (log && v <= 0)) { pen = false; return }
        d += `${pen ? 'L' : 'M'}${geo.x(i).toFixed(1)} ${geo.y(v).toFixed(1)}`
        pen = true
        lastI = i
      })
      const lastV = lastI >= 0 ? (s.values[lastI] as number) : null
      return { s, d, lastI, lastV }
    })
  }, [geo, series, log, width])

  const ends = useMemo(() => {
    if (!geo || !endLabels) return []
    const items = drawn
      .filter((r) => r.lastV !== null && r.s.endLabel)
      .map((r) => ({ key: r.s.key, y: geo.y(r.lastV as number) }))
    return layoutLabels(items, 15, geo.padT, height - geo.padB)
  }, [drawn, geo, endLabels, height])

  const onMove = (e: PointerEvent<SVGSVGElement>) => {
    if (!geo || geo.n < 2) return
    const rect = e.currentTarget.getBoundingClientRect()
    const px = e.clientX - rect.left
    const i = Math.round(((px - geo.padL) / geo.innerW) * (geo.n - 1))
    setHover(Math.max(0, Math.min(geo.n - 1, i)))
  }

  const ordered = [...drawn].sort((a, b) => Number(a.s.emphasis ?? false) - Number(b.s.emphasis ?? false))
  const hx = hover !== null && geo ? geo.x(hover) : 0
  const readout = hover !== null && (labels || format)
    ? drawn
        .map((r) => ({ r, v: r.s.values[hover] }))
        .filter((o): o is { r: (typeof drawn)[number]; v: number } => typeof o.v === 'number')
        .sort((a, b) => b.v - a.v)
    : []

  return (
    <div ref={ref} className={cn('relative w-full', className)} style={{ height }}>
      {geo && width > 0 ? (
        <svg
          role="img"
          aria-label={ariaLabel}
          width={width}
          height={height}
          className="block touch-pan-y overflow-visible"
          onPointerMove={onMove}
          onPointerLeave={() => setHover(null)}
        >
          {baseline !== undefined ? (
            <line
              x1={geo.padL} x2={width - geo.padR} y1={geo.y(baseline)} y2={geo.y(baseline)}
              stroke="var(--chart-axis)" strokeWidth={1}
            />
          ) : null}
          {hover !== null ? (
            <line x1={hx} x2={hx} y1={geo.padT - 4} y2={height - geo.padB + 4} stroke="var(--chart-cursor)" strokeWidth={1} />
          ) : null}
          {ordered.map(({ s, d }) => (
            <path
              key={s.key}
              d={d}
              fill="none"
              stroke={s.color}
              strokeWidth={s.emphasis ? 2.5 : 1.5}
              strokeLinejoin="round"
              strokeLinecap="round"
            />
          ))}
          {ordered.map(({ s, lastI, lastV }) => {
            const i = hover ?? lastI
            const v = hover !== null ? s.values[hover] : lastV
            if (i < 0 || typeof v !== 'number') return null
            return (
              <circle
                key={s.key}
                cx={geo.x(i)} cy={geo.y(v)} r={s.emphasis ? 4 : 3.5}
                fill={s.color} stroke="var(--surface-1)" strokeWidth={2}
              />
            )
          })}
          {ends.map((e) => {
            const r = drawn.find((x) => x.s.key === e.key)
            if (!r) return null
            const x0 = geo.x(r.lastI)
            const moved = Math.abs(e.labelY - e.y) > 2
            return (
              <g key={e.key}>
                {moved ? (
                  <path
                    d={`M${x0 + 5} ${e.y}L${x0 + 10} ${e.labelY}`}
                    stroke={r.s.color} strokeWidth={1} fill="none" opacity={0.7}
                  />
                ) : null}
                <text
                  x={x0 + 12} y={e.labelY} dominantBaseline="central"
                  fontSize={12} fontWeight={r.s.emphasis ? 600 : 500}
                  fill={r.s.emphasis ? 'var(--fg-1)' : 'var(--fg-2)'}
                  style={{ fontVariantNumeric: 'tabular-nums' }}
                >
                  {r.s.endLabel}
                </text>
              </g>
            )
          })}
        </svg>
      ) : null}
      {hover !== null && readout.length > 0 && geo ? (
        <div
          role="presentation"
          className="pop pointer-events-none absolute top-0 z-10 min-w-[148px] px-2.5 py-2"
          style={hx > width / 2 ? { right: width - hx + 12 } : { left: hx + 12 }}
        >
          {labels?.[hover] ? <p className="mb-1.5 text-caption text-fg-3">{labels[hover]}</p> : null}
          <ul className="flex flex-col gap-1">
            {readout.map(({ r, v }) => (
              <li key={r.s.key} className="flex items-center gap-2 text-[12.5px] leading-4">
                <span aria-hidden className="h-0.5 w-3 shrink-0 rounded-full" style={{ background: r.s.color }} />
                <span className={cn('flex-1 whitespace-nowrap', r.s.emphasis ? 'text-fg-1' : 'text-fg-2')}>{r.s.label ?? r.s.key}</span>
                <span className={cn('text-mono text-[12.5px] text-fg-1', r.s.emphasis && 'font-semibold')}>{format ? format(v) : v}</span>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  )
}
