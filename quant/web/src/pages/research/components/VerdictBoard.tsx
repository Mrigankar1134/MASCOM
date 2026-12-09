import { useId, useMemo, useState } from 'react'
import { Collapsible } from 'radix-ui'
import { cn } from '@/lib/cn'
import { ruleKindMeta } from '@/data/constants'
import type { ActiveRule, Verdict } from '@/data/types'
import { VerdictBadge } from '@/components/domain'
import { Badge, Card, DataTable, Reveal, Section, type Column } from '@/components/ui'
import { ChevronDown, ICON } from '@/components/ui/icons'
import { tidy } from './tidy'

export type VerdictKind = 'adopted' | 'rejected' | 'flags' | 'other'

const AREA_ORDER = ['Model', 'Portfolio', 'Events', 'Intraday']

export function kindOf(status: string): VerdictKind {
  const s = status.trim().toLowerCase()
  if (s === 'adopted') return 'adopted'
  if (s === 'rejected') return 'rejected'
  if (s.startsWith('flag')) return 'flags'
  return 'other'
}

const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`
const areaRank = (a: string) => (AREA_ORDER.indexOf(a) === -1 ? AREA_ORDER.length : AREA_ORDER.indexOf(a))
const byArea = (list: Verdict[]) => [...list].sort((a, b) => areaRank(a.area) - areaRank(b.area))

/** "17 changes tested: 6 adopted, 8 rejected, 3 kept as flags", counted from the file. */
export function verdictSentence(verdicts: Verdict[]): string {
  const c = { adopted: 0, rejected: 0, flags: 0, other: 0 }
  for (const v of verdicts) c[kindOf(v.status)] += 1
  return (
    `${plural(verdicts.length, 'change', 'changes')} tested: ${c.adopted} adopted, ${c.rejected} rejected, ` +
    `${c.flags} kept as ${c.flags === 1 ? 'a flag' : 'flags'}` +
    (c.other ? `, ${c.other} other` : '')
  )
}

// ---------------------------------------------------------------- what is running
/** The rules in force today, one card each. The kind says what sort of rule it is: allocation, research, gate or tracking. */
export function ActiveRules({ rules }: { rules: ActiveRule[] }) {
  if (rules.length === 0) return null
  return (
    <Section id="running" title="What is running" description="The rules in force today. Everything else on this tab is how they were arrived at.">
      <Reveal>
        <ul className="grid gap-3 sm:grid-cols-2 lg:gap-4 xl:grid-cols-4">
          {rules.map((r) => {
            const k = ruleKindMeta(String(r.kind ?? ''))
            return (
              <li key={r.rule} className="card flex min-w-0 flex-col gap-2 p-4">
                <Badge tone={k.tone} className="self-start">{k.word}</Badge>
                <h3 className="text-h3 text-fg-1">{tidy(r.rule)}</h3>
                {r.detail ? <p className="text-small text-fg-2">{tidy(r.detail)}</p> : null}
              </li>
            )
          })}
        </ul>
      </Reveal>
    </Section>
  )
}

// ---------------------------------------------------------------- adopted
/** The changes that were kept, grouped by area. */
export function AdoptedVerdicts({ verdicts }: { verdicts: Verdict[] }) {
  const adopted = useMemo(() => byArea(verdicts.filter((v) => kindOf(v.status) === 'adopted')), [verdicts])
  return (
    <Section id="adopted" title={`Adopted${adopted.length ? ` (${adopted.length})` : ''}`} description={verdicts.length > 0 ? `${verdictSentence(verdicts)}.` : undefined}>
      {adopted.length > 0 ? (
        <Reveal>
          <ul className="grid gap-3 md:grid-cols-2 lg:gap-4 xl:grid-cols-3">
            {adopted.map((v) => (
              <li key={`${v.area}-${v.change}`} className="card flex min-w-0 flex-col gap-1.5 p-4">
                <div className="flex items-center justify-between gap-3">
                  <span className="text-overline text-fg-3">{v.area}</span>
                  <VerdictBadge status={v.status} />
                </div>
                <h3 className="text-h3 text-fg-1">{tidy(v.change)}</h3>
                <p className="text-small text-fg-2">{tidy(v.result)}</p>
              </li>
            ))}
          </ul>
        </Reveal>
      ) : (
        <p className="rounded-md border border-dashed border-line px-4 py-5 text-center text-small text-fg-3">
          {verdicts.length > 0 ? 'Nothing has been adopted.' : 'research.json has no verdicts yet.'}
        </p>
      )}
    </Section>
  )
}

// ---------------------------------------------------------------- rejected and flag-only
/**
 * Everything that was tried and not adopted, in one table that stays closed until asked for.
 * Rejected is neutral grey, never red: rejecting things is the system working.
 */
export function RejectedVerdicts({ verdicts }: { verdicts: Verdict[] }) {
  const id = useId()
  const [open, setOpen] = useState(false)
  const rest = useMemo(() => byArea(verdicts.filter((v) => kindOf(v.status) !== 'adopted')), [verdicts])
  const columns = useMemo<Column<Verdict>[]>(
    () => [
      { id: 'area', header: 'Area', accessor: (v) => areaRank(v.area), cell: (v) => <span className="text-fg-2">{v.area}</span> },
      {
        id: 'change', header: 'What was tried', accessor: (v) => v.change, sortable: false,
        cell: (v) => <span className="block min-w-[14rem] max-w-[30rem] whitespace-normal py-1.5 font-medium text-fg-1">{tidy(v.change)}</span>,
      },
      {
        id: 'result', header: 'Result', accessor: (v) => v.result, sortable: false,
        cell: (v) => <span className="block min-w-[14rem] max-w-[34rem] whitespace-normal py-1.5 text-fg-2">{tidy(v.result)}</span>,
      },
      { id: 'status', header: 'Verdict', accessor: (v) => v.status, cell: (v) => <VerdictBadge status={v.status} /> },
    ],
    [],
  )
  if (rest.length === 0) return null
  return (
    <Collapsible.Root open={open} onOpenChange={setOpen} asChild>
      <section aria-labelledby={`${id}-title`} id="rejected" className="min-w-0 scroll-mt-20">
        <Card padding="none" className="overflow-hidden">
          <h2 id={`${id}-title`}>
            <Collapsible.Trigger className="flex min-h-14 w-full items-center justify-between gap-3 px-4 py-3 text-left transition-colors duration-[120ms] ease-standard hover:bg-surface-2 sm:px-5">
              <span className="min-w-0">
                <span className="block text-h3 text-fg-1">Rejected and flag-only experiments ({rest.length})</span>
                <span className="mt-0.5 block text-small text-fg-3">Tried, measured and not adopted. {open ? 'Hide' : 'Show'} the table.</span>
              </span>
              <ChevronDown {...ICON} className={cn('shrink-0 text-fg-3 transition-transform duration-[180ms] ease-standard', open && 'rotate-180')} />
            </Collapsible.Trigger>
          </h2>
          <Collapsible.Content className="qm-collapsible border-t border-line-subtle">
            <DataTable
              columns={columns}
              rows={rest}
              rowKey={(v) => `${v.area}-${v.change}`}
              caption="Rejected and flag-only experiments: area, what was tried, the result and the verdict"
              stickyHeader={false}
              mobileCard={(v) => (
                <div className="flex flex-col gap-1.5">
                  <div className="flex items-center justify-between gap-3">
                    <span className="text-overline text-fg-3">{v.area}</span>
                    <VerdictBadge status={v.status} />
                  </div>
                  <p className="text-h3 text-fg-1">{tidy(v.change)}</p>
                  <p className="text-small text-fg-2">{tidy(v.result)}</p>
                </div>
              )}
            />
          </Collapsible.Content>
        </Card>
      </section>
    </Collapsible.Root>
  )
}
