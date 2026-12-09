import { cn } from '@/lib/cn'
import type { Horizon } from '@/data/types'
import { HorizonBadge } from '@/components/domain'
import { Card, DataTable, EmptyState, type Column } from '@/components/ui'
import { ICON, Radio } from '@/components/ui/icons'

const isLive = (h: Horizon) => h.status.trim().toLowerCase() === 'live'

const isResearch = (h: Horizon) => h.status.trim().toLowerCase() === 'research'

/** Every horizon the system forecasts, shortest first, and whether it may act. A live one carries the accent bar. */
export function HorizonsTable({ horizons, className }: { horizons: Horizon[]; className?: string }) {
  const columns: Column<Horizon>[] = [
    { id: 'horizon', header: 'Horizon', accessor: (h) => h.horizon, sortable: false, cell: (h) => <span className="font-medium text-fg-1">{h.horizon}</span> },
    { id: 'status', header: 'Status', accessor: (h) => h.status, sortable: false, cell: (h) => <HorizonBadge status={h.status} /> },
    {
      id: 'note', header: 'Why', accessor: (h) => h.note, sortable: false,
      cell: (h) => <span className="block min-w-[11rem] whitespace-normal py-2 text-fg-2">{h.note}</span>,
    },
  ]
  const live = horizons.filter(isLive)
  const paper = horizons.filter(isResearch)
  return (
    <Card padding="none" className={cn('flex flex-col overflow-hidden', className)}>
      <DataTable
        columns={columns}
        rows={horizons}
        rowKey={(h) => h.horizon}
        caption="Horizons and their status"
        stickyHeader={false}
        rowTone={(h) => (isLive(h) ? 'accent' : undefined)}
        mobileCard={(h) => (
          <div className="flex flex-col gap-1.5">
            <div className="flex items-center justify-between gap-3">
              <span className="text-h3 text-fg-1">{h.horizon}</span>
              <HorizonBadge status={h.status} />
            </div>
            <p className="text-small text-fg-2">{h.note}</p>
          </div>
        )}
        empty={<EmptyState icon={<Radio {...ICON} size={18} />} title="No horizons listed" body="meta.json has no horizons block yet." />}
      />
      <p className="border-t border-line-subtle px-4 py-3 text-[12.5px] leading-[18px] text-fg-3 sm:px-5">
        {live.length === 1
          ? `Only ${live[0].horizon.replace(/\s*\(plan\)\s*$/i, '')} is live.`
          : live.length === 0
            ? 'No horizon is live.'
            : `${live.length} horizons are live.`}{' '}
        {paper.length > 0
          ? `${paper.map((h) => h.horizon.replace(/\s*\(plan\)\s*$/i, '')).join(', ')} ${paper.length === 1 ? 'is' : 'are'} paper-tracked for research. `
          : ''}
        Nothing goes live until it clears costs and survivorship.
      </p>
    </Card>
  )
}
