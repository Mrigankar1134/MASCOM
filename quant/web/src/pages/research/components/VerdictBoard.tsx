import { useMemo, useState } from 'react'
import { Collapsible } from 'radix-ui'
import { cn } from '@/lib/cn'
import type { Verdict } from '@/data/types'
import { VerdictBadge } from '@/components/domain'
import { Reveal, Section, Segmented } from '@/components/ui'
import { ChevronDown, ICON } from '@/components/ui/icons'
import { tidy } from './tidy'

type Kind = 'adopted' | 'rejected' | 'flags' | 'other'
type Filter = 'all' | 'adopted' | 'rejected' | 'flags'

const AREA_ORDER = ['Model', 'Portfolio', 'Events', 'Intraday']
const AREA_NOTE: Record<string, string> = {
  Model: 'What scores the stocks',
  Portfolio: 'How scores become positions',
  Events: 'Filings and block deals',
  Intraday: 'The same-day tracker',
}
const NONE: Record<Filter, string> = {
  all: 'Nothing tested here yet.',
  adopted: 'Nothing adopted here.',
  rejected: 'Nothing rejected here.',
  flags: 'Nothing kept as a flag here.',
}

function kindOf(status: string): Kind {
  const s = status.trim().toLowerCase()
  if (s === 'adopted') return 'adopted'
  if (s === 'rejected') return 'rejected'
  if (s.startsWith('flag')) return 'flags'
  return 'other'
}

