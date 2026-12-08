import { fmtDate } from '@/lib/dates'
import { fmtInt } from '@/lib/format'
import type { Tracker } from '@/data/types'
import { Badge, Card, CardHeader, DataTable, type Column } from '@/components/ui'
import { Hourglass, ICON, ICON_SM, Radio } from '@/components/ui/icons'

type LiveDay = Tracker['live_days'][number]

const COLUMNS: Column<LiveDay>[] = [
  { id: 'date', header: 'Date', accessor: (d) => d.date, cell: (d) => <span className="text-mono">{fmtDate(d.date)}</span>, sortDescFirst: true },
  { id: 'rows', header: 'Predictions recorded', accessor: (d) => d.rows, cell: (d) => fmtInt(d.rows), align: 'right', sortDescFirst: true },
]

/** Sessions recorded live on the server. Until there are some, the page above is a replay, and this says so. */
export function LiveDays({ days, replayed }: { days: LiveDay[]; replayed: number | undefined }) {
  const n = days.length
  return (
    <Card padding="none" className="flex h-full flex-col overflow-hidden">
      <CardHeader
        className="mb-0 px-4 pb-4 pt-4 sm:px-5 sm:pt-5"
        title="Live days"
        badge={
          n > 0 ? (
            <Badge tone="pos" icon={<Radio {...ICON_SM} size={12} />}>{fmtInt(n)} recorded</Badge>
          ) : (
            <Badge tone="neutral" icon={<Hourglass {...ICON_SM} size={12} />}>None yet</Badge>
          )
        }
        description="Sessions predicted and compared on the server as they happened."
      />
      {n > 0 ? (
        <div className="border-t border-line-subtle">
          <DataTable
            columns={COLUMNS}
            rows={days}
            rowKey={(d) => d.date}
            caption="Live days recorded by the intraday tracker"
            initialSort={{ id: 'date', dir: 'desc' }}
            maxHeight="264px"
            dense
          />
        </div>
      ) : (
        <div className="mx-4 mb-4 flex flex-1 flex-col items-center justify-center gap-3 rounded-md border border-dashed border-line bg-surface-2/50 px-5 py-8 text-center sm:mx-5 sm:mb-5">
          <span aria-hidden className="flex size-10 items-center justify-center rounded-md border border-line-subtle bg-surface-1 text-fg-3">
            <Hourglass {...ICON} size={18} />
          </span>
          <div>
            <p className="text-h3 text-fg-1">No live days yet</p>
            <p className="mx-auto mt-1 max-w-[44ch] text-small text-fg-2">The server records one each trading day from 09:46 IST.</p>
          </div>
          {replayed ? (
            <p className="max-w-[48ch] text-[12.5px] leading-[18px] text-fg-3">
              Every figure on this page is a replay of the last {fmtInt(replayed)} sessions, each predicted from earlier data only. Live days
              are the test of whether it holds.
            </p>
          ) : null}
        </div>
      )}
    </Card>
  )
}
