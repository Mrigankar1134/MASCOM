import { useMemo, type ReactNode } from 'react'
import { Bar, BarChart, CartesianGrid, LabelList, Rectangle, ReferenceLine, Tooltip, XAxis, YAxis } from 'recharts'
import { useElementSize } from '@/lib/useElementSize'
import { niceTicks } from '../chartFormat'
import { measureText } from '../layoutLabels'
import { ChartTooltip, type TooltipSeries } from './ChartTooltip'
import { CURSOR_BAND, GRID_PROPS, REF_LABEL, STATIC, X_AXIS_PROPS, Y_AXIS_PROPS, chartMargin } from './rechartsTheme'

export type ColumnRow = Record<string, string | number | null>

export interface ColumnSeries { key: string; label: string; color: string }

export interface ColumnChartProps {
  data: ColumnRow[]
  xKey: string
  /** Bottom → top when stacked. */
  series: ColumnSeries[]
  stacked?: boolean
  yFormat: (v: number) => string
  xFormat?: (x: string) => string
  /** Explicit x ticks (category values), e.g. each January. */
  xTicks?: (string | number)[]
  yDomain?: [number | 'auto', number | 'auto']
  yTicks?: number[]
  /** Fixed width of the y axis in px (default: fit the tick labels). Give charts that share an x axis the same width so their columns line up. */
  yAxisWidth?: number
  refLines?: { y: number; label?: string; tone?: 'neutral' | 'warn' }[]
  /** Direct labels on the last column and on the highest and lowest only (never on every column). */
  labelLastAndExtremes?: boolean
  /** Category drawn at 55% opacity (e.g. a month still in progress). */
  highlightX?: string
  /** A tag for the highlighted column, drawn in the top margin with a leader line down to it. */
  highlightLabel?: string
  tooltipFormat?: (v: number) => string
  tooltipLabelFormat?: (x: string) => string
  /** Extra tooltip content built from the hovered row. */
  tooltipFooter?: (row: ColumnRow) => ReactNode
  height?: number
  /** Hide the x axis (upper rows of small multiples that share one). */
  hideXAxis?: boolean
}

const TICK_FONT = '12px "JetBrains Mono Variable", ui-monospace, monospace'
const TICK_GAP = 14
/** Top margin that holds the highlight tag (20px tag + air), in place of the usual 8px. */
const TAG_ROOM = 30
/** Room the y axis and the right margin take from the plot (an estimate; ticks only need to fit). */
const Y_AXIS_ROOM = 60

const num = (v: unknown): number => (typeof v === 'number' && Number.isFinite(v) ? v : 0)

interface ShapeProps { x?: number; y?: number; width?: number; height?: number; fill?: string; payload?: ColumnRow }

