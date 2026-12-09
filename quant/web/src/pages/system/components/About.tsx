import { cn } from '@/lib/cn'
import { fmtInt } from '@/lib/format'
import type { Meta, Universe } from '@/data/types'
import { HONESTY_COPY, HonestyNote, TierBadge } from '@/components/domain'
import { Card } from '@/components/ui'
import { ICON, ShieldCheck } from '@/components/ui/icons'

/** What this is, the disclaimer in full and the honesty notes. */
export function About({ meta, className }: { meta: Meta | undefined; className?: string }) {
  // Undefined meta (loading or missing) falls back to the fixed disclaimer.
  return (
    <Card className={cn('flex flex-col gap-5', className)}>
      <div>
        <p className="text-overline text-fg-3">{meta?.market ?? 'NSE India'}</p>
        <h3 className="mt-1 text-h2 text-fg-1">{meta?.name ?? 'quantmodel'}</h3>
        <p className="mt-3 flex items-start gap-2.5 text-body text-fg-1">
          <ShieldCheck {...ICON} className="mt-[3px] shrink-0 text-fg-3" />
          <span>{meta?.disclaimer ?? HONESTY_COPY['not-advice']}</span>
        </p>
      </div>

      <div>
        <h4 className="text-h3 text-fg-1">What every number carries</h4>
        <div className="mt-2.5 flex flex-col gap-2">
          <HonestyNote kind="mode" />
          <HonestyNote kind="backtest" />
          <HonestyNote kind="survivorship" />
          <HonestyNote kind="momentum" />
          <HonestyNote kind="intraday" />
        </div>
      </div>

    </Card>
  )
}

/** How to read the rank, and the tier and z behind it (with the tier scale itself as the key). */
export function ReadingScores({ universe, className }: { universe: Universe | undefined; className?: string }) {
  const eligible = universe ? universe.stocks.filter((s) => s.eligible).length : null
  const others = universe && eligible !== null ? universe.stocks.length - eligible : null
  return (
    <Card className={className}>
      <h3 className="text-h3 text-fg-1">How to read a rank</h3>
      <div className="mt-1.5 flex flex-col gap-3.5">
        <p className="max-w-[72ch] text-small text-fg-2">
          The rank is the model's order among the {eligible !== null ? fmtInt(eligible) : '100'} most traded stocks: 1 is its favourite,
          and "top 10%" is the best tenth. Behind it are a tier (the same tenths, 10 is best) and z, the score in standard deviations
          from the average of those stocks after size is taken out. Both are in a row's detail on the Universe page.
          {others !== null && others > 0 ? ` The other ${fmtInt(others)} stocks are tracked but cannot enter the plan.` : ''}
        </p>
        {/* On the narrowest phones the ten swatches share the row's width instead of pushing past it. */}
        <div className="flex items-center gap-2 text-[12px] leading-4 text-fg-3">
          <span>Worst</span>
          <span className="flex min-w-0 flex-1 gap-1 sm:flex-none">
            {[1, 2, 3, 4, 5, 6, 7, 8, 9, 10].map((t) => (
              <TierBadge key={t} tier={t} className="w-auto! min-w-0 max-w-7 flex-1 sm:w-7! sm:flex-none" />
            ))}
          </span>
          <span>Best</span>
        </div>
      </div>
    </Card>
  )
}
