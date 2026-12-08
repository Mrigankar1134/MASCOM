import { Link } from 'react-router'
import { fmtStampIST } from '@/lib/dates'
import { fmtINR } from '@/lib/format'
import type { Plan } from '@/data/types'
import { HonestyNote } from '@/components/domain'
import { Callout, Card } from '@/components/ui'
import { ArrowRight, ICON_SM } from '@/components/ui/icons'

/** Shown when the sheet had no holdings file to work against. */
export function AssumedAccountNote({ plan }: { plan: Plan }) {
  if (plan.holdings_file) return null
  return (
    <Callout tone="neutral">
      <span className="text-fg-1">No holdings.json yet:</span> an empty account of{' '}
      <span className="tnum text-fg-1">{fmtINR(plan.nav)}</span> is assumed, so every order is a first build from cash.
      Save your real positions and the sheet switches to adds, trims and tax notes.
    </Callout>
  )
}

const POINTS = [
  'Prices are last closes and quantities are whole shares. Costs and tax are estimates, not quotes.',
  "Tiers are deciles of the model's score among the 100 most traded stocks (10 = best). A low tier in the plan is there to balance risk, not because the model likes it.",
  'Limits are computed from the last close. A stock that gaps at the open can leave its band; check before you send the order.',
]

/** The honesty layer for the sheet: what the numbers are, and what they are not. */
export function Caveats({ plan }: { plan: Plan }) {
  return (
    <Card as="section" aria-labelledby="plan-caveats" className="flex flex-col gap-4">
      <div>
        <h2 id="plan-caveats" className="text-h3 text-fg-1">Before you trade</h2>
        <ul className="mt-2 flex list-disc flex-col gap-1.5 pl-5 text-small text-fg-2 marker:text-fg-disabled">
          {POINTS.map((p) => (
            <li key={p} className="max-w-[88ch]">{p}</li>
          ))}
          <li className="max-w-[88ch]">
            The backtest did not show this plan clearly beating a NIFTY 200 Momentum 30 index fund after tax. The live
            scorecard, not the backtest, is the test that matters.{' '}
            <Link to="/performance" className="tap group inline-flex items-center gap-1 whitespace-nowrap rounded-xs font-medium text-accent-fg hover:underline">
              See the evidence
              <ArrowRight {...ICON_SM} className="transition-transform duration-[120ms] ease-standard group-hover:translate-x-0.5" />
            </Link>
          </li>
        </ul>
      </div>
      <HonestyNote kind="not-advice" />
      <p className="text-[12.5px] leading-[18px] text-fg-3">
        Source: {plan.source || 'rebalance sheet'} · built <span className="tnum">{fmtStampIST(plan.generated_at)}</span>
      </p>
    </Card>
  )
}
