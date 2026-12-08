import { fmtInt, fmtNum, fmtPct, fmtT } from '@/lib/format'
import type { Tracker, TrackerVariant } from '@/data/types'
import { KpiCard, StaggerGroup } from '@/components/ui'

/**
 * Four headline figures for the current tracker variant. The first three come from the session
 * replay, so they say "Backtest"; the cost floor is a fixed assumption, so it says "Assumed".
 * Labels are short on purpose: label + badge must wrap the same way on all four cards.
 */
export function TrackerKpis({ cur, tracker }: { cur: TrackerVariant | undefined; tracker: Tracker }) {
  const floor = tracker.cost_floor
  const cover = cur && floor > 0 ? cur.tmb / floor : null
  return (
    <StaggerGroup className="grid grid-cols-2 gap-3 lg:grid-cols-4 lg:gap-4">
      <KpiCard
        label="Rank correlation"
        caveat="Backtest"
        value={fmtNum(cur?.ic, 3)}
        sub={cur ? <>IC, {fmtT(cur.ic_t)}. 0 would mean no skill</> : 'No records yet'}
      />
      <KpiCard
        label="Days above zero"
        caveat="Backtest"
        value={fmtPct(cur?.ic_pos_share, { digits: 0 })}
        sub={cur ? <>Days with IC above 0, of {fmtInt(cur.days)} sessions</> : 'No records yet'}
      />
      <KpiCard
        label="Daily spread"
        caveat="Backtest"
        value={fmtPct(cur?.tmb, { digits: 2, signed: true })}
        sub={cur ? <>Top fifth minus bottom fifth, {fmtT(cur.tmb_t)}, before costs</> : 'No records yet'}
      />
      <KpiCard
        label="Round-trip cost"
        caveat="Assumed"
        tone={cover !== null && cover < 1 ? 'warn' : undefined}
        value={fmtPct(floor, { digits: 2 })}
        sub={cover !== null ? <>The cost floor. The spread covers {fmtPct(cover, { digits: 0 })} of it</> : 'The cost floor'}
      />
    </StaggerGroup>
  )
}
