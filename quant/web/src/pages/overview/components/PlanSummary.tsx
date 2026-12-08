import { fmtINR, fmtPct, fmtOrdinal } from '@/lib/format'
import { countBy, sum } from '@/lib/stats'
import { bare } from '@/lib/ticker'
import { ACTION_ORDER } from '@/data/constants'
import type { Plan } from '@/data/types'
import { Badge, Callout, Card, CardHeader, Delta, KpiCard, Meter, StaggerGroup } from '@/components/ui'
import { Check, ICON, ICON_SM, Layers, ShieldCheck, TriangleAlert, Wallet } from '@/components/ui/icons'
import type { Tone } from '@/components/ui'
import { cn } from '@/lib/cn'

// ---------------------------------------------------------------- Empty-account note
export function AssumedAccountNote({ plan }: { plan: Plan }) {
  if (plan.holdings_file) return null
  return (
    <Callout tone="neutral">
      <span className="text-fg-1">No holdings.json yet:</span> an empty account of{' '}
      <span className="tnum text-fg-1">{fmtINR(plan.nav)}</span> is assumed. Every order below is a first build from cash.
    </Callout>
  )
}

// ---------------------------------------------------------------- KPI row
const ACTION_WORD: Record<string, string> = { BUY: 'buy', ADD: 'add', TRIM: 'trim', SELL: 'sell' }

export function KpiRow({ plan }: { plan: Plan }) {
  const live = plan.orders.filter((o) => o.qty !== 0)
  const byAction = countBy(live, (o) => o.action)
  const actionLine = ACTION_ORDER.filter((a) => a !== 'HOLD' && byAction.has(a))
    .map((a) => `${byAction.get(a)} ${ACTION_WORD[a]}`)
    .join(' · ')
  const cost = sum(live.map((o) => o.est_cost))
  const positions = plan.orders.filter((o) => o.target_qty > 0).length
  const largest = plan.guardrails.find((g) => g.metric === 'Largest stock')?.value
  const passed = plan.guardrails.filter((g) => g.pass).length
  const failing = plan.guardrails.filter((g) => !g.pass).map((g) => g.metric)
  const allPass = failing.length === 0

  return (
    <StaggerGroup className="grid grid-cols-2 gap-3 lg:grid-cols-4 lg:gap-4">
      <KpiCard
        label="Account"
        value={fmtINR(plan.nav)}
        sub={<>Cash <span className="tnum text-fg-1">{fmtINR(plan.cash)}</span></>}
        caveat={plan.holdings_file ? undefined : 'Assumed'}
        icon={<Wallet {...ICON} />}
      />
      <KpiCard
        label="Orders today"
        value={live.length}
        sub={
          live.length > 0 ? (
            <>
              {actionLine}
              <span className="text-fg-3"> · </span>est. cost <span className="tnum text-fg-1">{fmtINR(cost)}</span>
            </>
          ) : (
            'Nothing to place'
          )
        }
        to="/plan"
      />
      <KpiCard
        label="Positions after orders"
        value={positions}
        sub={largest ? <>Largest {largest}</> : undefined}
        icon={<Layers {...ICON} />}
      />
      <KpiCard
        label="Guardrails"
        value={
          plan.guardrails.length > 0 ? (
            <>
              {passed}
              <span className="text-fg-3"> of {plan.guardrails.length}</span>
            </>
          ) : (
            '—'
          )
        }
        tone={plan.guardrails.length === 0 ? undefined : allPass ? 'pos' : 'warn'}
        sub={plan.guardrails.length === 0 ? 'No audit in this sheet' : allPass ? 'All pass' : `Check: ${failing.join(', ')}`}
        icon={allPass ? <ShieldCheck {...ICON} /> : <TriangleAlert {...ICON} />}
      />
    </StaggerGroup>
  )
}

