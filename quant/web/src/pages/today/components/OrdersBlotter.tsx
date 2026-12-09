import { useMemo, useState } from 'react'
import { DASH, fmtBand, fmtINR, fmtSignedInt } from '@/lib/format'
import { max as maxOf } from '@/lib/stats'
import { useElementSize } from '@/lib/useElementSize'
import { modeOf } from '@/data/constants'
import type { Plan } from '@/data/types'
import { FlagMark } from '@/components/domain'
import { flagTopic } from '@/lib/ticker'
import { Callout, Card, DataTable, EmptyState, Segmented, type Column } from '@/components/ui'
import { Check, ChevronRight, CircleDot, CirclePause, ICON, ICON_SM } from '@/components/ui/icons'
import { actionRank, renderBold, totalsOf, type BlotterRow } from '../lib'
import { ActionCell, DriverPair, StockCell, TimingCell, WeightCell } from './Cells'
import { WhySheet } from './WhySheet'

type Filter = 'all' | 'orders' | 'unchanged'

// Columns join as the card gets wider (container width, not viewport: the sidebar takes 232px).
// The table stays short on purpose: side, stock, quantity, limit, weight, why, action. The model's
// rank (tier, z), the risk share, the reference price and the cost are in the row's sheet.
const SHOW_WEIGHT_BAR = 700
const SHOW_WHY = 1010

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
              <span className="ml-1 text-[11.5px] leading-4 text-fg-3">{flagTopic(row.flag)}</span>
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
      {row.timing ? <TimingCell row={row} stacked={false} /> : null}
      <DriverPair drivers={row.drivers} className="min-w-0 flex-wrap" />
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
  const totals = totalsOf(plan)
  const paper = modeOf(plan.mode) === 'research'

  const hasTiming = rows.some((r) => r.timing !== null)
  const columns = useMemo(() => {
    const w = width || 1200
    const cols: (Column<BlotterRow> | false)[] = [
      {
        id: 'action',
        header: 'Side',
        headerTitle: 'Buy, add, trim, sell or hold',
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
        headerTitle: 'Shares to buy (+) or sell (−)',
        accessor: (r) => r.order.qty,
        cell: (r) => (r.order.qty === 0 ? <span className="text-fg-3">{DASH}</span> : fmtSignedInt(r.order.qty)),
        align: 'right',
        sortDescFirst: true,
      },
      {
        id: 'band',
        header: 'Limit band',
        headerTitle: 'The limit price range for the order: ±0.3% around the last close',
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
      w >= SHOW_WHY && {
        id: 'why',
        header: 'Why',
        headerTitle: 'The two things that moved the model score most, and whether each helped or hurt it',
        accessor: (r) => r.drivers.join(', ') || null,
        cell: (r) => <DriverPair drivers={r.drivers} />,
        sortable: false,
      },
      hasTiming && {
        id: 'timing',
        header: 'Action',
        headerTitle: 'When the order would go in: at the open by default; the intraday tracker may revise it during the day',
        accessor: (r) => r.timing?.tag ?? null,
        cell: (r) => <TimingCell row={r} />,
      },
    ]
    return cols.filter((c): c is Column<BlotterRow> => c !== false)
  }, [width, maxWeight, hasTiming])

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
      <p className="max-w-[96ch] text-[12.5px] leading-[18px] text-fg-3">
        {paper
          ? 'Paper orders: they are tracked for research, not placed. '
          : 'Sell first, then buy. '}
        Limits are ±0.3% around the last close.
        {hasTiming ? ' Action is when the order would go in: at the open by default, later when the intraday tracker says so.' : null}
        {hasNotes ? null : ' No tax or lot notes on this sheet.'}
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
          title={paused ? 'No orders while the sheet is paused' : 'No orders on this sheet'}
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
          <span className="text-fg-1">No orders on this sheet.</span> The current positions stand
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
          Showing {visible.length} of {rows.length} · select a row for the detail
        </p>
      </div>
      <Card padding="none" className="overflow-hidden">
        <DataTable<BlotterRow>
          columns={columns}
          rows={visible}
          rowKey={(r) => r.order.ticker}
          caption="Rebalance orders: side, quantity, limit band, weight, reasons and timing for each stock"
          onRowClick={openRow}
          mobileCard={(r) => <MobileCard row={r} max={maxWeight} />}
          stickyHeader={false}
          empty={
            filter === 'orders' ? (
              <EmptyState icon={<Check {...ICON} size={18} />} title="No orders on this sheet" body="The current positions stand." />
            ) : (
              <EmptyState
                icon={<CircleDot {...ICON} size={18} />}
                title={filter === 'unchanged' ? 'No unchanged positions' : 'The sheet has no lines today'}
                body={filter === 'unchanged' ? 'Every line on the sheet has an order.' : 'Nothing to hold and nothing to place.'}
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
