import { fmtPct } from '@/lib/format'
import { sectorLabel } from '@/data/constants'
import type { Stock } from '@/data/types'
import { ChartCard, HBarList } from '@/components/charts'
import { EmptyState } from '@/components/ui'
import { bare } from '@/lib/ticker'
import { TOP_TIER, sectorTilts } from '../lib'

/** Where the model's favourites sit: share of each sector's eligible stocks in tiers 8–10. */
export function TopTiersBySector({ stocks }: { stocks: Stock[] }) {
  const tilts = sectorTilts(stocks)
  const lead = tilts[0]
  const none = tilts.filter((t) => t.top === 0)
  const summary = lead
    ? `${sectorLabel(lead.sector)} has the largest share of its eligible stocks in tiers ${TOP_TIER} to 10: ${lead.top} of ${lead.eligible}.` +
      (none.length > 0 ? ` ${none.map((t) => sectorLabel(t.sector)).join(', ')} ${none.length === 1 ? 'has' : 'have'} none.` : '')
    : 'No stock is ranked yet.'
  return (
    <ChartCard
      className="h-full"
      title="Top tiers by sector"
      subtitle={`Share of each sector's eligible stocks in tiers ${TOP_TIER}–10.`}
      summary={summary}
      caption="A tilt, not a recommendation: the optimiser caps any sector at 35%."
      table={{
        columns: [
          { key: 'sector', label: 'Sector' },
          { key: 'top', label: `In tiers ${TOP_TIER}–10` },
          { key: 'eligible', label: 'Eligible' },
          { key: 'share', label: 'Share', format: (v) => fmtPct(v as number, { digits: 0 }) },
        ],
        rows: tilts.map((t) => ({ sector: sectorLabel(t.sector), top: t.top, eligible: t.eligible, share: t.share })),
      }}
    >
      {tilts.length > 0 ? (
        <HBarList
          ariaLabel={`Share of each sector's eligible stocks in tiers ${TOP_TIER} to 10`}
          max={1}
          rows={tilts.map((t) => ({
            key: t.sector,
            label: sectorLabel(t.sector),
            value: t.share,
            valueLabel: `${t.top} of ${t.eligible}`,
          }))}
        />
      ) : (
        <EmptyState title="No ranked stocks" body="Tiers appear once the model has scored the most traded stocks." />
      )}
    </ChartCard>
  )
}

/** The join with today's sheet: how many of each tier's stocks the plan holds after the orders. */
export function PlanByTier({ stocks, inPlan }: { stocks: Stock[]; inPlan: Set<string> }) {
  const tiers = Array.from({ length: 10 }, (_, i) => 10 - i).map((tier) => {
    const members = stocks.filter((s) => s.tier === tier)
    const held = members.filter((s) => inPlan.has(bare(s.ticker))).length
    return { tier, members: members.length, held, share: members.length > 0 ? held / members.length : 0 }
  }).filter((t) => t.members > 0)
  const heldTop = tiers.filter((t) => t.tier >= TOP_TIER).reduce((n, t) => n + t.held, 0)
  const heldAll = tiers.reduce((n, t) => n + t.held, 0)
  const lowest = tiers.filter((t) => t.held > 0).at(-1)
  return (
    <ChartCard
      className="h-full"
      title="The plan by tier"
      subtitle="How many of each tier's stocks the plan holds after today's orders."
      summary={
        heldAll > 0
          ? `${heldTop} of the plan's ${heldAll} ranked holdings are in tiers ${TOP_TIER} to 10; the lowest tier held is ${lowest?.tier}.`
          : 'The plan holds no ranked stock today.'
      }
      caption="Lower tiers are held to balance risk against the equal-weight basket, not because the model likes them."
      table={{
        columns: [
          { key: 'tier', label: 'Tier' },
          { key: 'held', label: 'In plan' },
          { key: 'members', label: 'Stocks in tier' },
        ],
        rows: tiers.map((t) => ({ tier: t.tier, held: t.held, members: t.members })),
      }}
    >
      {tiers.length > 0 ? (
        <HBarList
          ariaLabel="Stocks held by the plan in each tier"
          max={1}
          rows={tiers.map((t) => ({
            key: String(t.tier),
            label: `Tier ${t.tier}`,
            value: t.share,
            valueLabel: `${t.held} of ${t.members}`,
            emphasis: true,
          }))}
        />
      ) : (
        <EmptyState title="No ranked stocks" body="Tiers appear once the model has scored the most traded stocks." />
      )}
    </ChartCard>
  )
}
