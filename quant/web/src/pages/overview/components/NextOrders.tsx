import { Link } from 'react-router'
import { fmtBand, fmtINR, fmtPct, fmtSignedInt } from '@/lib/format'
import { sum } from '@/lib/stats'
import { sortBy } from '@/lib/sort'
import { bare } from '@/lib/ticker'
import { ACTION_ORDER, sectorLabel } from '@/data/constants'
import type { DataState } from '@/data/useData'
import { hasPlan, type Order, type PlanFile } from '@/data/types'
import { ActionBadge } from '@/components/domain'
import { Card, CardHeader, EmptyState, Skeleton } from '@/components/ui'
import { ArrowRight, Check, ClipboardList, Database, ICON, ICON_SM } from '@/components/ui/icons'

const TOP = 5

/** Orders in the order you would place them: sells first, then by weight. */
export function topOrders(orders: Order[], n = TOP): Order[] {
  const live = orders.filter((o) => o.qty !== 0)
  const byWeight = sortBy(live, (o) => o.target_weight, 'desc')
  return sortBy(byWeight, (o) => ACTION_ORDER.indexOf(o.action), 'asc').slice(0, n)
}

function Rows({ orders }: { orders: Order[] }) {
  return (
    <div role="table" aria-label="Top orders by weight" className="-mx-1">
      <div role="row" className="hidden grid-cols-[5.25rem_minmax(0,1fr)_4rem_9.5rem_4rem] items-center gap-3 px-1 pb-2 text-[12px] font-medium text-fg-3 sm:grid">
        <span role="columnheader">Action</span>
        <span role="columnheader">Stock</span>
        <span role="columnheader" className="text-right">Qty</span>
        <span role="columnheader" className="text-right">Limit band</span>
        <span role="columnheader" className="text-right">Weight</span>
      </div>
      {orders.map((o) => (
        <div
          key={o.ticker}
          role="row"
          className="grid grid-cols-[5.25rem_minmax(0,1fr)_auto] items-center gap-x-3 gap-y-0.5 border-t border-line-subtle px-1 py-3 sm:grid-cols-[5.25rem_minmax(0,1fr)_4rem_9.5rem_4rem]"
        >
          <span role="cell"><ActionBadge action={o.action} /></span>
          <span role="cell" className="flex min-w-0 items-baseline gap-2">
            <span className="font-mono text-[13px] font-medium text-fg-1">{bare(o.ticker)}</span>
            <span className="truncate text-[12px] text-fg-3 max-sm:hidden">{sectorLabel(o.sector)}</span>
          </span>
          <span role="cell" className="text-mono text-right text-fg-1">{fmtSignedInt(o.qty)}</span>
          <span role="cell" className="text-mono text-fg-2 max-sm:col-start-2 max-sm:text-[12.5px] sm:text-right">
            <span className="text-fg-3 sm:hidden">Limit </span>
            {fmtBand(o.limit_low, o.limit_high)}
          </span>
          <span role="cell" className="text-mono text-right text-fg-2 max-sm:col-start-3 max-sm:text-[12.5px]">{fmtPct(o.target_weight)}</span>
        </div>
      ))}
    </div>
  )
}

export function NextOrdersCard({ state }: { state: DataState<PlanFile> }) {
  const header = (count?: number) => (
    <CardHeader
      title="What to do next"
      description={count ? `The ${Math.min(TOP, count)} largest of ${count} orders, in the order to place them.` : undefined}
      as="h2"
    />
  )

  if (state.status === 'loading') {
    return (
      <Card className="h-full" data-loading aria-busy="true">
        {header()}
        <Skeleton variant="text" rows={5} />
      </Card>
    )
  }
  if (state.status === 'error') {
    return (
      <Card className="h-full">
        {header()}
        <EmptyState align="start" icon={<Database {...ICON} size={18} />} title="Orders unavailable" body="plan.json did not load. Retry from the notice at the top of the page." />
      </Card>
    )
  }
  const plan = state.data
  if (!hasPlan(plan)) {
    return (
      <Card className="h-full">
        {header()}
        <EmptyState align="start" icon={<ClipboardList {...ICON} size={18} />} title="No orders yet" body="The rebalance sheet has not run. The server writes it at 20:15 IST." />
      </Card>
    )
  }
  const count = plan.orders.filter((o) => o.qty !== 0).length
  if (count === 0) {
    return (
      <Card className="flex h-full flex-col">
        {header()}
        <EmptyState
          className="my-auto"
          icon={<Check {...ICON} size={18} />}
          title="No orders today"
          body="Keep the current positions."
          action={
            <Link to="/plan" className="tap inline-flex items-center gap-1 text-small font-medium text-accent-fg hover:underline">
              Open the sheet <ArrowRight {...ICON_SM} />
            </Link>
          }
        />
      </Card>
    )
  }
  // After-orders totals, derived the same way as the Plan page's summary strip.
  const invested = sum(plan.orders.map((o) => o.target_qty * o.price))
  const cost = sum(plan.orders.filter((o) => o.qty !== 0).map((o) => o.est_cost))
  const totals = [
    { label: 'Invested after orders', value: fmtINR(invested), sub: plan.nav > 0 ? fmtPct(invested / plan.nav) : null },
    { label: 'Cash left', value: fmtINR(plan.nav - invested), sub: null },
    { label: 'Est. costs', value: fmtINR(cost), sub: null },
  ]
  return (
    <Card className="flex h-full flex-col">
      {header(count)}
      <Rows orders={topOrders(plan.orders)} />
      <dl className="mt-auto grid grid-cols-3 gap-3 border-t border-line-subtle pt-3.5">
        {totals.map((t) => (
          <div key={t.label} className="min-w-0">
            <dt className="text-[12px] leading-4 text-fg-3 max-sm:min-h-8">{t.label}</dt>
            <dd className="tnum mt-1 text-h3 text-fg-1">
              {t.value}
              {t.sub ? <span className="ml-1.5 font-normal text-fg-3 max-sm:ml-0 max-sm:block max-sm:text-[12.5px]">{t.sub}</span> : null}
            </dd>
          </div>
        ))}
      </dl>
      <div className="mt-3.5 flex flex-wrap items-center justify-between gap-x-6 gap-y-2 border-t border-line-subtle pt-3.5">
        <p className="text-[12.5px] leading-[18px] text-fg-3">Sell first, then buy. Limits are ±0.3% around the last close.</p>
        <Link
          to="/plan"
          className="tap group inline-flex items-center gap-1 whitespace-nowrap rounded-xs text-small font-medium text-accent-fg hover:underline"
        >
          View all {count}
          <ArrowRight {...ICON_SM} className="transition-transform duration-[120ms] ease-standard group-hover:translate-x-0.5" />
        </Link>
      </div>
    </Card>
  )
}
