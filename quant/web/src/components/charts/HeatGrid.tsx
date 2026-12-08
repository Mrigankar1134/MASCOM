import type { ReactNode } from 'react'
import { cn } from '@/lib/cn'
import { DASH } from '@/lib/format'

export interface HeatGridProps {
  rowLabels: { key: string; label: ReactNode; text?: string }[]
  colLabels: string[]
  /** values[row][col]; null renders "—". */
  values: (number | null)[][]
  format: (v: number) => string
  /** |value| at which the tint saturates. */
  maxAbs: number
  caption: string
  /** Column label → note; the column gets a "*" and the note as its title. */
  colNotes?: Record<string, string>
  className?: string
}

/** Tint is capped at 45% so primary ink stays ≥ 4.5:1 on every cell; the value is always printed. */
function tint(v: number, maxAbs: number): string {
  const k = Math.min(1, Math.abs(v) / (maxAbs || 1))
  if (k < 0.02) return 'var(--surface-2)'
  return `color-mix(in oklab, ${v > 0 ? 'var(--pos)' : 'var(--neg)'} ${(k * 45).toFixed(1)}%, var(--surface-2))`
}

/** Signed-value heat table: a real <table> with tinted cells and a sticky first column. */
export function HeatGrid({ rowLabels, colLabels, values, format, maxAbs, caption, colNotes, className }: HeatGridProps) {
  return (
    <div role="region" aria-label={caption} tabIndex={0} className={cn('relative overflow-x-auto overscroll-x-contain', className)}>
      <table className="w-full min-w-max" style={{ borderSpacing: 2 }}>
        <caption className="sr-only">{caption}</caption>
        <thead>
          <tr>
            <th scope="col" className="sticky left-0 z-[1] bg-surface-1 pr-3 text-left">
              <span className="sr-only">Series</span>
            </th>
            {colLabels.map((c) => {
              const note = colNotes?.[c]
              return (
                <th
                  key={c}
                  scope="col"
                  title={note}
                  className="text-mono h-7 min-w-[52px] px-1 text-center text-[12px] font-medium text-fg-3"
                >
                  {c}
                  {note ? <span aria-hidden className="text-fg-2">*</span> : null}
                  {note ? <span className="sr-only"> ({note})</span> : null}
                </th>
              )
            })}
          </tr>
        </thead>
        <tbody>
          {rowLabels.map((r, ri) => (
            <tr key={r.key}>
              <th scope="row" className="sticky left-0 z-[1] whitespace-nowrap bg-surface-1 pr-3 text-left text-small font-normal text-fg-1">
                {r.label}
              </th>
              {colLabels.map((c, ci) => {
                const v = values[ri]?.[ci]
                if (v === null || v === undefined || !Number.isFinite(v)) {
                  return (
                    <td key={c} className="text-mono h-8 rounded-xs bg-surface-2 px-1 text-center text-[12px] text-fg-3">
                      {DASH}
                    </td>
                  )
                }
                return (
                  <td
                    key={c}
                    title={`${r.text ?? (typeof r.label === 'string' ? r.label : r.key)} · ${c}: ${format(v)}`}
                    className="text-mono h-8 rounded-xs px-1 text-center text-[12px] text-fg-1 transition-shadow duration-[120ms] hover:shadow-[inset_0_0_0_1px_var(--line-strong)]"
                    style={{ background: tint(v, maxAbs) }}
                  >
                    {format(v)}
                  </td>
                )
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
