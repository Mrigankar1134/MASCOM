import type { ReactNode } from 'react'
import { cn } from '@/lib/cn'

export interface TooltipSeries {
  key: string
  label: string
  color: string
  emphasis?: boolean
  shape?: 'line' | 'rect' | 'dash'
}

interface PayloadItem { dataKey?: unknown; value?: unknown; payload?: unknown }

export interface ChartTooltipProps {
  /** Injected by Recharts. */
  active?: boolean
  payload?: readonly PayloadItem[]
  label?: string | number
  /** Series metadata: labels, colours and which one is the plan. */
  series: TooltipSeries[]
  formatLabel?: (label: string | number) => string
  formatValue: (v: number, key: string) => string
  /** Keep the series order instead of sorting by value (stacked columns). */
  keepOrder?: boolean
  /** Extra line(s) under the rows, built from the hovered datum. */
  footer?: (datum: Record<string, unknown>) => ReactNode
}

/** Shared tooltip: header, then one row per visible series (line key, label, value). Values lead. */
export function ChartTooltip({ active, payload, label, series, formatLabel, formatValue, keepOrder = false, footer }: ChartTooltipProps) {
  if (!active || !payload || payload.length === 0) return null
  const seen = new Set<string>()
  const rows: { meta: TooltipSeries; value: number }[] = []
  for (const p of payload) {
    const key = typeof p.dataKey === 'string' ? p.dataKey : null
    if (!key || seen.has(key) || typeof p.value !== 'number' || !Number.isFinite(p.value)) continue
    const meta = series.find((s) => s.key === key)
    if (!meta) continue
    seen.add(key)
    rows.push({ meta, value: p.value })
  }
  if (rows.length === 0) return null
  if (keepOrder) rows.sort((a, b) => series.indexOf(b.meta) - series.indexOf(a.meta))
  else rows.sort((a, b) => Number(b.meta.emphasis ?? false) - Number(a.meta.emphasis ?? false) || b.value - a.value)
  const datum = payload[0]?.payload as Record<string, unknown> | undefined
  const extra = footer && datum ? footer(datum) : null

  return (
    <div className="pop min-w-[168px] max-w-[320px] px-3 py-2.5">
      {label !== undefined ? (
        <p className="mb-2 text-caption text-fg-3">{formatLabel ? formatLabel(label) : String(label)}</p>
      ) : null}
      <ul className="flex flex-col gap-1.5">
        {rows.map(({ meta, value }) => (
          <li key={meta.key} className="flex items-center gap-2 text-[12.5px] leading-4">
            {meta.shape === 'rect' ? (
              <span aria-hidden className="size-2 shrink-0 rounded-[2px]" style={{ background: meta.color }} />
            ) : (
              <span
                aria-hidden
                className={cn('w-3 shrink-0 rounded-full', meta.emphasis ? 'h-[3px]' : 'h-0.5')}
                style={{ background: meta.color }}
              />
            )}
            <span className={cn('flex-1 whitespace-nowrap pr-3', meta.emphasis ? 'font-medium text-fg-1' : 'text-fg-2')}>{meta.label}</span>
            <span className={cn('text-mono text-[12.5px] text-fg-1', meta.emphasis && 'font-semibold')}>{formatValue(value, meta.key)}</span>
          </li>
        ))}
      </ul>
      {extra ? <div className="mt-2 border-t border-line pt-2 text-[12.5px] leading-[18px] text-fg-2">{extra}</div> : null}
    </div>
  )
}
