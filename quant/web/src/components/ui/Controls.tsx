import { useLayoutEffect, useRef, useState, type ReactNode } from 'react'
import { Tabs as RTabs, ToggleGroup } from 'radix-ui'
import { cn } from '@/lib/cn'
import { ICON, Search, X } from './icons'

// ---------------------------------------------------------------- Tabs
export interface TabItem { id: string; label: string; count?: number }
export interface TabsProps {
  items: TabItem[]
  value: string
  onChange: (id: string) => void
  ariaLabel: string
  className?: string
  /** TabPanel elements. */
  children?: ReactNode
}

/** Radix tabs with an underline that slides to the active tab. */
export function Tabs({ items, value, onChange, ariaLabel, className, children }: TabsProps) {
  const listRef = useRef<HTMLDivElement>(null)
  const [bar, setBar] = useState<{ left: number; width: number } | null>(null)

  useLayoutEffect(() => {
    const list = listRef.current
    if (!list) return
    const measure = () => {
      const el = list.querySelector<HTMLElement>('[data-state="active"]')
      setBar(el ? { left: el.offsetLeft, width: el.offsetWidth } : null)
    }
    measure()
    const ro = new ResizeObserver(measure)
    ro.observe(list)
    return () => ro.disconnect()
  }, [value, items])

  return (
    <RTabs.Root value={value} onValueChange={onChange} className={className}>
      <div className="no-scrollbar overflow-x-auto">
        <RTabs.List
          ref={listRef}
          aria-label={ariaLabel}
          className="relative flex min-w-max gap-5 border-b border-line-subtle"
        >
          {items.map((it) => (
            <RTabs.Trigger
              key={it.id}
              value={it.id}
              className="relative -mb-px flex h-10 items-center gap-1.5 whitespace-nowrap text-[13px] font-medium text-fg-3 transition-colors duration-[120ms] ease-standard hover:text-fg-1 data-[state=active]:text-fg-1"
            >
              {it.label}
              {it.count !== undefined ? (
                <span className="tnum rounded-xs bg-neutral-soft px-1 text-[11px] leading-4 text-fg-2">{it.count}</span>
              ) : null}
            </RTabs.Trigger>
          ))}
          {bar ? (
            <span
              aria-hidden
              className="absolute bottom-[-1px] left-0 h-0.5 rounded-full bg-accent transition-[transform,width] duration-[180ms] ease-standard"
              style={{ width: bar.width, transform: `translateX(${bar.left}px)` }}
            />
          ) : null}
        </RTabs.List>
      </div>
      {children}
    </RTabs.Root>
  )
}

export function TabPanel({ id, className, children }: { id: string; className?: string; children: ReactNode }) {
  return (
    <RTabs.Content value={id} className={cn('pt-4', className)}>
      {children}
    </RTabs.Content>
  )
}

// ---------------------------------------------------------------- Segmented
export interface SegmentedOption<T extends string> { value: T; label: string; icon?: ReactNode }
export interface SegmentedProps<T extends string> {
  options: SegmentedOption<T>[]
  value: T
  onChange: (value: T) => void
  ariaLabel: string
  size?: 'sm' | 'md'
  className?: string
}

/** Single-choice toggle group (Radix): arrow keys move, one option is always selected. */
export function Segmented<T extends string>({ options, value, onChange, ariaLabel, size = 'md', className }: SegmentedProps<T>) {
  return (
    <ToggleGroup.Root
      type="single"
      value={value}
      onValueChange={(v) => {
        if (v) onChange(v as T)
      }}
      aria-label={ariaLabel}
      className={cn('inline-flex max-w-full shrink-0 items-center gap-0.5 rounded-sm border border-line-subtle bg-surface-2 p-0.5', className)}
    >
      {options.map((o) => (
        <ToggleGroup.Item
          key={o.value}
          value={o.value}
          className={cn(
            'tap inline-flex items-center justify-center gap-1.5 whitespace-nowrap rounded-xs font-medium text-fg-2',
            'transition-colors duration-[120ms] ease-standard hover:text-fg-1',
            'data-[state=on]:bg-surface-1 data-[state=on]:text-fg-1 data-[state=on]:shadow-[0_0_0_1px_var(--line)]',
            size === 'sm' ? 'h-6 px-2 text-[12px] max-lg:h-8' : 'h-7 px-2.5 text-[13px] max-lg:h-9 max-lg:px-3',
          )}
        >
          {o.icon}
          {o.label}
        </ToggleGroup.Item>
      ))}
    </ToggleGroup.Root>
  )
}

