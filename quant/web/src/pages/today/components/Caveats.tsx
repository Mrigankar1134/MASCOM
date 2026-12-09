import { Link } from 'react-router'
import { fmtDate, fmtStampIST } from '@/lib/dates'
import { fmtNum, fmtPct } from '@/lib/format'
import { tidy } from '@/lib/text'
import { DEFAULT_ALLOCATION, modeOf } from '@/data/constants'
import type { Plan, TradesSync } from '@/data/types'
import { HonestyNote } from '@/components/domain'
import { Badge, Card, CardHeader } from '@/components/ui'
import { ArrowRight, ICON_SM, X, Check } from '@/components/ui/icons'
import { ImportButton, ImportsBadge, RecentImports } from './Tradebook'

const MoreLink = ({ to, children }: { to: string; children: string }) => (
  <Link to={to} className="tap group inline-flex items-center gap-1 whitespace-nowrap rounded-xs text-small font-medium text-accent-fg hover:underline">
    {children}
    <ArrowRight {...ICON_SM} className="transition-transform duration-[120ms] ease-standard group-hover:translate-x-0.5" />
  </Link>
)

/** Why the orders are paper (or not): the gate, with its two numbers, straight from the sheet. */
export function GateCard({ plan }: { plan: Plan }) {
  const gate = plan.gate
  const research = modeOf(plan.mode) === 'research'
  const allocation = plan.default_allocation?.trim() || DEFAULT_ALLOCATION
  const max = gate ? Math.max(gate.engine_after_tax, gate.gate_after_tax, 0.0001) : 1
  const rows = gate
    ? [
        { label: "The engine's plan", value: gate.engine_after_tax, cls: 'bg-accent' },
        { label: 'Momentum 30 fund', value: gate.gate_after_tax, cls: 'bg-chart-muted' },
      ]
    : []
  return (
    <Card className="flex h-full flex-col">
      <CardHeader
        as="h2"
        title={research ? 'Why the orders are paper only' : 'The gate the engine passed'}
        description={gate?.name ? `The gate: ${gate.name.charAt(0).toLowerCase() + gate.name.slice(1)}.` : undefined}
        badge={
          gate ? (
            gate.passed
              ? <Badge tone="pos" icon={<Check {...ICON_SM} size={12} strokeWidth={2.25} />}>Passed</Badge>
              : <Badge tone="warn" icon={<X {...ICON_SM} size={12} strokeWidth={2.25} />}>Not passed</Badge>
          ) : undefined
        }
        className="mb-3"
      />
      {gate ? (
        <>
          <ul className="flex flex-col gap-2.5" aria-label="After-tax return a year">
            {rows.map((r) => (
              <li key={r.label} className="grid grid-cols-[minmax(0,9.5rem)_minmax(0,1fr)_4.5rem] items-center gap-3">
                <span className="text-small text-fg-1">{r.label}</span>
                <span aria-hidden className="relative h-3.5">
                  <span className="absolute inset-y-0 left-0 w-px bg-chart-axis" />
                  <span className={`absolute left-0 top-1/2 h-2 -translate-y-1/2 rounded-r-[4px] ${r.cls}`} style={{ width: `${Math.max(0, r.value / max) * 100}%`, minWidth: 2 }} />
                </span>
                <span className="tnum text-right text-[15px] font-semibold leading-5 text-fg-1">{fmtPct(r.value)}</span>
              </li>
            ))}
          </ul>
          <p className="mt-3 text-small text-fg-2">
            A year, after tax, on NSE's point-in-time universe (delisted companies included)
            {gate.period[0] && gate.period[1] ? <>, {fmtDate(gate.period[0])} – {fmtDate(gate.period[1])}</> : null}. The engine is{' '}
            <span className="tnum text-fg-1">{fmtNum(Math.abs(gate.engine_after_tax - gate.gate_after_tax) * 100, 1)} pts</span> a year{' '}
            {gate.engine_after_tax < gate.gate_after_tax ? 'behind' : 'ahead of'} the fund.
          </p>
        </>
      ) : (
        <p className="text-small text-fg-2">{plan.mode_reason?.trim() ? tidy(plan.mode_reason) : 'This sheet does not carry the gate numbers yet.'}</p>
      )}
      {research ? (
        <p className="mt-2 text-small text-fg-2">
          Until the engine passes, the default allocation is a <span className="text-fg-1">{allocation}</span>. The live record, not a
          backtest, is the test that matters.
        </p>
      ) : null}
      <div className="mt-auto flex justify-end pt-3">
        <MoreLink to="/evidence">See the evidence</MoreLink>
      </div>
    </Card>
  )
}

/** Holdings and imports: what the sheet works against, and the last few tradebooks the server took. */
export function ImportsCard({ plan, sync, onOpen }: { plan: Plan; sync: TradesSync; onOpen: () => void }) {
  return (
    <Card className="flex h-full flex-col">
      <CardHeader
        as="h2"
        title="Recent imports"
        description={
          plan.holdings_file
            ? 'The sheet works from your imported holdings.'
            : 'No holdings are synced yet: the sheet assumes an empty account.'
        }
        badge={<ImportsBadge recent={sync.recent} />}
        actions={<ImportButton onOpen={onOpen} />}
        className="mb-3"
      />
      <RecentImports recent={sync.recent} max={4} />
      <p className="mt-auto pt-3 text-[12.5px] leading-[18px] text-fg-3">
        A tradebook is applied {sync.applied ? sync.applied.split(';')[0].trim() : 'within minutes'}. Files also arrive from the server's S3 folder.
      </p>
    </Card>
  )
}

const POINTS = [
  'Prices are last closes and quantities are whole shares. Costs and tax are estimates, not quotes.',
  'Limits are computed from the last close. A stock that gaps at the open can leave its band; the Action column carries the intraday tracker’s latest read.',
  'A low-ranked stock on the sheet is there to balance risk against the equal-weight basket, not because the model likes it.',
]

/** The honesty layer for the sheet: what the numbers are, and what they are not. */
export function Caveats({ plan }: { plan: Plan }) {
  const research = modeOf(plan.mode) === 'research'
  return (
    <Card as="section" aria-labelledby="sheet-caveats" className="flex flex-col gap-4">
      <div>
        <h2 id="sheet-caveats" className="text-h3 text-fg-1">How to read this sheet</h2>
        <ul className="mt-2 flex list-disc flex-col gap-1.5 pl-5 text-small text-fg-2 marker:text-fg-disabled">
          {research ? (
            <li className="max-w-[88ch]">
              The engine is in research mode: its orders are recorded on paper so its record can be measured. They are not a
              recommendation to buy or sell.
            </li>
          ) : null}
          {POINTS.map((p) => (
            <li key={p} className="max-w-[88ch]">{p}</li>
          ))}
        </ul>
      </div>
      <HonestyNote kind="not-advice" />
      <p className="text-[12.5px] leading-[18px] text-fg-3">
        Source: {plan.source || 'rebalance sheet'} · built <span className="tnum">{fmtStampIST(plan.generated_at)}</span>
      </p>
    </Card>
  )
}
