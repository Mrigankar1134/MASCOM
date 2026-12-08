import { cn } from '@/lib/cn'
import { fmtInt, fmtPct, fmtT } from '@/lib/format'
import { EVENT_CLASS_META } from '@/data/constants'
import type { EventStudyRow } from '@/data/types'
import { EventClassBadge } from '@/components/domain'
import { Card, CardHeader, DataTable, EmptyState, type Column } from '@/components/ui'
import { tidy } from './tidy'

const pct1 = (v: number) => fmtPct(v, { digits: 1 })

/** Known classes keep their badge; anything else (the block-sale row) is a neutral badge that may wrap. */
function ClassCell({ cls }: { cls: string }) {
  const known = cls in EVENT_CLASS_META
  return <EventClassBadge cls={cls} className={known ? undefined : 'h-auto! min-h-5 max-w-[184px] whitespace-normal! py-0.5 leading-4'} />
}

/** Two thin bars on one scale: this class against other stocks in the same windows. Both values are printed. */
function TailCompare({ row, max }: { row: EventStudyRow; max: number }) {
  const w = (v: number) => `${Math.max(0, Math.min(1, v / (max || 1))) * 100}%`
  return (
    <span className="inline-grid grid-cols-[56px_auto] items-center gap-x-2.5 gap-y-1 text-left align-middle">
      <span aria-hidden className="relative h-1.5">
        <span className="absolute inset-y-0 left-0 rounded-r-[3px] bg-fg-2" style={{ width: w(row.tail), minWidth: row.tail > 0 ? 2 : 0 }} />
        <span className="absolute inset-y-[-2px] left-0 w-px bg-chart-axis" />
      </span>
      <span className="text-mono leading-4 text-fg-1">{pct1(row.tail)}</span>
      <span aria-hidden className="relative h-1.5">
        <span className="absolute inset-y-0 left-0 rounded-r-[3px] bg-chart-muted opacity-60" style={{ width: w(row.tail_control), minWidth: row.tail_control > 0 ? 2 : 0 }} />
        <span className="absolute inset-y-[-2px] left-0 w-px bg-chart-axis" />
      </span>
      <span className="font-mono text-[12px] leading-4 text-fg-3">
        <span className="sr-only">against </span>
        {pct1(row.tail_control)} others
      </span>
    </span>
  )
}

function Signed({ value, digits, t }: { value: number; digits: number; t?: number }) {
  return (
    <span className="inline-flex items-baseline justify-end gap-2">
      <span className="text-mono text-fg-1">{fmtPct(value, { digits, signed: true })}</span>
      {t !== undefined ? <span className="min-w-[5ch] text-right font-mono text-[12px] leading-4 text-fg-3">{fmtT(t)}</span> : null}
    </span>
  )
}

/** What filings and block sales did to prices: before the first possible trade, and after it. */
export function EventStudy({ events }: { events: EventStudyRow[] }) {
  const tailMax = Math.max(0.1, ...events.flatMap((e) => [e.tail, e.tail_control]))

  const columns: Column<EventStudyRow>[] = [
    { id: 'class', header: 'Class', accessor: (r) => r.class, cell: (r) => <ClassCell cls={r.class} />, sortable: false },
    { id: 'events', header: 'Events', accessor: (r) => r.events, cell: (r) => fmtInt(r.events), align: 'right', sortable: false },
    {
      id: 'gone', header: 'Already gone', headerTitle: 'Move against other stocks before the first possible trade',
      accessor: (r) => r.already_gone, cell: (r) => <Signed value={r.already_gone} digits={2} />, align: 'right', sortable: false,
    },
    {
      id: 'after', header: '5 days after', headerTitle: 'Move against other stocks in the 5 sessions after the first possible trade, with its t-statistic',
      accessor: (r) => r.after_5d, cell: (r) => <Signed value={r.after_5d} digits={1} t={r.t} />, align: 'right', sortable: false,
    },
    {
      id: 'tail', header: 'Fell > 5% in 5 days', headerTitle: 'Share of events where the stock fell more than 5% within 5 sessions, against other stocks in the same windows',
      accessor: (r) => r.tail, cell: (r) => <TailCompare row={r} max={tailMax} />, sortable: false,
    },
    { id: 'rule', header: 'Rule', accessor: (r) => r.rule, cell: (r) => <span className="block max-w-[104px] whitespace-normal leading-4 text-fg-2">{tidy(r.rule)}</span>, sortable: false },
  ]

  return (
    <Card padding="none" className="flex h-full flex-col overflow-hidden">
      <CardHeader
        className="mb-0 px-4 pb-4 pt-4 sm:px-5 sm:pt-5"
        title="Event study"
        description="Returns against other stocks, counted from the first trade an evening plan run could make."
      />
      <div className="border-t border-line-subtle">
        <DataTable
          columns={columns}
          rows={events}
          rowKey={(r) => r.class}
          caption="Event study: price moves around filings and block sales"
          stickyHeader={false}
          empty={<EmptyState title="No event study yet" body="research.json has no event rows." />}
          mobileCard={(r) => (
            <div className="flex flex-col gap-2.5">
              <div className="flex items-start justify-between gap-3">
                <ClassCell cls={r.class} />
                <span className="shrink-0 text-[12px] leading-5 text-fg-3">
                  <span className="text-mono text-fg-1">{fmtInt(r.events)}</span> events
                </span>
              </div>
              <dl className="grid grid-cols-2 gap-x-4 gap-y-2">
                <div>
                  <dt className="text-[12px] leading-4 text-fg-3">Already gone</dt>
                  <dd className="mt-0.5 text-left"><Signed value={r.already_gone} digits={2} /></dd>
                </div>
                <div>
                  <dt className="text-[12px] leading-4 text-fg-3">5 days after</dt>
                  <dd className="mt-0.5"><Signed value={r.after_5d} digits={1} t={r.t} /></dd>
                </div>
                <div className="col-span-2">
                  <dt className="mb-1 text-[12px] leading-4 text-fg-3">Fell more than 5% in 5 days</dt>
                  <dd><TailCompare row={r} max={tailMax} /></dd>
                </div>
              </dl>
              <p className={cn('text-[12.5px] leading-[18px] text-fg-2')}>
                <span className="text-fg-3">Rule: </span>
                {tidy(r.rule)}
              </p>
            </div>
          )}
        />
      </div>
      <p className="mt-auto border-t border-line-subtle px-4 py-3.5 text-small text-fg-3 sm:px-5">
        The price reaction happens before the system can trade; nothing is left to avoid afterwards. So filings are flags, not trades.
      </p>
    </Card>
  )
}
