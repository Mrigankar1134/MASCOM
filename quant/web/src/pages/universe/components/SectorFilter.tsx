import { cn } from '@/lib/cn'
import { sectorLabel } from '@/data/constants'
import { Popover as RP } from 'radix-ui'
import { Button } from '@/components/ui'
import { Check, ChevronDown, ICON, ICON_SM, ListFilter } from '@/components/ui/icons'

export interface SectorFilterProps {
  sectors: { sector: string; count: number }[]
  values: string[]
  onChange: (values: string[]) => void
}

/** Sector checklist in a popover. Nothing ticked means every sector. */
export function SectorFilter({ sectors, values, onChange }: SectorFilterProps) {
  const toggle = (code: string) => {
    const next = values.includes(code) ? values.filter((v) => v !== code) : [...values, code]
    // Keep the list's own order so the chip summary never depends on click order.
    onChange(sectors.map((s) => s.sector).filter((s) => next.includes(s)))
  }
  const label =
    values.length === 0 ? 'Sector' : values.length === 1 ? sectorLabel(values[0]) : `${values.length} sectors`
  return (
    <RP.Root>
      <RP.Trigger asChild>
        <Button
          variant="soft"
          size="sm"
          className={cn('h-9 gap-2 max-lg:h-10', values.length > 0 && 'border-line-strong text-fg-1')}
          icon={<ListFilter {...ICON} className={values.length > 0 ? 'text-accent-fg' : 'text-fg-3'} />}
          iconRight={<ChevronDown {...ICON_SM} className="text-fg-3" />}
          aria-label={values.length === 0 ? 'Filter by sector' : `Filter by sector: ${values.map(sectorLabel).join(', ')}`}
        >
          {label}
        </Button>
      </RP.Trigger>
      <RP.Portal>
        <RP.Content
          align="start"
          sideOffset={6}
          collisionPadding={12}
          aria-label="Sector"
          className="qm-pop pop z-50 w-[272px] max-w-[calc(100vw-24px)] p-2"
        >
          {/* Local twin of the shared Popover: its title is fg-3 on surface-3 (4.4:1 in the dark theme). See NOTES.md. */}
          <p className="mb-1.5 px-1.5 pt-1 text-overline text-fg-2">Sector</p>
          <ul className="flex flex-col">
            {sectors.map((s) => {
              const on = values.includes(s.sector)
              return (
                <li key={s.sector}>
                  <label className="flex h-8 cursor-pointer items-center gap-2.5 rounded-xs px-1.5 text-[13px] text-fg-1 transition-colors duration-[120ms] ease-standard hover:bg-neutral-soft max-lg:h-10">
                    <input type="checkbox" checked={on} onChange={() => toggle(s.sector)} className="peer sr-only" />
                    <span
                      aria-hidden
                      className={cn(
                        'flex size-4 shrink-0 items-center justify-center rounded-[4px] border transition-colors duration-[120ms] ease-standard',
                        'peer-focus-visible:outline peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-accent',
                        on ? 'border-transparent bg-accent-solid text-on-accent' : 'border-line-strong bg-surface-1',
                      )}
                    >
                      {on ? <Check size={12} strokeWidth={2.75} /> : null}
                    </span>
                    <span className="min-w-0 flex-1 truncate">{sectorLabel(s.sector)}</span>
                    <span className="tnum text-[12px] text-fg-2">{s.count}</span>
                  </label>
                </li>
              )
            })}
          </ul>
          <div className="mt-1.5 flex items-center justify-between border-t border-line-subtle px-1.5 pt-2">
            <span className="text-[12px] text-fg-2">{values.length === 0 ? 'All sectors shown' : `${values.length} selected`}</span>
            <button
              type="button"
              disabled={values.length === 0}
              onClick={() => onChange([])}
              className="rounded-xs text-[12.5px] font-medium text-accent-fg hover:underline disabled:text-fg-disabled disabled:no-underline"
            >
              Clear
            </button>
          </div>
        </RP.Content>
      </RP.Portal>
    </RP.Root>
  )
}
