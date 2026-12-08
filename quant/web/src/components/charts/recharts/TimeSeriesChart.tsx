import { useMemo } from 'react'
import {
  Area, Bar, CartesianGrid, ComposedChart, Line, ReferenceArea, ReferenceDot, ReferenceLine, Tooltip, XAxis, YAxis,
  usePlotArea, useXAxisScale, useYAxisScale,
} from 'recharts'
import { fmtDateLong, tToIso } from '@/lib/dates'
import { useElementSize } from '@/lib/useElementSize'
import { fmtAxisDate, logTicks, niceTicks, timeTicks } from '../chartFormat'
import { layoutLabels, measureText } from '../layoutLabels'
import { ChartTooltip, type TooltipSeries } from './ChartTooltip'
import {
  CURSOR_LINE, END_LABEL_MIN_MARGIN, GRID_PROPS, REF_LABEL, STATIC, X_AXIS_PROPS, Y_AXIS_PROPS, chartMargin,
} from './rechartsTheme'

export type TimeRow = { t: number; [key: string]: number | null }

export interface TimeSeriesSeries {
  key: string
  label: string
  /** CSS colour (a token var): follows the entity, never its rank. */
  color: string
  /** 2.5px, drawn last (on top), bold in the tooltip. */
  emphasis?: boolean
  /** Dashed stroke: thresholds and projections only. */
  dashed?: boolean
  /** Add a 10% wash between the line and zero. */
  area?: boolean
}

export interface TimeSeriesChartProps {
  /** t = epoch ms (see lib/series toRows). */
  data: TimeRow[]
  series: TimeSeriesSeries[]
  yScale?: 'linear' | 'log'
  yDomain?: [number | 'auto', number | 'auto']
  yTicks?: number[]
  yFormat: (v: number) => string
  xFormat?: (t: number) => string
  /** Tooltip values; the series key comes second, so one chart can format its series differently. */
  tooltipFormat?: (v: number, key: string) => string
  tooltipLabelFormat?: (t: number) => string
  /**
   * Horizontal (y) or vertical (x) hairlines. Labels sit at the right end by default (where growth lines
   * have left). `labelMinWidth` drops the label (never the line) when the chart is narrower than that many
   * pixels, for labels that would land on the data in a small plot.
   */
  refLines?: {
    y?: number; x?: number; label?: string; tone?: 'neutral' | 'warn'; labelPosition?: 'left' | 'right'; labelMinWidth?: number
  }[]
  refAreas?: { x1: number; x2: number; label?: string }[]
  /** Annotated dots (e.g. the deepest drawdown). */
  points?: { t: number; y: number; label: string; color?: string; position?: 'top' | 'bottom' | 'left' | 'right' }[]
  /** Name + value at each line's end, de-collided with leader lines. Off automatically on narrow plots. */
  endLabels?: boolean
  endLabelFormat?: (v: number, key: string) => string
  /** Default 360 (260 on narrow plots). */
  height?: number
  /** Thin columns from zero behind the lines (e.g. a daily value under its rolling average). */
  bars?: { key: string; color: string; label?: string }
}

const NARROW = 600
const LABEL_FONT = '500 12px "Inter Variable", system-ui, sans-serif'
const VALUE_FONT = '600 12px "Inter Variable", system-ui, sans-serif'

interface EndLabel { key: string; name: string; value: string; color: string; emphasis: boolean; t: number; v: number }

/** Rendered inside the chart: reads the live scales, so labels track the real plot geometry. */
function EndLabels({ labels }: { labels: EndLabel[] }) {
  const plot = usePlotArea()
  const xScale = useXAxisScale()
  const yScale = useYAxisScale()
  if (!plot || !xScale || !yScale) return null
  const placed = labels
    .map((l) => ({ l, x: xScale(l.t), y: yScale(l.v) }))
    .filter((p): p is { l: EndLabel; x: number; y: number } => typeof p.x === 'number' && typeof p.y === 'number')
  const laid = layoutLabels(placed.map((p) => ({ key: p.l.key, y: p.y })), 16, plot.y + 6, plot.y + plot.height - 4)
  return (
    <g aria-hidden>
      {laid.map((pos) => {
        const p = placed.find((q) => q.l.key === pos.key)
        if (!p) return null
        const tx = plot.x + plot.width + 14
        const moved = Math.abs(pos.labelY - p.y) > 2
        return (
          <g key={pos.key}>
            {moved ? (
              <path d={`M${p.x + 6} ${p.y}L${tx - 3} ${pos.labelY}`} stroke={p.l.color} strokeWidth={1} fill="none" opacity={0.75} />
            ) : null}
            <circle cx={p.x} cy={p.y} r={p.l.emphasis ? 4.5 : 4} fill={p.l.color} stroke="var(--surface-1)" strokeWidth={2} />
            <text x={tx} y={pos.labelY} dominantBaseline="central" fontSize={12}>
              <tspan fill={p.l.emphasis ? 'var(--fg-1)' : 'var(--fg-2)'} fontWeight={p.l.emphasis ? 600 : 500}>{p.l.name}</tspan>
              <tspan dx={6} fill="var(--fg-1)" fontWeight={600} style={{ fontVariantNumeric: 'tabular-nums' }}>{p.l.value}</tspan>
            </text>
          </g>
        )
      })}
    </g>
  )
}