/** Columns ≤ 24px with a 4px rounded data-end; stacked segments are separated by a 2px surface gap. */
export function ColumnChart({
  data, xKey, series, stacked = false, yFormat, xFormat, xTicks, yDomain, yTicks, yAxisWidth, refLines = [],
  labelLastAndExtremes = false, highlightX, highlightLabel, tooltipFormat, tooltipLabelFormat, tooltipFooter,
  height = 280, hideXAxis = false,
}: ColumnChartProps) {
  const [ref, { width }] = useElementSize<HTMLDivElement>()

  const totals = useMemo(
    () => data.map((row) => (stacked ? series.reduce((s, k) => s + num(row[k.key]), 0) : num(row[series[0]?.key ?? '']))),
    [data, series, stacked],
  )

  const labelled = useMemo(() => {
    const set = new Set<number>()
    if (!labelLastAndExtremes || totals.length === 0) return set
    let iMax = 0
    let iMin = 0
    totals.forEach((v, i) => {
      if (v > totals[iMax]) iMax = i
      if (v < totals[iMin]) iMin = i
    })
    set.add(totals.length - 1)
    set.add(iMax)
    set.add(iMin)
    return set
  }, [labelLastAndExtremes, totals])

  const axis = useMemo<{ domain: [number | 'auto', number | 'auto']; ticks: number[] | undefined }>(() => {
    if (yDomain) {
      const pinned = typeof yDomain[0] === 'number' && typeof yDomain[1] === 'number'
      return { domain: yDomain, ticks: yTicks ?? (pinned ? niceTicks(yDomain[0] as number, yDomain[1] as number, 5, true) : undefined) }
    }
    const values = stacked ? totals : data.flatMap((row) => series.map((s) => num(row[s.key])))
    const hi = Math.max(0, ...values)
    const lo = Math.min(0, ...values)
    if (hi === lo) return { domain: [0, 'auto'], ticks: yTicks }
    const t = yTicks ?? niceTicks(lo, hi, 5)
    return { domain: [t[0], t[t.length - 1]], ticks: t }
  }, [yDomain, yTicks, stacked, totals, data, series])

  // Default x ticks: as many as fit, counted back from the last column so the latest one is always
  // labelled and its neighbour is never the one that goes missing.
  const autoTicks = useMemo(() => {
    if (xTicks || hideXAxis || data.length === 0 || width === 0) return undefined
    const text = (row: ColumnRow) => (xFormat ? xFormat(String(row[xKey])) : String(row[xKey]))
    const widest = Math.max(...data.map((row) => measureText(text(row), TICK_FONT)))
    const plot = Math.max(1, width - Y_AXIS_ROOM)
    const step = Math.max(1, Math.ceil(((widest + TICK_GAP) * data.length) / plot))
    const last = data.length - 1
    return data.filter((_, i) => (last - i) % step === 0).map((row) => row[xKey] as string | number)
  }, [xTicks, hideXAxis, data, width, xFormat, xKey])

  const highlightIndex = highlightX !== undefined ? data.findIndex((r) => String(r[xKey]) === highlightX) : -1
  const tagRoom = Boolean(highlightLabel) && highlightIndex >= 0
  const tooltipSeries: TooltipSeries[] = series.map((s) => ({ ...s, shape: 'rect' as const }))
  const valueFormat = tooltipFormat ?? yFormat
  const topKey = series[series.length - 1]?.key

  const shape = (key: string) => (props: unknown) => {
    const p = props as ShapeProps
    const row = p.payload ?? {}
    const x = p.x ?? 0
    let y = p.y ?? 0
    const w = p.width ?? 0
    let h = p.height ?? 0
    if (h === 0 || w <= 0) return <g />
    const negative = num(row[key]) < 0
    // Which segment is the data-end of this column? Only that one is rounded.
    const top = stacked ? [...series].reverse().find((s) => num(row[s.key]) !== 0)?.key : key
    const isTop = top === key
    if (stacked && !isTop && Math.abs(h) > 3) {
      // 2px surface gap towards the segment above.
      y += 2
      h -= 2
    }
    const dim = highlightX !== undefined && String(row[xKey]) === highlightX
    return (
      <Rectangle
        x={x} y={y} width={w} height={h} fill={p.fill} fillOpacity={dim ? 0.55 : 1}
        radius={isTop ? (negative ? [0, 0, 4, 4] : [4, 4, 0, 0]) : 0}
      />
    )
  }

  return (
    <div ref={ref} className="w-full" style={{ height }}>
      {width > 0 && data.length > 0 ? (
        <BarChart width={width} height={height} data={data} margin={{ ...chartMargin(12), top: tagRoom ? TAG_ROOM : 8 }} barCategoryGap="18%">
          <CartesianGrid {...GRID_PROPS} />
          <XAxis
            {...X_AXIS_PROPS}
            dataKey={xKey}
            hide={hideXAxis}
            tickFormatter={(v: string | number) => (xFormat ? xFormat(String(v)) : String(v))}
            ticks={xTicks ?? autoTicks}
            interval={0}
          />
          <YAxis {...Y_AXIS_PROPS} {...(yAxisWidth ? { width: yAxisWidth } : {})} domain={axis.domain} ticks={axis.ticks} tickFormatter={yFormat} tickCount={5} allowDecimals />
          {refLines.map((r, i) => (
            <ReferenceLine
              key={i} y={r.y} stroke={r.tone === 'warn' ? 'var(--warn)' : 'var(--chart-axis)'} strokeWidth={1}
              label={r.label ? { value: r.label, position: 'insideBottomLeft', ...REF_LABEL } : undefined}
            />
          ))}
          <Tooltip
            {...STATIC}
            cursor={CURSOR_BAND}
            offset={14}
            wrapperStyle={{ outline: 'none', zIndex: 20 }}
            content={(props) => (
              <ChartTooltip
                active={props.active}
                payload={props.payload}
                label={props.label}
                series={tooltipSeries}
                keepOrder={stacked}
                formatLabel={(l) => (tooltipLabelFormat ? tooltipLabelFormat(String(l)) : xFormat ? xFormat(String(l)) : String(l))}
                formatValue={valueFormat}
                footer={tooltipFooter ? (d) => tooltipFooter(d as ColumnRow) : undefined}
              />
            )}
          />
          {series.map((s) => (
            <Bar
              key={s.key} dataKey={s.key} name={s.label} fill={s.color} maxBarSize={24}
              stackId={stacked ? 'stack' : undefined} shape={shape(s.key)} {...STATIC}
            >
              {s.key === topKey && (labelLastAndExtremes || (highlightLabel && highlightIndex >= 0)) ? (
                <LabelList
                  dataKey={s.key}
                  content={(props) => {
                    const p = props as { x?: number | string; y?: number | string; width?: number | string; index?: number }
                    const i = p.index ?? -1
                    const isHighlight = i === highlightIndex && Boolean(highlightLabel)
                    if (!isHighlight && !labelled.has(i)) return null
                    const x0 = Number(p.x ?? 0)
                    const w = Number(p.width ?? 0)
                    const y0 = Number(p.y ?? 0)
                    const cx = x0 + w / 2
                    const text = isHighlight ? (highlightLabel as string) : yFormat(totals[i])
                    const tw = measureText(text, '500 11.5px "Inter Variable", system-ui, sans-serif')
                    if (isHighlight) {
                      // An annotation tag: sits on its own small surface so it stays legible over neighbours.
                      // It lives in the top margin (reserved when a tag is set), so it can never cover a neighbour.
                      const bw = tw + 12
                      const bx = Math.min(Math.max(cx - bw / 2, 4), width - bw - 4)
                      const by = 2
                      return (
                        <g>
                          {y0 - 2 > by + 20 ? <path d={`M${cx} ${by + 20}V${y0 - 2}`} stroke="var(--line-strong)" strokeWidth={1} /> : null}
                          <rect x={bx} y={by} width={bw} height={20} rx={4} fill="var(--surface-3)" stroke="var(--line)" />
                          <text x={bx + bw / 2} y={by + 10} textAnchor="middle" dominantBaseline="central" fontSize={11.5} fontWeight={500} fill="var(--fg-1)">
                            {text}
                          </text>
                        </g>
                      )
                    }
                    const tx = Math.min(Math.max(cx, tw / 2 + 2), width - tw / 2 - 2)
                    return (
                      <text
                        x={tx} y={y0 - 7} textAnchor="middle" fontSize={11.5} fontWeight={500} fill="var(--fg-2)"
                        style={{ fontVariantNumeric: 'tabular-nums' }}
                      >
                        {text}
                      </text>
                    )
                  }}
                />
              ) : null}
            </Bar>
          ))}
        </BarChart>
      ) : null}
    </div>
  )
}
