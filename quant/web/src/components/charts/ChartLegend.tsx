import { cn } from '@/lib/cn'

export interface LegendItem {
  key: string
  label: string
  /** CSS colour (a token var). */
  color: string
  hidden?: boolean
  emphasis?: boolean
  /** Key shape: a line for lines (default), a rect for bars and areas, a dashed line for thresholds. */
  shape?: 'line' | 'rect' | 'dash'
}

export interface ChartLegendProps {
  items: LegendItem[]
  /** When set, items become toggle chips (aria-pressed). */
  onToggle?: (key: string) => void
  className?: string
}

function Key({ item }: { item: LegendItem }) {
  if (item.shape === 'rect') {
    return (
      <span
        aria-hidden
        className="size-2.5 shrink-0 rounded-[2px]"
        style={item.hidden ? { boxShadow: `inset 0 0 0 1.5px ${item.color}`, opacity: 0.6 } : { background: item.color }}
      />
    )
  }
  if (item.shape === 'dash') {
    return (
      <svg aria-hidden width="16" height="4" className="shrink-0" style={{ opacity: item.hidden ? 0.5 : 1 }}>
        <line x1="0" x2="16" y1="2" y2="2" stroke={item.color} strokeWidth="2" strokeDasharray="5 3" />
      </svg>
    )
  }
  return (
    <span
      aria-hidden
      className={cn('w-3.5 shrink-0 rounded-full', item.emphasis ? 'h-[3px]' : 'h-0.5')}
      style={item.hidden ? { boxShadow: `inset 0 0 0 1px ${item.color}`, opacity: 0.6 } : { background: item.color }}
    />
  )
}

/** Legend row: a key that mirrors the mark, the label in text ink. Colour follows the entity. */
export function ChartLegend({ items, onToggle, className }: ChartLegendProps) {
  if (!onToggle) {
    return (
      <ul className={cn('flex flex-wrap items-center gap-x-4 gap-y-1.5', className)}>
        {items.filter((i) => !i.hidden).map((item) => (
          <li key={item.key} className="flex items-center gap-1.5 text-[12.5px] leading-4">
            <Key item={item} />
            <span className={item.emphasis ? 'font-medium text-fg-1' : 'text-fg-2'}>{item.label}</span>
          </li>
        ))}
      </ul>
    )
  }
  return (
    <div role="group" aria-label="Series shown" className={cn('flex flex-wrap items-center gap-1.5', className)}>
      {items.map((item) => (
        <button
          key={item.key}
          type="button"
          aria-pressed={!item.hidden}
          onClick={() => onToggle(item.key)}
          className={cn(
            'tap inline-flex h-7 items-center gap-1.5 whitespace-nowrap rounded-full border px-2.5 text-[12.5px] font-medium max-lg:h-9 max-lg:px-3',
            'transition-colors duration-[120ms] ease-standard',
            item.hidden
              ? 'border-line-subtle text-fg-3 hover:border-line hover:text-fg-2'
              : 'border-line bg-surface-2 text-fg-1 hover:border-line-strong',
          )}
        >
          <Key item={item} />
          {item.label}
        </button>
      ))}
    </div>
  )
}
