import { Fragment, useMemo, useState, type KeyboardEvent, type ReactNode } from 'react'
import { cn } from '@/lib/cn'
import { DASH, fmtNum } from '@/lib/format'
import { sortBy } from '@/lib/sort'
import { useIsMd } from '@/lib/useMediaQuery'
import { ArrowDown, ArrowUp, ChevronDown, ChevronsUpDown, ICON } from './icons'
import { EmptyState } from './States'
import { Tooltip } from './Tooltip'

export interface Column<T> {
  id: string
  /** Visible header. */
  header: string
  /** Tooltip explaining the column. */
  headerTitle?: string
  /** Used for sorting (and for the default cell). */
  accessor: (row: T) => string | number | boolean | null
  /** Defaults to the formatted accessor. Receives the row's position in the current sort. */
  cell?: (row: T, index: number) => ReactNode
  /** Numeric columns: right + mono. */
  align?: 'left' | 'right' | 'center'
  /** Default true. */
  sortable?: boolean
  /** First click sorts descending (numbers). */
  sortDescFirst?: boolean
  /** CSS width. */
  width?: string
  hideBelow?: 'sm' | 'md' | 'lg' | 'xl'
  /** Sticky on horizontal scroll (first column). */
  sticky?: boolean
}

export interface DataTableProps<T> {
  columns: Column<T>[]
  rows: T[]
  rowKey: (row: T) => string
  /** Screen-reader caption; also names the scroll region. */
  caption: string
  initialSort?: { id: string; dir: 'asc' | 'desc' }
  /** Default true. */
  stickyHeader?: boolean
  /** Makes the body scroll; the header sticks. */
  maxHeight?: string
  /** 36px rows instead of 44px. */
  dense?: boolean
  /** Row becomes focusable; Enter / Space activate. */
  onRowClick?: (row: T) => void
  renderExpanded?: (row: T) => ReactNode
  /** Below 768px renders a card list instead of the table. */
  mobileCard?: (row: T) => ReactNode
  /** With `mobileCard`: show a "Sort by" control above the cards (the card list has no header to click). */
  mobileSort?: boolean
  empty?: ReactNode
  footer?: ReactNode
  /** 2px left accent bar. */
  rowTone?: (row: T) => 'accent' | undefined
  /** Dim a row (e.g. not eligible). */
  rowMuted?: (row: T) => boolean
  className?: string
}

const HIDE: Record<NonNullable<Column<unknown>['hideBelow']>, string> = {
  sm: 'max-sm:hidden',
  md: 'max-md:hidden',
  lg: 'max-lg:hidden',
  xl: 'max-xl:hidden',
}
const ALIGN = { left: 'text-left', right: 'text-right', center: 'text-center' } as const
const JUSTIFY = { left: 'justify-start', right: 'justify-end', center: 'justify-center' } as const

/** A DOM id for the mobile sort control, derived from the caption (unique per table on a page). */
function sortControlId(caption: string): string {
  return `sort-${caption.toLowerCase().replace(/[^a-z0-9]+/g, '-').slice(0, 48)}`
}

function defaultCell(v: string | number | boolean | null): ReactNode {
  if (v === null || v === '') return <span className="text-fg-3">{DASH}</span>
  if (typeof v === 'number') return fmtNum(v, Number.isInteger(v) ? 0 : 2)
  if (typeof v === 'boolean') return v ? 'Yes' : 'No'
  return v
}

/**
 * Semantic sortable table. Header cells are buttons with aria-sort; nulls always sort last;
 * the sort is stable; the scroll container is a focusable labelled region.
 */
