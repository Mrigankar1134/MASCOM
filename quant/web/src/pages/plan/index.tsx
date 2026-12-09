import { useMemo } from 'react'
import { fmtDate, fmtWeekday } from '@/lib/dates'
import { hasPlan, type Plan } from '@/data/types'
import { readyOr, useData } from '@/data/useData'
import { StatusBanner } from '@/components/domain'
import { Card, DataBoundary, EmptyState, Page, Reveal, Section, Skeleton } from '@/components/ui'
import { ClipboardList, ICON } from '@/components/ui/icons'
import { GuardrailAudit, OtherFlags, TaxIdeas } from './components/Audit'
import { AssumedAccountNote, Caveats } from './components/Caveats'
import { RiskVsWeight, SectorWeights } from './components/Charts'
import { OrderActions } from './components/OrderActions'
import { OrdersBlotter } from './components/OrdersBlotter'
import { StatusGate } from './components/StatusGate'
import { SummaryStrip } from './components/SummaryStrip'
import { buildRows, type BlotterRow } from './lib'

function PlanSkeleton() {
  return (
    <div className="flex flex-col gap-3 lg:gap-4">
      <Skeleton variant="block" height={132} />
      <Skeleton variant="block" height={96} />
      <Skeleton variant="table" rows={10} />
      <div className="grid gap-3 lg:grid-cols-2 lg:gap-4">
        <Skeleton variant="chart" height={280} />
        <Skeleton variant="chart" height={280} />
      </div>
    </div>
  )
}

function Sheet({ plan, rows }: { plan: Plan; rows: BlotterRow[] }) {
  const holdsAnything = rows.some((r) => r.order.target_qty > 0) || Object.keys(plan.sector_weights).length > 0
  return (
    <>
      <div className="flex flex-col gap-3 lg:gap-4">
        <Reveal>
          <StatusBanner plan={plan} />
        </Reveal>
        <AssumedAccountNote plan={plan} />
        {plan.brief ? (
          <Reveal delay={0.02}>
            <Card as="aside"
              aria-label="Plain-English brief"
              className="max-w-[88ch] text-small text-fg-2"
            >
              <p className="mb-1 text-fg-1">
                Brief (written by a language model from this sheet's numbers; the sheet decides)
              </p>
              <p>{plan.brief}</p>
            </Card>
          </Reveal>
        ) : null}
        <Reveal delay={0.04}>
          <SummaryStrip plan={plan} />
        </Reveal>
      </div>

      <Reveal delay={0.08}>
        <Section
          id="orders"
          title="Orders"
          description={`Whole shares against ${plan.holdings_file ? 'holdings.json' : 'an empty account'}, in the order to place them.`}
        >
          <OrdersBlotter plan={plan} rows={rows} />
        </Section>
      </Reveal>

      {holdsAnything ? (
        <Section id="shape" title="Shape of the portfolio" description="What the account looks like once the orders are filled.">
          <div className="grid gap-3 lg:grid-cols-2 lg:gap-4">
            <Reveal>
              <SectorWeights plan={plan} />
            </Reveal>
            <Reveal delay={0.03}>
              <RiskVsWeight rows={rows} />
            </Reveal>
          </div>
        </Section>
      ) : null}

      <div className="grid gap-3 lg:grid-cols-12 lg:gap-4">
        <Reveal className="lg:col-span-7">
          <GuardrailAudit plan={plan} />
        </Reveal>
        <Reveal className="lg:col-span-5" delay={0.03}>
          <TaxIdeas plan={plan} />
        </Reveal>
      </div>

      <Reveal>
        <StatusGate plan={plan} />
      </Reveal>
      <Reveal>
        <OtherFlags plan={plan} />
      </Reveal>
      <Reveal>
        <Caveats plan={plan} />
      </Reveal>
    </>
  )
}

/** Plan: exactly what to buy and sell, at what limit, and why; then the audit behind it. */
export default function PlanPage() {
  const state = useData('plan')
  const file = readyOr(state)
  const plan = file && hasPlan(file) ? file : null
  const rows = useMemo(() => (plan ? buildRows(plan) : []), [plan])

  return (
    <Page
      title="Rebalance sheet"
      description={
        plan
          ? `${fmtWeekday(plan.date)} ${fmtDate(plan.date)} · research output; you place the orders`
          : 'Research output; you place the orders'
      }
      actions={plan ? <OrderActions plan={plan} rows={rows} /> : undefined}
    >
      <DataBoundary state={state} file="plan" skeleton={<PlanSkeleton />}>
        {(p) =>
          hasPlan(p) ? (
            <Sheet plan={p} rows={rows} />
          ) : (
            <EmptyState
              variant="card"
              icon={<ClipboardList {...ICON} size={18} />}
              title="No rebalance sheet yet"
              body="The server writes it at 20:15 IST. Orders, limits and the guardrail audit appear here after the first run."
            />
          )
        }
      </DataBoundary>
    </Page>
  )
}
