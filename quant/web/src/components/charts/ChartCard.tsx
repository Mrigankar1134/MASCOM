import { useId, useState, type ReactNode } from 'react'
import { cn } from '@/lib/cn'
import { DASH, fmtNum } from '@/lib/format'
import { Badge } from '@/components/ui/Badge'
import { Card } from '@/components/ui/Card'
import { DataTable, type Column } from '@/components/ui/DataTable'
import { ChartLine, ICON, Table } from '@/components/ui/icons'

export type ChartTableRow = Record<string, string | number | null>
export interface ChartTable {
  columns: { key: string; label: string; format?: (v: string | number | null) => string }[]
  rows: ChartTableRow[]
}

export interface ChartCardProps {
  title: string
  subtitle?: string
  actions?: ReactNode
  legend?: ReactNode
  children: ReactNode
  caption?: ReactNode
  source?: string
  /** One sentence that says what the chart shows; it is the plot's accessible name. */
  summary: string
  /** Data-table twin of the chart ("View data"). */
  table?: ChartTable
  /** Minimum height of the plot area (keeps the card steady when swapping to the table). */
  height?: number
  honesty?: 'backtest' | 'survivorship' | 'none'
  className?: string
}

/**
 * The frame every chart sits in: title, plain subtitle, legend, plot (labelled with the summary
 * sentence), caption / source, and a "View data" toggle that swaps the plot for a real table.
 */
export function ChartCard({
  title, subtitle, actions, legend, children, caption, source, summary, table, height, honesty = 'none', className,
}: ChartCardProps) {
  const [showTable, setShowTable] = useState(false)
  const id = useId()
  const plotId = `${id}-plot`

  const columns: Column<ChartTableRow>[] | null = table
    ? table.columns.map((c, i) => {
        const numeric = table.rows.some((r) => typeof r[c.key] === 'number')
        // A column of calendar years is a label, not a quantity: no digit grouping ("2026", not "2,026").
        const years = numeric && table.rows.every((r) => {
          const v = r[c.key]
          return v === null || v === undefined || (typeof v === 'number' && Number.isInteger(v) && v >= 1900 && v <= 2100)
        })
        return {
          id: c.key,
          header: c.label,
          accessor: (r) => r[c.key] ?? null,
          align: numeric ? 'right' : 'left',
          sortDescFirst: numeric,
          sticky: i === 0,
          cell: (r) => {
            const v = r[c.key] ?? null
            if (v === null) return <span className="text-fg-3">{DASH}</span>
            if (c.format) return c.format(v)
            if (typeof v !== 'number') return v
            return years ? String(v) : fmtNum(v, Number.isInteger(v) ? 0 : 2)
          },
        }
      })
    : null

  const heading = (
    <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
      <h3 className="text-h3 text-fg-1">{title}</h3>
      {honesty === 'backtest' ? <Badge tone="neutral" variant="outline">Backtest</Badge> : null}
      {honesty === 'survivorship' ? <Badge tone="neutral" variant="outline">Survivorship-flattered</Badge> : null}
    </div>
  )
  const sub = subtitle ? <p className="mt-0.5 max-w-[80ch] text-small text-fg-3">{subtitle}</p> : null
  const viewData = table ? (
    <button
      type="button"
      aria-expanded={showTable}
      aria-controls={plotId}
      onClick={() => setShowTable((v) => !v)}
      className={cn(
        'tap inline-flex h-7 items-center gap-1.5 whitespace-nowrap rounded-sm border px-2 text-[12.5px] font-medium max-lg:h-9 max-lg:px-3',
        'transition-colors duration-[120ms] ease-standard',
        showTable
          ? 'border-line bg-surface-2 text-fg-1'
          : 'border-line-subtle text-fg-2 hover:border-line hover:text-fg-1',
      )}
    >
      {showTable ? <ChartLine {...ICON} size={14} /> : <Table {...ICON} size={14} />}
      {showTable ? 'View chart' : 'View data'}
    </button>
  ) : null

  return (
    <Card as="figure" padding="none" className={cn('m-0 flex flex-col', className)}>
      {actions ? (
        <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-3 px-4 pt-4 sm:px-5 sm:pt-5">
          <div className="min-w-0 flex-1 basis-64">
            {heading}
            {sub}
          </div>
          <div className="flex max-w-full flex-wrap items-center gap-2">
            {actions}
            {viewData}
          </div>
        </div>
      ) : (
        // With only "View data" beside it the title keeps the button on its row at any width,
        // and the subtitle runs the full width underneath.
        <div className="px-4 pt-4 sm:px-5 sm:pt-5">
          <div className="flex items-start justify-between gap-x-3">
            <div className="min-w-0 flex-1">{heading}</div>
            {viewData ? <div className="-mt-2 shrink-0 lg:-my-1">{viewData}</div> : null}
          </div>
          {sub}
        </div>
      )}
      {legend && !showTable ? <div className="px-4 pt-3 sm:px-5">{legend}</div> : null}
      <div
        id={plotId}
        className={cn('min-w-0 pt-3', height ? 'sm:min-h-[var(--plot-h)]' : undefined)}
        style={height ? ({ '--plot-h': `${height + 12}px` } as React.CSSProperties) : undefined}
      >
        {showTable && table && columns ? (
          <div className="border-y border-line-subtle">
            <DataTable
              columns={columns}
              rows={table.rows}
              rowKey={(r) => String(table.rows.indexOf(r))}
              caption={`${title}: data table`}
              maxHeight="400px"
              dense
            />
          </div>
        ) : (
          <div role="group" aria-roledescription="chart" aria-label={summary} className="px-4 sm:px-5">
            {children}
          </div>
        )}
      </div>
      {caption || source ? (
        <figcaption className="px-4 pb-4 pt-3 text-small text-fg-3 sm:px-5 sm:pb-5">
          {caption}
          {caption && source ? ' ' : null}
          {source ? <span className="text-fg-3">Source: {source}</span> : null}
        </figcaption>
      ) : (
        <div className="pb-4 sm:pb-5" />
      )}
    </Card>
  )
}
