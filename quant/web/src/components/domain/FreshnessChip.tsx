import { cn } from '@/lib/cn'
import { ageHours, fmtAge, fmtStampIST, fmtStampShortIST } from '@/lib/dates'
import { useNow } from '@/lib/useNow'
import { FRESH_HOURS, STALE_HOURS } from '@/data/constants'
import { Clock, ICON_SM, TriangleAlert } from '@/components/ui/icons'
import { Tooltip } from '@/components/ui/Tooltip'

export interface FreshnessChipProps { stamp: string; label?: string; className?: string }

export type Freshness = 'fresh' | 'old' | 'stale'
export function freshnessOf(stamp: string, now: Date = new Date()): Freshness {
  const h = ageHours(stamp, now)
  if (Number.isNaN(h) || h > STALE_HOURS) return 'stale'
  return h > FRESH_HOURS ? 'old' : 'fresh'
}

/** "Data 9 Dec, 02:28 IST" with a tone from its age: none ≤ 30 h, "over a day old" ≤ 78 h, "stale" beyond. */
export function FreshnessChip({ stamp, label = 'Data', className }: FreshnessChipProps) {
  const now = useNow()
  const state = freshnessOf(stamp, now)
  const note = state === 'fresh' ? null : state === 'old' ? 'over a day old' : 'stale'
  return (
    <Tooltip
      content={
        <span className="flex flex-col gap-0.5">
          <span>Built {fmtStampIST(stamp)}</span>
          <span className="text-fg-2">{fmtAge(stamp, now)}. Rebuilt daily at 20:40 IST.</span>
        </span>
      }
    >
      <span
        tabIndex={0}
        className={cn(
          'inline-flex h-7 shrink-0 cursor-default items-center gap-1.5 whitespace-nowrap rounded-full border border-line-subtle px-2.5 text-[12.5px] text-fg-2',
          state === 'stale' && 'border-transparent bg-warn-soft text-fg-1',
          className,
        )}
      >
        {state === 'stale' ? <TriangleAlert {...ICON_SM} className="text-warn" /> : <Clock {...ICON_SM} className="text-fg-3" />}
        <span>
          {label} <span className="tnum text-fg-1">{fmtStampShortIST(stamp)}</span>
          {note ? <span className={state === 'stale' ? 'text-fg-1' : 'text-fg-3'}> · {note}</span> : null}
        </span>
      </span>
    </Tooltip>
  )
}