// ---------------------------------------------------------------- Market regime
export function RegimeCard({ plan }: { plan: Plan }) {
  const r = plan.regime
  return (
    <Card className="h-full">
      <CardHeader title="Market regime" description="What the crash guard is looking at." as="h2" />
      <ul className="flex flex-col">
        <li className="flex items-baseline justify-between gap-4 border-b border-line-subtle pb-3">
          <span className="text-small text-fg-2">NIFTY vs 200-day average</span>
          <span className="text-h3"><Delta value={r.nifty_vs_200d} format="pct" /></span>
        </li>
        <li className="border-b border-line-subtle py-3">
          <div className="flex items-baseline justify-between gap-4">
            <span className="text-small text-fg-2">20-day volatility</span>
            <span className="tnum text-h3 text-fg-1">{fmtPct(r.vol_20d)}</span>
          </div>
          <Meter
            bare
            className="mt-2"
            tone="neutral"
            value={r.vol_pctile_3y}
            label="Volatility percentile over 3 years"
            valueLabel={`${fmtOrdinal(r.vol_pctile_3y * 100)} percentile of 3 years`}
          />
          <p className="mt-1.5 text-[12.5px] leading-[18px] text-fg-3">{fmtOrdinal(r.vol_pctile_3y * 100)} percentile of 3 years</p>
        </li>
        <li className="border-b border-line-subtle py-3">
          <div className="flex items-baseline justify-between gap-4">
            <span className="text-small text-fg-2">Stocks above their 50-day average</span>
            <span className="tnum text-h3 text-fg-1">{fmtPct(r.breadth_50d, { digits: 0 })}</span>
          </div>
          <Meter
            bare
            className="mt-2"
            tone="neutral"
            value={r.breadth_50d}
            marker={0.5}
            label="Market breadth"
            valueLabel={`${fmtPct(r.breadth_50d, { digits: 0 })} of stocks above their 50-day average`}
          />
          <p className="mt-1.5 text-[12.5px] leading-[18px] text-fg-3">Breadth; the tick marks half the market</p>
        </li>
        <li className="flex items-center justify-between gap-4 pt-3">
          <span className="text-small text-fg-2">Crash-risk state</span>
          <span>
            {r.crash_state ? (
              <Badge tone="warn" size="md" icon={<TriangleAlert {...ICON_SM} />}>On</Badge>
            ) : (
              <Badge tone="neutral" size="md" icon={<Check {...ICON_SM} strokeWidth={2.25} />}>Off</Badge>
            )}
          </span>
        </li>
      </ul>
    </Card>
  )
}

// ---------------------------------------------------------------- Data checks
interface CheckRow { label: string; text: string; tone: Tone }

function buildChecks(plan: Plan): CheckRow[] {
  const c = plan.checks
  const k = plan.coefficients
  const bandCount = Object.keys(c.bands).length
  const survCount = c.surveillance ? Object.keys(c.surveillance).length : 0
  return [
    c.missing.length === 0
      ? { label: 'Closes', text: 'All eligible stocks have a close', tone: 'pos' }
      : { label: 'Closes', text: `${c.missing.length} missing: ${c.missing.slice(0, 5).map(bare).join(', ')}`, tone: 'warn' },
    c.nse_checked
      ? { label: 'NSE cross-check', text: `Max difference ${fmtPct(c.max_diff, { digits: 2 })}; ${c.mismatch.length} excluded`, tone: 'pos' }
      : { label: 'NSE cross-check', text: 'NSE bhavcopy not available yet (cross-check not done)', tone: 'warn' },
    c.surveillance === null
      ? { label: 'Surveillance', text: 'Lists not reachable', tone: 'warn' }
      : { label: 'Surveillance', text: `${survCount} under ASM/GSM`, tone: 'pos' },
    { label: 'Price bands', text: `${bandCount} on a 2% or 5% price band`, tone: 'pos' },
    k.flips === null
      ? { label: 'Model stability', text: 'First run: nothing to compare yet', tone: 'neutral' }
      : {
          label: 'Model stability',
          text: `${fmtPct(k.flips, { digits: 0 })} of the main coefficients changed sign; size ratio ${k.norm_ratio === null ? '—' : k.norm_ratio.toFixed(2)}`,
          tone: k.alert ? 'neg' : 'pos',
        },
  ]
}

const CHECK_STYLE: Record<Tone, { box: string; word: string }> = {
  pos: { box: 'bg-pos-soft text-pos', word: 'Pass' },
  warn: { box: 'bg-warn-soft text-warn', word: 'Check' },
  neg: { box: 'bg-neg-soft text-neg', word: 'Alert' },
  neutral: { box: 'bg-neutral-soft text-fg-3', word: 'Not yet' },
  accent: { box: 'bg-accent-soft text-accent-fg', word: 'Note' },
}

export function DataChecksCard({ plan }: { plan: Plan }) {
  const rows = buildChecks(plan)
  const ok = rows.filter((r) => r.tone === 'pos').length
  return (
    <Card className="flex h-full flex-col">
      <CardHeader
        title="Data checks"
        description="Run before the sheet is written. A failed check pauses the plan."
        as="h2"
        actions={<span className="tnum whitespace-nowrap text-small text-fg-3">{ok} of {rows.length} pass</span>}
      />
      <ul className="flex flex-1 flex-col">
        {rows.map((r) => {
          const s = CHECK_STYLE[r.tone]
          return (
            <li key={r.label} className="flex flex-1 items-center gap-3 border-b border-line-subtle py-2.5 last:border-b-0">
              <span className={cn('flex size-5 shrink-0 items-center justify-center rounded-full', s.box)}>
                {r.tone === 'pos' ? <Check {...ICON_SM} size={12} strokeWidth={2.5} /> : r.tone === 'neutral' ? <span aria-hidden className="size-1.5 rounded-full bg-current" /> : <TriangleAlert {...ICON_SM} size={12} />}
                <span className="sr-only">{s.word}:</span>
              </span>
              <div className="grid min-w-0 flex-1 gap-x-4 sm:grid-cols-[9.5rem_1fr]">
                <span className="text-small font-medium text-fg-1">{r.label}</span>
                <span className="text-small text-fg-2">{r.text}</span>
              </div>
            </li>
          )
        })}
      </ul>
    </Card>
  )
}
