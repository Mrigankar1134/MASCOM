import { useState } from 'react'
import { fmtPct } from '@/lib/format'
import { sortBy } from '@/lib/sort'
import { countBy, sum } from '@/lib/stats'
import { sectorLabel } from '@/data/constants'
import type { Plan } from '@/data/types'
import { ChartCard, HBarList } from '@/components/charts'
import { Button, EmptyState } from '@/components/ui'
import { ChevronDown, ChevronUp, ICON_SM } from '@/components/ui/icons'
import type { BlotterRow } from '../lib'
import { RiskBars } from './RiskBars'

const SECTOR_LIMIT = 0.35

/** Ranked single-hue bars with the 35% limit line (no donut: close values compare exactly on a common baseline). */
export function SectorWeights({ plan }: { plan: Plan }) {
  const entries = sortBy(Object.entries(plan.sector_weights), ([, w]) => w, 'desc')
  const held = countBy(plan.orders.filter((o) => o.target_qty > 0), (o) => o.sector)
  const stocks = (s: string) => held.get(s) ?? 0
  const invested = sum(entries.map(([, w]) => w))
  const top = entries[0]
  const cash = Math.max(0, 1 - invested)
  const summary = top
    ? `Largest sector ${sectorLabel(top[0])} at ${fmtPct(top[1])}, ${top[1] <= SECTOR_LIMIT ? 'under' : 'over'} the ${fmtPct(SECTOR_LIMIT, { digits: 0 })} limit.`
    : 'No sector weights: nothing is held after the orders.'
  return (
    <ChartCard
      className="h-full"
      title="Sector weights"
      subtitle="Share of the account once the sheet's orders are filled."
      summary={summary}
      caption={entries.length > 0 ? <>{fmtPct(cash)} stays in cash. No sector may pass {fmtPct(SECTOR_LIMIT, { digits: 0 })}.</> : undefined}
      table={{
        columns: [
          { key: 'sector', label: 'Sector' },
          { key: 'stocks', label: 'Stocks' },
          { key: 'weight', label: 'Weight', format: (v) => fmtPct(v as number) },
          { key: 'room', label: 'Room to limit', format: (v) => fmtPct(v as number) },
        ],
        rows: [
          ...entries.map(([s, w]) => ({ sector: sectorLabel(s), stocks: stocks(s), weight: w, room: SECTOR_LIMIT - w })),
          { sector: 'Cash', stocks: null, weight: cash, room: null },
        ],
      }}
    >
      {entries.length > 0 ? (
        <HBarList
          ariaLabel="Sector weights once the sheet's orders are filled"
          max={0.4}
          refLine={{ value: SECTOR_LIMIT, label: `Limit ${fmtPct(SECTOR_LIMIT, { digits: 0 })}` }}
          rows={entries.map(([s, w], i) => ({
            key: s,
            label: sectorLabel(s),
            sub: `${stocks(s)} ${stocks(s) === 1 ? 'stock' : 'stocks'}`,
            value: w,
            valueLabel: fmtPct(w),
            emphasis: i === 0,
          }))}
        />
      ) : (
        <EmptyState title="Nothing held" body="The account is all cash on this sheet." />
      )}
    </ChartCard>
  )
}

const TOP_N = 12

/** Risk share (bar) against money weight (tick) for every position held after the orders. */
export function RiskVsWeight({ rows }: { rows: BlotterRow[] }) {
  const [all, setAll] = useState(false)
  const held = sortBy(
    rows.filter((r) => r.order.target_qty > 0 && r.risk !== null),
    (r) => r.risk,
    'desc',
  )
  const shown = all ? held : held.slice(0, TOP_N)
  const top = held[0]
  const over = held.filter((r) => (r.risk ?? 0) > r.moneyWeight).length
  const scaleMax = Math.max(0.1, ...held.map((r) => Math.max(r.risk ?? 0, r.moneyWeight)))
  return (
    <ChartCard
      className="h-full"
      title="Risk share vs weight"
      subtitle="Bar: share of portfolio risk. Tick: share of the money. A bar past its tick means the stock carries more risk than its weight."
      summary={
        top
          ? `${top.ticker} carries the largest share of portfolio risk at ${fmtPct(top.risk)} against a weight of ${fmtPct(top.moneyWeight)}. ${over} of ${held.length} positions carry more risk than their weight.`
          : 'No positions are held after the orders, so there is no risk to share out.'
      }
      caption={
        held.length > 0 ? (
          <>
            {over} of {held.length} positions carry more risk than their weight. Risk shares add up to 100%.
          </>
        ) : undefined
      }
      table={{
        columns: [
          { key: 'stock', label: 'Stock' },
          { key: 'sector', label: 'Sector' },
          { key: 'risk', label: 'Risk share', format: (v) => fmtPct(v as number) },
          { key: 'weight', label: 'Weight', format: (v) => fmtPct(v as number) },
          { key: 'gap', label: 'Risk minus weight', format: (v) => fmtPct(v as number, { signed: true }) },
        ],
        rows: held.map((r) => ({
          stock: r.ticker, sector: sectorLabel(r.order.sector), risk: r.risk, weight: r.moneyWeight, gap: (r.risk ?? 0) - r.moneyWeight,
        })),
      }}
    >
      {held.length > 0 ? (
        <>
          <RiskBars rows={shown} max={scaleMax} />
          {held.length > TOP_N ? (
            <Button
              variant="ghost"
              size="sm"
              className="-ml-2.5 mt-2"
              aria-expanded={all}
              onClick={() => setAll((v) => !v)}
              iconRight={all ? <ChevronUp {...ICON_SM} /> : <ChevronDown {...ICON_SM} />}
            >
              {all ? `Show the top ${TOP_N}` : `Show all ${held.length}`}
            </Button>
          ) : null}
        </>
      ) : (
        <EmptyState title="No positions" body="Risk shares appear once the sheet holds at least one stock." />
      )}
    </ChartCard>
  )
}
