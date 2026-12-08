import { useMemo, useState } from 'react'
import { DASH, fmtBand, fmtINR, fmtPct, fmtSignedInt, fmtSignedNum } from '@/lib/format'
import { max as maxOf } from '@/lib/stats'
import { useElementSize } from '@/lib/useElementSize'
import type { Plan } from '@/data/types'
import { FlagMark, TierBadge } from '@/components/domain'
import { Callout, Card, DataTable, EmptyState, Segmented, type Column } from '@/components/ui'
import { Check, ChevronRight, CircleDot, CirclePause, ICON, ICON_SM } from '@/components/ui/icons'
import { actionRank, noteAlert, plainNote, renderBold, totalsOf, type BlotterRow } from '../lib'
import { ActionCell, DriverPair, StockCell, WeightCell } from './Cells'
import { WhySheet } from './WhySheet'

type Filter = 'all' | 'orders' | 'unchanged'

// Columns join as the card gets wider (container width, not viewport: the sidebar takes 232px).
// Order of arrival = how much a trader loses without the column. The reference price comes late
// because the limit band already brackets it. Widths were measured with today's widest values.
const SHOW_WEIGHT_BAR = 752
const SHOW_Z = 800
const SHOW_COST = 866
const SHOW_WHY = 1072
const SHOW_RISK = 1136
const SHOW_REF_PRICE = 1240
const SHOW_NOTES = 1500

function MobileCard({ row, max }: { row: BlotterRow; max: number }) {
  const o = row.order
  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-center justify-between gap-3">
        <span className="flex min-w-0 items-center gap-2.5">
          <ActionCell row={row} tooltip={false} />
          <span className="truncate font-mono text-[13px] font-medium text-fg-1">{row.ticker}</span>
          {row.flag ? (
            <span className="inline-flex shrink-0">
              <FlagMark cls={row.flag.cls} />
              <span className="sr-only">{row.flag.cls === 'HARD_VETO' ? 'Hard veto' : 'Flagged'}</span>
            </span>
          ) : null}
        </span>
        <span className="flex shrink-0 items-center gap-1">
          <span className="text-mono text-fg-1">{o.qty === 0 ? DASH : fmtSignedInt(o.qty)}</span>
          <ChevronRight {...ICON_SM} className="text-fg-disabled" />
        </span>
      </div>
      <div className="flex items-center justify-between gap-3">
        <span className="text-mono text-[12.5px] text-fg-2">
          <span className="font-sans text-fg-3">Limit </span>
          {fmtBand(o.limit_low, o.limit_high)}
        </span>
        <WeightCell row={row} max={max} />
      </div>
      <div className="flex items-center gap-2">
        <TierBadge tier={o.tier} />
        <DriverPair drivers={row.drivers} className="min-w-0 flex-wrap" />
      </div>
      {o.note ? <p className="text-[12.5px] leading-[18px] text-fg-2">{renderBold(o.note)}</p> : null}
    </div>
  )
}