/**
 * Multi-series time chart: 1.5px lines (emphasis 2.5px, drawn last), no dots, nulls break the line,
 * hairline y grid, crosshair + shared tooltip, optional log scale, reference lines / areas, end labels.
 */
export function TimeSeriesChart({
  data, series, yScale = 'linear', yDomain, yTicks, yFormat, xFormat, tooltipFormat, tooltipLabelFormat,
  refLines = [], refAreas = [], points = [], endLabels = false, endLabelFormat, height, bars,
}: TimeSeriesChartProps) {
  const [ref, { width }] = useElementSize<HTMLDivElement>()
  const narrow = width > 0 && width < NARROW
  const h = height ?? (narrow ? 260 : 360)
  const showEnd = endLabels && !narrow

  const ordered = useMemo(
    () => [...series].sort((a, b) => Number(a.emphasis ?? false) - Number(b.emphasis ?? false)),
    [series],
  )

  const stats = useMemo(() => {
    let lo = Infinity
    let hi = -Infinity
    const ends: EndLabel[] = []
    for (const s of series) {
      let last: { t: number; v: number } | null = null
      for (const row of data) {
        const v = row[s.key]
        if (typeof v !== 'number' || !Number.isFinite(v)) continue
        if (yScale === 'log' && v <= 0) continue
        if (v < lo) lo = v
        if (v > hi) hi = v
        last = { t: row.t, v }
      }
      if (last) {
        ends.push({
          key: s.key, name: s.label, value: (endLabelFormat ?? tooltipFormat ?? yFormat)(last.v, s.key),
          color: s.color, emphasis: s.emphasis ?? false, t: last.t, v: last.v,
        })
      }
    }
    if (bars) {
      for (const row of data) {
        const v = row[bars.key]
        if (typeof v !== 'number' || !Number.isFinite(v)) continue
        if (v < lo) lo = v
        if (v > hi) hi = v
      }
    }
    for (const r of refLines) {
      if (typeof r.y === 'number' && (yScale !== 'log' || r.y > 0)) {
        lo = Math.min(lo, r.y)
        hi = Math.max(hi, r.y)
      }
    }
    return { lo, hi, ends }
  }, [data, series, bars, yScale, refLines, endLabelFormat, tooltipFormat, yFormat])

  const t0 = data.length ? data[0].t : 0
  const t1 = data.length ? data[data.length - 1].t : 0
  const span = t1 - t0

  const rightMargin = useMemo(() => {
    if (!showEnd) return 12
    const widest = Math.max(
      0,
      ...stats.ends.map((e) => measureText(e.name, e.emphasis ? VALUE_FONT : LABEL_FONT) + 6 + measureText(e.value, VALUE_FONT)),
    )
    return Math.min(Math.max(END_LABEL_MIN_MARGIN, Math.ceil(widest) + 22), Math.floor(width * 0.4))
  }, [showEnd, stats.ends, width])

  const { domain, ticksY } = useMemo<{ domain: [number | 'auto', number | 'auto']; ticksY: number[] | undefined }>(() => {
    const finite = Number.isFinite(stats.lo) && Number.isFinite(stats.hi)
    if (yScale === 'log') {
      const d: [number | 'auto', number | 'auto'] = yDomain ?? (finite ? [stats.lo / 1.06, stats.hi * 1.06] : ['auto', 'auto'])
      const t = yTicks ?? (typeof d[0] === 'number' && typeof d[1] === 'number' ? logTicks(d[0], d[1]) : undefined)
      return { domain: d, ticksY: t }
    }
    if (yDomain) {
      const pinned = typeof yDomain[0] === 'number' && typeof yDomain[1] === 'number'
      return { domain: yDomain, ticksY: yTicks ?? (pinned ? niceTicks(yDomain[0] as number, yDomain[1] as number, 5, true) : undefined) }
    }
    if (!finite) return { domain: ['auto', 'auto'], ticksY: yTicks }
    // Linear, unpinned: clean ticks; the domain runs tick to tick (Recharts still widens it to fit the data).
    const t = yTicks ?? niceTicks(stats.lo, stats.hi, narrow ? 4 : 5)
    return { domain: [t[0], t[t.length - 1]], ticksY: t }
  }, [yDomain, yTicks, yScale, stats.lo, stats.hi, narrow])

  const ticksX = useMemo(
    () => timeTicks(t0, t1, Math.max(2, Math.floor((width - rightMargin - 56) / (narrow ? 64 : 84)))),
    [t0, t1, width, rightMargin, narrow],
  )

  const tooltipSeries: TooltipSeries[] = useMemo(
    () => [
      ...series.map((s) => ({ key: s.key, label: s.label, color: s.color, emphasis: s.emphasis })),
      ...(bars ? [{ key: bars.key, label: bars.label ?? bars.key, color: bars.color, shape: 'rect' as const }] : []),
    ],
    [series, bars],
  )

  const valueFormat = tooltipFormat ?? yFormat

  return (
    <div ref={ref} className="w-full" style={{ height: h }}>
      {width > 0 && data.length > 0 ? (
        <ComposedChart width={width} height={h} data={data} margin={chartMargin(rightMargin)} barCategoryGap={0}>
          <CartesianGrid {...GRID_PROPS} />
          {refAreas.map((a, i) => (
            <ReferenceArea
              key={`a${i}`} x1={a.x1} x2={a.x2} fill="var(--neutral-soft)" fillOpacity={1} strokeOpacity={0} ifOverflow="hidden"
              label={a.label ? { value: a.label, position: 'insideTop', ...REF_LABEL } : undefined}
            />
          ))}
          <XAxis
            {...X_AXIS_PROPS}
            dataKey="t" type="number" scale="time" domain={['dataMin', 'dataMax']}
            ticks={ticksX} tickFormatter={(t: number) => (xFormat ? xFormat(t) : fmtAxisDate(t, span))}
            interval={0} minTickGap={8}
          />
          <YAxis
            {...Y_AXIS_PROPS}
            scale={yScale} domain={domain} ticks={ticksY} tickFormatter={yFormat}
            allowDataOverflow={yScale === 'log'} tickCount={5}
          />
          {refLines.map((r, i) => (
            <ReferenceLine
              key={`r${i}`}
              {...(typeof r.y === 'number' ? { y: r.y } : { x: r.x })}
              stroke={r.tone === 'warn' ? 'var(--warn)' : 'var(--chart-axis)'}
              strokeWidth={1}
              ifOverflow="hidden"
              label={
                r.label && !(r.labelMinWidth !== undefined && width < r.labelMinWidth)
                  ? {
                      value: r.label,
                      position: typeof r.y === 'number' ? (r.labelPosition === 'left' ? 'insideBottomLeft' : 'insideBottomRight') : r.labelPosition === 'left' ? 'insideTopRight' : 'insideTopLeft',
                      ...REF_LABEL,
                    }
                  : undefined
              }
            />
          ))}
          {bars ? <Bar dataKey={bars.key} fill={bars.color} maxBarSize={3} {...STATIC} /> : null}
          {ordered.filter((s) => s.area).map((s) => (
            <Area
              key={`area-${s.key}`} dataKey={s.key} type="linear" stroke="none" fill={s.color} fillOpacity={0.1}
              connectNulls={false} activeDot={false} tooltipType="none" legendType="none" {...STATIC}
            />
          ))}
          {ordered.map((s) => (
            <Line
              key={s.key} dataKey={s.key} name={s.label} type="linear" stroke={s.color}
              // On a narrow plot a 2.5px line turns a spiky series into a solid block.
              strokeWidth={s.emphasis ? (narrow ? 2 : 2.5) : 1.5} strokeDasharray={s.dashed ? '5 4' : undefined}
              strokeLinejoin="round" strokeLinecap="round" dot={false} connectNulls={false}
              activeDot={{ r: s.emphasis ? 4.5 : 4, fill: s.color, stroke: 'var(--surface-1)', strokeWidth: 2 }}
              // Recharts layers by zIndex, not JSX order: this keeps the emphasised line on top
              // even when other series are toggled on after it mounted.
              zIndex={s.emphasis ? 450 : 400}
              {...STATIC}
            />
          ))}
          {points.map((p, i) => (
            <ReferenceDot
              key={`p${i}`} x={p.t} y={p.y} r={4} fill={p.color ?? 'var(--fg-1)'} stroke="var(--surface-1)" strokeWidth={2}
              ifOverflow="visible"
              // The same surface halo as reference-line labels: legible where lines cross it.
              label={{ value: p.label, position: p.position ?? 'bottom', offset: 10, ...REF_LABEL, fill: 'var(--fg-2)' }}
            />
          ))}
          <Tooltip
            {...STATIC}
            cursor={CURSOR_LINE}
            offset={14}
            wrapperStyle={{ outline: 'none', zIndex: 20 }}
            content={(props) => (
              <ChartTooltip
                active={props.active}
                payload={props.payload}
                label={props.label}
                series={tooltipSeries}
                formatLabel={(l) => (tooltipLabelFormat ? tooltipLabelFormat(Number(l)) : fmtDateLong(tToIso(Number(l))))}
                formatValue={valueFormat}
              />
            )}
          />
          {showEnd ? <EndLabels labels={stats.ends} /> : null}
        </ComposedChart>
      ) : null}
    </div>
  )
}