const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`

/** "1 adopted · 5 rejected": only the kinds that occur. */
function tally(items: Verdict[]): string {
  const c = { adopted: 0, rejected: 0, flags: 0, other: 0 }
  for (const v of items) c[kindOf(v.status)] += 1
  return [
    c.adopted ? `${c.adopted} adopted` : null,
    c.rejected ? `${c.rejected} rejected` : null,
    c.flags ? plural(c.flags, 'flag', 'flags') : null,
    c.other ? `${c.other} other` : null,
  ].filter(Boolean).join(' · ')
}

function VerdictBody({ v }: { v: Verdict }) {
  return (
    <>
      <VerdictBadge status={v.status} className="self-start" />
      <h4 className="text-h3 text-fg-1">{tidy(v.change)}</h4>
      <p className="text-small text-fg-2">{tidy(v.result)}</p>
    </>
  )
}

/**
 * Every change that was tested, grouped by area, with its result and verdict.
 * Rejected is neutral grey and never dimmed: rejecting things is the system working.
 */
export function VerdictBoard({ verdicts }: { verdicts: Verdict[] }) {
  const [filter, setFilter] = useState<Filter>('all')

  const counts = useMemo(() => {
    const c = { adopted: 0, rejected: 0, flags: 0, other: 0 }
    for (const v of verdicts) c[kindOf(v.status)] += 1
    return c
  }, [verdicts])

  const areas = useMemo(() => {
    const present = [...new Set(verdicts.map((v) => v.area))]
    return [...AREA_ORDER.filter((a) => present.includes(a)), ...present.filter((a) => !AREA_ORDER.includes(a))]
  }, [verdicts])

  const [open, setOpen] = useState<Set<string>>(() => new Set(areas.slice(0, 1)))
  const toggle = (area: string) =>
    setOpen((prev) => {
      const next = new Set(prev)
      if (next.has(area)) next.delete(area)
      else next.add(area)
      return next
    })

  const shown = (area: string) => verdicts.filter((v) => v.area === area && (filter === 'all' || kindOf(v.status) === filter))
  const total = verdicts.length
  const nShown = areas.reduce((s, a) => s + shown(a).length, 0)

  const sentence =
    `${plural(total, 'change', 'changes')} tested: ${counts.adopted} adopted, ${counts.rejected} rejected, ` +
    `${counts.flags} kept as ${counts.flags === 1 ? 'a flag' : 'flags'}` +
    (counts.other ? `, ${counts.other} other` : '')

  return (
    <Section
      id="verdicts"
      title="Verdicts"
      description={sentence}
      actions={
        <Segmented<Filter>
          ariaLabel="Filter verdicts"
          value={filter}
          onChange={setFilter}
          options={[
            { value: 'all', label: 'All' },
            { value: 'adopted', label: 'Adopted' },
            { value: 'rejected', label: 'Rejected' },
            { value: 'flags', label: 'Flags' },
          ]}
        />
      }
    >
      <p className="sr-only" aria-live="polite">
        Showing {nShown} of {total} changes
      </p>
      {/*
        Both layouts are rendered and switched in CSS, so crossing the breakpoint never remounts the board.
        One Reveal sits outside the switch: an entrance animation on an element that toggles `display`
        would replay every time the breakpoint is crossed.
      */}
      <Reveal>
        <div className="hidden gap-x-4 gap-y-6 md:grid md:grid-cols-2 xl:grid-cols-4">
          {areas.map((area) => {
            const all = verdicts.filter((v) => v.area === area)
            const items = shown(area)
            return (
              <section key={area} aria-label={`${area}: ${plural(all.length, 'change', 'changes')}`} className="flex min-w-0 flex-col gap-3">
                <header className="flex items-end justify-between gap-3 border-b border-line pb-2">
                  <div className="min-w-0">
                    <h3 className="flex items-center gap-2 text-h3 text-fg-1">
                      {area}
                      <span className="tnum rounded-xs bg-neutral-soft px-1.5 text-[11.5px] font-medium leading-[18px] text-fg-2">{all.length}</span>
                    </h3>
                    {AREA_NOTE[area] ? <p className="mt-0.5 truncate text-[12px] leading-4 text-fg-3">{AREA_NOTE[area]}</p> : null}
                  </div>
                  <p className="shrink-0 whitespace-nowrap text-[12px] leading-4 text-fg-3">{tally(all)}</p>
                </header>
                {items.length > 0 ? (
                  <ul className="flex flex-col gap-3">
                    {items.map((v) => (
                      <li key={v.change}>
                        <article className="card flex flex-col gap-2 p-4">
                          <VerdictBody v={v} />
                        </article>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="rounded-md border border-dashed border-line px-4 py-5 text-center text-small text-fg-3">{NONE[filter]}</p>
                )}
              </section>
            )
          })}
        </div>
        <div className="flex flex-col gap-3 md:hidden">
          {areas.map((area) => {
            const all = verdicts.filter((v) => v.area === area)
            const items = shown(area)
            const isOpen = open.has(area)
            return (
              <Collapsible.Root key={area} open={isOpen} onOpenChange={() => toggle(area)} className="card overflow-hidden">
                <h3>
                  <Collapsible.Trigger className="flex min-h-14 w-full items-center justify-between gap-3 px-4 py-3 text-left">
                    <span className="min-w-0">
                      <span className="flex items-center gap-2 text-h3 text-fg-1">
                        {area}
                        <span className="tnum rounded-xs bg-neutral-soft px-1.5 text-[11.5px] font-medium leading-[18px] text-fg-2">
                          {filter === 'all' ? all.length : `${items.length} of ${all.length}`}
                        </span>
                      </span>
                      <span className="mt-0.5 block text-[12px] leading-4 text-fg-3">{tally(all)}</span>
                    </span>
                    <ChevronDown
                      {...ICON}
                      className={cn('shrink-0 text-fg-3 transition-transform duration-[180ms] ease-standard', isOpen && 'rotate-180')}
                    />
                  </Collapsible.Trigger>
                </h3>
                <Collapsible.Content className="qm-collapsible">
                  {items.length > 0 ? (
                    <ul>
                      {items.map((v) => (
                        <li key={v.change} className="flex flex-col gap-1.5 border-t border-line-subtle px-4 py-3.5">
                          <VerdictBody v={v} />
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="border-t border-line-subtle px-4 py-4 text-small text-fg-3">{NONE[filter]}</p>
                  )}
                </Collapsible.Content>
              </Collapsible.Root>
            )
          })}
        </div>
      </Reveal>
    </Section>
  )
}