export function OrdersBlotter({ plan, rows }: { plan: Plan; rows: BlotterRow[] }) {
  const [filter, setFilter] = useState<Filter>('all')
  const [selected, setSelected] = useState<string | null>(null)
  const [open, setOpen] = useState(false)
  const [ref, { width }] = useElementSize<HTMLDivElement>()

  const counts = useMemo(
    () => ({
      all: rows.length,
      orders: rows.filter((r) => r.order.qty !== 0).length,
      unchanged: rows.filter((r) => r.order.qty === 0).length,
    }),
    [rows],
  )
  const visible = useMemo(
    () => (filter === 'all' ? rows : rows.filter((r) => (filter === 'orders' ? r.order.qty !== 0 : r.order.qty === 0))),
    [rows, filter],
  )
  const maxWeight = maxOf(rows.map((r) => r.order.target_weight)) ?? 0
  const hasNotes = rows.some((r) => r.order.note !== '')
  // A warning badge beside a ticker widens the stock column: the risk column waits for more room.
  const hasAlerts = rows.some((r) => noteAlert(r.order.note) !== null)
  const totals = totalsOf(plan)

  const columns = useMemo(() => {
    const w = width || 1200
    const cols: (Column<BlotterRow> | false)[] = [
      {
        id: 'action',
        header: 'Action',
        accessor: (r) => actionRank(r.order.action),
        cell: (r) => <ActionCell row={r} />,
      },
      {
        id: 'stock',
        header: 'Stock',
        accessor: (r) => r.ticker,
        cell: (r) => <StockCell row={r} />,
        sticky: true,
      },
      {
        id: 'qty',
        header: 'Qty',
        headerTitle: 'Shares to buy (+) or sell (−) today',
        accessor: (r) => r.order.qty,
        cell: (r) => (r.order.qty === 0 ? <span className="text-fg-3">{DASH}</span> : fmtSignedInt(r.order.qty)),
        align: 'right',
        sortDescFirst: true,
      },
      w >= SHOW_REF_PRICE && {
        id: 'price',
        header: 'Ref price',
        headerTitle: 'Last close',
        accessor: (r) => r.order.price,
        cell: (r) => <span className="text-fg-2">{fmtINR(r.order.price, { digits: 2 })}</span>,
        align: 'right',
        sortDescFirst: true,
      },
      {
        id: 'band',
        header: 'Limit band',
        headerTitle: 'Place a limit order inside this band: ±0.3% around the last close',
        accessor: (r) => r.order.limit_low,
        cell: (r) => fmtBand(r.order.limit_low, r.order.limit_high),
        align: 'right',
        sortable: false,
      },
      {
        id: 'weight',
        header: 'Weight',
        headerTitle: 'Target share of the account',
        accessor: (r) => r.order.target_weight,
        cell: (r) => <WeightCell row={r} max={maxWeight} bar={w >= SHOW_WEIGHT_BAR} />,
        align: 'right',
        sortDescFirst: true,
      },
      {
        id: 'tier',
        header: 'Tier',
        headerTitle: 'Decile of the model score among the 100 most traded (10 = best)',
        accessor: (r) => r.order.tier,
        cell: (r) => <TierBadge tier={r.order.tier} />,
        align: 'center',
        sortDescFirst: true,
      },
      w >= SHOW_Z && {
        id: 'z',
        header: 'z',
        headerTitle: 'Size-neutral z-score among the 100 most traded',
        accessor: (r) => r.order.z,
        cell: (r) => fmtSignedNum(r.order.z, 2),
        align: 'right',
        sortDescFirst: true,
      },
      w >= SHOW_WHY && {
        id: 'why',
        header: 'Why',
        headerTitle: 'The two feature groups that moved the score most',
        accessor: (r) => r.drivers.join(', ') || null,
        cell: (r) => <DriverPair drivers={r.drivers} />,
        sortable: false,
      },
      w >= SHOW_RISK + (hasAlerts ? 64 : 0) && {
        id: 'risk',
        header: 'Risk',
        headerTitle: 'Share of portfolio risk',
        accessor: (r) => r.risk,
        cell: (r) => (r.risk === null ? <span className="text-fg-3">{DASH}</span> : fmtPct(r.risk)),
        align: 'right',
        sortDescFirst: true,
      },
      hasNotes && w >= SHOW_NOTES && {
        id: 'notes',
        header: 'Notes',
        headerTitle: 'Tax and lot notes',
        accessor: (r) => r.order.note || null,
        cell: (r) =>
          r.order.note ? (
            <span className="block max-w-[16rem] truncate font-sans text-fg-2" title={plainNote(r.order.note)}>
              {renderBold(r.order.note)}
            </span>
          ) : (
            <span className="text-fg-3">{DASH}</span>
          ),
        sortable: false,
      },
      w >= SHOW_COST && {
        id: 'cost',
        header: 'Cost',
        headerTitle: 'Estimated at 0.20% of the order value',
        accessor: (r) => (r.order.qty === 0 ? null : r.order.est_cost),
        cell: (r) => (r.order.qty === 0 ? <span className="text-fg-3">{DASH}</span> : fmtINR(r.order.est_cost)),
        align: 'right',
        sortDescFirst: true,
      },
    ]
    return cols.filter((c): c is Column<BlotterRow> => c !== false)
  }, [width, maxWeight, hasNotes, hasAlerts])

  const openRow = (r: BlotterRow) => {
    setSelected(r.order.ticker)
    setOpen(true)
  }
  // The sheet steps through the lines currently listed (the filter applies; the sheet's own order is the default one).
  const selectedIndex = selected === null ? -1 : visible.findIndex((r) => r.order.ticker === selected)
  const selectedRow = selected === null ? null : rows.find((r) => r.order.ticker === selected) ?? null
  const step = (delta: -1 | 1) => {
    const next = visible[selectedIndex + delta]
    if (next) setSelected(next.order.ticker)
  }

  const footer = (
    <div className="flex flex-col gap-3 py-1">
      <dl className="flex flex-wrap gap-x-8 gap-y-2">
        {[
          { label: 'Orders', value: String(totals.orders) },
          { label: 'To buy', value: fmtINR(totals.buyValue) },
          { label: 'To sell', value: fmtINR(totals.sellValue) },
          { label: 'Est. costs', value: fmtINR(totals.estCost) },
          { label: 'Cash left', value: fmtINR(totals.cashLeft) },
        ].map((t) => (
          <div key={t.label} className="flex items-baseline gap-2">
            <dt className="text-[12.5px] text-fg-3">{t.label}</dt>
            <dd className="text-mono text-fg-1">{t.value}</dd>
          </div>
        ))}
      </dl>
      <p className="max-w-[92ch] text-[12.5px] leading-[18px] text-fg-3">
        Sell first, then buy. Limit band ±0.3% around the last close; check the 09:46 tracker snapshot before buying a
        stock that opens far from it.
        {hasNotes ? null : ' No tax or lot notes on today’s orders.'}
      </p>
    </div>
  )

  if (rows.length === 0) {
    const paused = plan.status === 'PAUSED'
    return (
      <div ref={ref}>
        <EmptyState
          variant="card"
          icon={paused ? <CirclePause {...ICON} size={18} /> : <Check {...ICON} size={18} />}
          title={paused ? 'No orders while the plan is paused' : 'No orders today'}
          body={
            paused
              ? 'The sheet writes no orders until the data problems above are fixed. It is rebuilt at 20:15 IST.'
              : 'The sheet has no lines: nothing to hold and nothing to place.'
          }
        />
      </div>
    )
  }

  return (
    <div ref={ref} className="min-w-0">
      {counts.orders === 0 ? (
        <Callout tone="info" className="mb-3">
          <span className="text-fg-1">No orders today.</span> Keep the current positions
          {plan.rebalance_due ? '.' : '; the rebalance is not due.'}
        </Callout>
      ) : null}
      <div className="mb-3 flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <Segmented<Filter>
          ariaLabel="Filter the blotter"
          value={filter}
          onChange={setFilter}
          options={[
            { value: 'all', label: `All ${counts.all}` },
            { value: 'orders', label: `Orders ${counts.orders}` },
            { value: 'unchanged', label: `Unchanged ${counts.unchanged}` },
          ]}
        />
        <p className="text-[12.5px] leading-[18px] text-fg-3" aria-live="polite">
          Showing {visible.length} of {rows.length} · select a row for the reasons
        </p>
      </div>
      <Card padding="none" className="overflow-hidden">
        <DataTable<BlotterRow>
          columns={columns}
          rows={visible}
          rowKey={(r) => r.order.ticker}
          caption="Rebalance orders: action, quantity, limit band, weight and tier for each stock"
          onRowClick={openRow}
          mobileCard={(r) => <MobileCard row={r} max={maxWeight} />}
          stickyHeader={false}
          empty={
            filter === 'orders' ? (
              <EmptyState icon={<Check {...ICON} size={18} />} title="No orders today" body="Keep the current positions." />
            ) : (
              <EmptyState
                icon={<CircleDot {...ICON} size={18} />}
                title={filter === 'unchanged' ? 'No unchanged positions' : 'The sheet has no lines today'}
                body={filter === 'unchanged' ? 'Every line on the sheet has an order today.' : 'Nothing to hold and nothing to place.'}
              />
            )
          }
          footer={footer}
        />
      </Card>
      <WhySheet row={selectedRow} open={open} onOpenChange={setOpen} index={selectedIndex} count={visible.length} onStep={step} />
    </div>
  )
}