export function DataTable<T>({
  columns, rows, rowKey, caption, initialSort, stickyHeader = true, maxHeight, dense = false,
  onRowClick, renderExpanded, mobileCard, mobileSort = false, empty, footer, rowTone, rowMuted, className,
}: DataTableProps<T>) {
  const [chosen, setSort] = useState<{ id: string; dir: 'asc' | 'desc' } | null>(initialSort ?? null)
  const [expanded, setExpanded] = useState<Set<string>>(() => new Set())
  const isMd = useIsMd()

  // A sort on a column that is no longer shown would order the rows by something no header explains:
  // when the column set changes under it, fall back to the initial sort (or to the given order).
  const has = (id: string | undefined) => id !== undefined && columns.some((c) => c.id === id)
  const sort = chosen && has(chosen.id) ? chosen : initialSort && has(initialSort.id) ? initialSort : null

  const sorted = useMemo(() => {
    if (!sort) return rows
    const col = columns.find((c) => c.id === sort.id)
    return col ? sortBy(rows, col.accessor, sort.dir) : rows
  }, [rows, columns, sort])

  const onSort = (c: Column<T>) => {
    setSort(
      sort && sort.id === c.id
        ? { id: c.id, dir: sort.dir === 'asc' ? 'desc' : 'asc' }
        : { id: c.id, dir: c.sortDescFirst ? 'desc' : 'asc' },
    )
  }
  const toggleExpanded = (key: string) =>
    setExpanded((prev) => {
      const next = new Set(prev)
      if (next.has(key)) next.delete(key)
      else next.add(key)
      return next
    })
  const onRowKey = (e: KeyboardEvent<HTMLElement>, row: T) => {
    if (e.target !== e.currentTarget) return
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault()
      onRowClick?.(row)
    }
  }

  const emptyNode = empty ?? <EmptyState title="Nothing to show" />
  const footerNode = footer ? (
    <div className="border-t border-line-subtle px-4 py-2.5 text-small text-fg-3">{footer}</div>
  ) : null

  // ---- Mobile card list
  if (mobileCard && !isMd) {
    const sortable = columns.filter((c) => c.sortable !== false)
    const sortId = sortControlId(caption)
    return (
      <div className={cn('min-w-0', className)}>
        {mobileSort && sortable.length > 0 && sorted.length > 1 ? (
          <div className="flex items-center gap-2 border-b border-line-subtle px-4 py-2.5">
            <label htmlFor={sortId} className="shrink-0 text-small text-fg-2">Sort by</label>
            <select
              id={sortId}
              value={sort?.id ?? ''}
              onChange={(e) => {
                const c = sortable.find((x) => x.id === e.target.value)
                setSort(c ? { id: c.id, dir: c.sortDescFirst ? 'desc' : 'asc' } : null)
              }}
              className="h-10 min-w-0 flex-1 rounded-sm border border-line bg-surface-1 px-2.5 text-[16px] text-fg-1"
            >
              {sort ? null : <option value="">Default order</option>}
              {sortable.map((c) => (
                <option key={c.id} value={c.id}>{c.header}</option>
              ))}
            </select>
            <button
              type="button"
              disabled={!sort}
              onClick={() => sort && setSort({ id: sort.id, dir: sort.dir === 'asc' ? 'desc' : 'asc' })}
              aria-label={sort?.dir === 'asc' ? 'Ascending. Switch to descending' : 'Descending. Switch to ascending'}
              className="inline-flex size-10 shrink-0 items-center justify-center rounded-sm border border-line text-fg-2 transition-colors duration-[120ms] ease-standard hover:text-fg-1 disabled:text-fg-disabled"
            >
              {sort?.dir === 'asc' ? <ArrowUp {...ICON} /> : <ArrowDown {...ICON} />}
            </button>
          </div>
        ) : null}
        {sorted.length === 0 ? (
          emptyNode
        ) : (
          <ul aria-label={caption} className="divide-y divide-line-subtle">
            {sorted.map((row) => {
              const key = rowKey(row)
              const tone = rowTone?.(row)
              const inner = mobileCard(row)
              return (
                <li key={key} className={cn('relative', tone === 'accent' && 'shadow-[inset_2px_0_0_var(--accent)]')}>
                  {onRowClick ? (
                    <button
                      type="button"
                      onClick={() => onRowClick(row)}
                      className="block w-full px-4 py-3 text-left transition-colors duration-[120ms] ease-standard active:bg-surface-2"
                    >
                      {inner}
                    </button>
                  ) : (
                    <div className="px-4 py-3">{inner}</div>
                  )}
                </li>
              )
            })}
          </ul>
        )}
        {footerNode}
      </div>
    )
  }

  // The height is a minimum: a two-line cell (ticker + sector) keeps 2px of air in a dense row.
  const cellPad = dense ? 'px-3 py-0.5 h-9' : 'px-3 py-0.5 h-11'
  const span = columns.length + (renderExpanded ? 1 : 0)

  return (
    <div className={cn('min-w-0', className)}>
      <div
        role="region"
        aria-label={caption}
        tabIndex={0}
        className="relative overflow-auto overscroll-x-contain rounded-[inherit] focus-visible:outline-offset-[-2px]"
        style={maxHeight ? { maxHeight } : undefined}
      >
        <table className="w-full min-w-max text-[13px] leading-5 text-fg-1 sm:min-w-full">
          <caption className="sr-only">{caption}</caption>
          <thead>
            <tr>
              {columns.map((c, ci) => {
                const sortable = c.sortable !== false
                const active = sort?.id === c.id
                const align = c.align ?? 'left'
                const label = (
                  <span className={cn(c.headerTitle && 'underline decoration-line-strong decoration-dotted underline-offset-[5px]')}>
                    {c.header}
                  </span>
                )
                const SortIcon = !active ? ChevronsUpDown : sort?.dir === 'asc' ? ArrowUp : ArrowDown
                const content = sortable ? (
                  <button
                    type="button"
                    onClick={() => onSort(c)}
                    className={cn(
                      'tap group/sort -mx-1.5 inline-flex h-7 items-center gap-1 rounded-xs px-1.5 transition-colors duration-[120ms] ease-standard hover:text-fg-1',
                      align === 'right' && 'flex-row-reverse',
                      active && 'text-fg-1',
                    )}
                  >
                    {label}
                    <SortIcon
                      {...ICON}
                      size={12}
                      className={cn('shrink-0', active ? 'text-accent-fg' : 'text-fg-disabled group-hover/sort:text-fg-3')}
                    />
                  </button>
                ) : (
                  label
                )
                return (
                  <th
                    key={c.id}
                    scope="col"
                    aria-sort={sortable ? (active ? (sort?.dir === 'asc' ? 'ascending' : 'descending') : 'none') : undefined}
                    style={c.width ? { width: c.width, minWidth: c.width } : undefined}
                    className={cn(
                      'h-9 whitespace-nowrap border-b border-line bg-surface-2 px-3 text-[12px] font-medium tracking-[0.01em] text-fg-2',
                      ALIGN[align],
                      ci === 0 && 'pl-4',
                      ci === columns.length - 1 && !renderExpanded && 'pr-4',
                      stickyHeader && 'sticky top-0 z-[2]',
                      c.sticky && 'left-0 z-[3]',
                      c.sticky && !stickyHeader && 'sticky',
                      c.hideBelow && HIDE[c.hideBelow],
                    )}
                  >
                    {c.headerTitle ? (
                      <Tooltip content={c.headerTitle}>
                        <span className={cn('inline-flex', JUSTIFY[align])}>{content}</span>
                      </Tooltip>
                    ) : (
                      content
                    )}
                  </th>
                )
              })}
              {renderExpanded ? (
                <th scope="col" className={cn('h-9 w-10 border-b border-line bg-surface-2 pr-2', stickyHeader && 'sticky top-0 z-[2]')}>
                  <span className="sr-only">Details</span>
                </th>
              ) : null}
            </tr>
          </thead>
          <tbody>
            {sorted.length === 0 ? (
              <tr>
                <td colSpan={span}>{emptyNode}</td>
              </tr>
            ) : (
              sorted.map((row, ri) => {
                const key = rowKey(row)
                const tone = rowTone?.(row)
                const muted = rowMuted?.(row) ?? false
                const open = expanded.has(key)
                const last = ri === sorted.length - 1
                return (
                  <Fragment key={key}>
                    <tr
                      {...(onRowClick
                        ? { tabIndex: 0, onClick: () => onRowClick(row), onKeyDown: (e: KeyboardEvent<HTMLElement>) => onRowKey(e, row) }
                        : {})}
                      className={cn(
                        'group/row transition-colors duration-[120ms] ease-standard hover:bg-surface-2',
                        onRowClick && 'cursor-pointer focus-visible:outline-offset-[-2px]',
                        muted && 'text-fg-2',
                      )}
                    >
                      {columns.map((c, ci) => {
                        const align = c.align ?? 'left'
                        return (
                          <td
                            key={c.id}
                            className={cn(
                              cellPad,
                              'whitespace-nowrap',
                              !(last && !open) && 'border-b border-line-subtle',
                              ALIGN[align],
                              align === 'right' && 'text-mono',
                              ci === 0 && 'pl-4',
                              ci === columns.length - 1 && !renderExpanded && 'pr-4',
                              ci === 0 && tone === 'accent' && 'shadow-[inset_2px_0_0_var(--accent)]',
                              c.sticky && 'sticky left-0 z-[1] bg-surface-1 transition-colors duration-[120ms] ease-standard group-hover/row:bg-surface-2',
                              c.hideBelow && HIDE[c.hideBelow],
                            )}
                          >
                            {c.cell ? c.cell(row, ri) : defaultCell(c.accessor(row))}
                          </td>
                        )
                      })}
                      {renderExpanded ? (
                        <td className={cn('w-10 pr-2 text-right', !(last && !open) && 'border-b border-line-subtle')}>
                          <button
                            type="button"
                            aria-expanded={open}
                            aria-label={open ? 'Hide details' : 'Show details'}
                            onClick={(e) => {
                              e.stopPropagation()
                              toggleExpanded(key)
                            }}
                            className="tap inline-flex size-7 items-center justify-center rounded-xs text-fg-3 transition-colors duration-[120ms] hover:bg-neutral-soft hover:text-fg-1"
                          >
                            <ChevronDown
                              {...ICON}
                              className={cn('transition-transform duration-[180ms] ease-standard', open && 'rotate-180')}
                            />
                          </button>
                        </td>
                      ) : null}
                    </tr>
                    {renderExpanded && open ? (
                      <tr className="bg-surface-2">
                        <td colSpan={span} className={cn('px-4 py-3', !last && 'border-b border-line-subtle')}>
                          {renderExpanded(row)}
                        </td>
                      </tr>
                    ) : null}
                  </Fragment>
                )
              })
            )}
          </tbody>
        </table>
      </div>
      {footerNode}
    </div>
  )
}