// ---------------------------------------------------------------- ChipToggleGroup
export interface ChipOption { value: string; label: string; swatch?: string; count?: number }
export interface ChipToggleGroupProps {
  options: ChipOption[]
  values: string[]
  onChange: (values: string[]) => void
  ariaLabel: string
  minSelected?: number
  className?: string
}

/** Multi-select chips (legend toggles, filters). Each chip is a button with aria-pressed. */
export function ChipToggleGroup({ options, values, onChange, ariaLabel, minSelected = 0, className }: ChipToggleGroupProps) {
  const toggle = (v: string) => {
    const on = values.includes(v)
    if (on && values.length <= minSelected) return
    // Keep the option order stable so colours and order never depend on click order.
    const next = on ? values.filter((x) => x !== v) : [...values, v]
    onChange(options.map((o) => o.value).filter((x) => next.includes(x)))
  }
  return (
    <div role="group" aria-label={ariaLabel} className={cn('flex flex-wrap gap-1.5', className)}>
      {options.map((o) => {
        const on = values.includes(o.value)
        const locked = on && values.length <= minSelected
        return (
          <button
            key={o.value}
            type="button"
            aria-pressed={on}
            aria-disabled={locked || undefined}
            title={locked ? 'At least one must stay selected' : undefined}
            onClick={() => toggle(o.value)}
            className={cn(
              'tap inline-flex h-7 items-center gap-1.5 whitespace-nowrap rounded-full border px-2.5 text-[12.5px] font-medium max-lg:h-9 max-lg:px-3',
              'transition-colors duration-[120ms] ease-standard',
              on
                ? 'border-line bg-surface-2 text-fg-1 hover:border-line-strong'
                : 'border-line-subtle bg-transparent text-fg-3 hover:border-line hover:text-fg-2',
            )}
          >
            {o.swatch ? (
              <span
                aria-hidden
                className="h-[3px] w-3 shrink-0 rounded-full"
                style={on ? { background: o.swatch } : { boxShadow: `inset 0 0 0 1px ${o.swatch}`, opacity: 0.7 }}
              />
            ) : null}
            {o.label}
            {o.count !== undefined ? <span className={cn('tnum text-[11.5px]', on ? 'text-fg-2' : 'text-fg-3')}>{o.count}</span> : null}
          </button>
        )
      })}
    </div>
  )
}

// ---------------------------------------------------------------- SearchInput
export interface SearchInputProps {
  value: string
  onChange: (value: string) => void
  placeholder?: string
  ariaLabel: string
  className?: string
}

export function SearchInput({ value, onChange, placeholder, ariaLabel, className }: SearchInputProps) {
  const ref = useRef<HTMLInputElement>(null)
  return (
    <div className={cn('relative inline-flex w-full items-center sm:w-56', className)}>
      <Search {...ICON} className="pointer-events-none absolute left-2.5 text-fg-3" />
      <input
        ref={ref}
        type="search"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        aria-label={ariaLabel}
        autoComplete="off"
        spellCheck={false}
        className={cn(
          'h-9 w-full rounded-sm border border-line bg-surface-1 pl-8 pr-8 text-[13px] text-fg-1 placeholder:text-fg-3 max-lg:h-10 max-md:text-[16px]',
          'transition-colors duration-[120ms] ease-standard hover:border-line-strong',
          'focus-visible:border-accent focus-visible:outline-offset-0',
          '[&::-webkit-search-cancel-button]:hidden',
        )}
      />
      {value ? (
        <button
          type="button"
          aria-label="Clear search"
          onClick={() => {
            onChange('')
            ref.current?.focus()
          }}
          className="tap absolute right-1 inline-flex size-7 items-center justify-center rounded-xs text-fg-3 hover:text-fg-1"
        >
          <X {...ICON} size={14} />
        </button>
      ) : null}
    </div>
  )
}
