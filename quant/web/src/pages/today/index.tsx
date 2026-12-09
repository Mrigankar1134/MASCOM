import { useCallback, useEffect, useMemo, useState } from 'react'
import { useLocation } from 'react-router'
import { fmtDate, fmtWeekday } from '@/lib/dates'
import { modeOf } from '@/data/constants'
import { hasPlan, type Plan, type TradesSync } from '@/data/types'
import { readyOr, useData } from '@/data/useData'
import { Card, DataBoundary, EmptyState, Page, Reveal, Section, Skeleton } from '@/components/ui'
import { ClipboardList, ICON } from '@/components/ui/icons'
import { GuardrailAudit, TaxIdeas } from './components/Audit'
import { Caveats, GateCard, ImportsCard } from './components/Caveats'
import { RiskVsWeight, SectorWeights } from './components/Charts'
import { OrderActions } from './components/OrderActions'
import { OrdersBlotter } from './components/OrdersBlotter'
import { StatusStrip } from './components/StatusStrip'
import { SummaryStrip } from './components/SummaryStrip'
import { HoldingsNote, ImportButton, ImportSheet } from './components/Tradebook'
import { buildRows, type BlotterRow } from './lib'

function TodaySkeleton() {
  return (
    <div className="flex flex-col gap-3 lg:gap-4">
      <Skeleton variant="block" height={56} />
      <Skeleton variant="block" height={84} />
      <Skeleton variant="table" rows={10} />
      <div className="grid gap-3 lg:grid-cols-2 lg:gap-4">
        <Skeleton variant="chart" height={280} />
        <Skeleton variant="chart" height={280} />
      </div>
    </div>
  )
}

interface SheetProps {
  plan: Plan
  rows: BlotterRow[]
  sync: TradesSync | undefined
  onFile: (file: File) => void
  onImport: () => void
}

function Sheet({ plan, rows, sync, onFile, onImport }: SheetProps) {
  const holdsAnything = rows.some((r) => r.order.target_qty > 0) || Object.keys(plan.sector_weights).length > 0
  const paper = modeOf(plan.mode) === 'research'
  const against = plan.holdings_file ? 'your imported holdings' : 'an empty account'
  return (
    <>
      <div className="flex flex-col gap-3">
        <Reveal>
          <StatusStrip plan={plan} />
        </Reveal>
        <HoldingsNote plan={plan} sync={sync} onFile={onFile} />
        <Reveal delay={0.03}>
          <SummaryStrip plan={plan} />
        </Reveal>
      </div>

      <Reveal delay={0.06}>
        <Section
          id="orders"
          title={paper ? 'Paper orders' : 'Orders'}
          description={
            paper
              ? `Tracked for research, not placed. Whole shares against ${against}.`
              : `Whole shares against ${against}, in the order to place them.`
          }
          actions={<OrderActions plan={plan} rows={rows} />}
        >
          <OrdersBlotter plan={plan} rows={rows} />
        </Section>
      </Reveal>

      {plan.brief ? (
        <Reveal>
          <Card as="aside" aria-label="Brief" className="text-small text-fg-2">
            <p className="mb-1 text-overline text-fg-3">Brief · written by a language model from this sheet's numbers</p>
            <p className="max-w-[110ch]">{plan.brief}</p>
          </Card>
        </Reveal>
      ) : null}

      <div className="grid gap-3 lg:grid-cols-2 lg:gap-4">
        <Reveal>
          <GateCard plan={plan} />
        </Reveal>
        {sync ? (
          <Reveal delay={0.03}>
            <ImportsCard plan={plan} sync={sync} onOpen={onImport} />
          </Reveal>
        ) : null}
      </div>

      {holdsAnything ? (
        <Section id="shape" title="Shape of the portfolio" description="What the account would look like once every order on the sheet is filled.">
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
        <Caveats plan={plan} />
      </Reveal>
    </>
  )
}

/** Today: the mode, the sheet's checks and the orders, on one page. plan.json is the page; meta.json adds the import. */
export default function TodayPage() {
  const state = useData('plan')
  const meta = useData('meta')
  const file = readyOr(state)
  const plan = file && hasPlan(file) ? file : null
  const rows = useMemo(() => (plan ? buildRows(plan) : []), [plan])
  const sync = readyOr(meta)?.trades_sync
  const { hash } = useLocation()

  // The import sheet: opened by the button, or by a file dropped on (or chosen in) the holdings note.
  const [importOpen, setImportOpen] = useState(false)
  const [picked, setPicked] = useState<File | null>(null)
  const onFile = useCallback((f: File) => {
    setPicked(f)
    setImportOpen(true)
  }, [])
  const onImport = useCallback(() => {
    setPicked(null)
    setImportOpen(true)
  }, [])

  // Old links to the Plan page (#/plan) arrive as #/#orders: bring the orders into view once they exist.
  const ready = plan !== null
  useEffect(() => {
    if (!ready || hash !== '#orders') return
    document.getElementById('orders')?.scrollIntoView({ block: 'start' })
  }, [ready, hash])

  return (
    <Page
      title="Today"
      description={
        plan
          ? `The sheet for ${fmtWeekday(plan.date)} ${fmtDate(plan.date)}. Research output: the system never places orders.`
          : 'Research output: the system never places orders.'
      }
      // While there are no holdings the drop zone under the status strip is the way in; after that, this button is.
      actions={plan && sync && plan.holdings_file ? <ImportButton onOpen={onImport} /> : undefined}
    >
      <DataBoundary state={state} file="plan" skeleton={<TodaySkeleton />}>
        {(p) =>
          hasPlan(p) ? (
            <Sheet plan={p} rows={rows} sync={sync} onFile={onFile} onImport={onImport} />
          ) : (
            <EmptyState
              variant="card"
              icon={<ClipboardList {...ICON} size={18} />}
              title="No sheet yet"
              body="The server writes the rebalance sheet at 20:15 IST. The mode, the checks and the orders appear here after the first run."
            />
          )
        }
      </DataBoundary>
      {sync ? <ImportSheet open={importOpen} onOpenChange={setImportOpen} sync={sync} file={picked} onFile={setPicked} /> : null}
    </Page>
  )
}
