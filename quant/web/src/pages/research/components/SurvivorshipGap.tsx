import { fmtInt, fmtPct } from '@/lib/format'
import type { SurvivorshipYear } from '@/data/types'
import { ChartCard, fmtAxisPct } from '@/components/charts'
import { ColumnChart } from '@/components/charts/recharts'
import { EmptyState } from '@/components/ui'
import { useIsLg } from '@/lib/useMediaQuery'

const pct0 = (v: number) => fmtPct(v, { digits: 0 })

/** Share of each year's 100 most traded stocks that today's list does not contain. */
export function SurvivorshipGap({ years }: { years: SurvivorshipYear[] }) {
  const desktop = useIsLg()
  if (years.length === 0) {
    return <EmptyState variant="card" title="No survivorship measurement yet" body="research.json has no survivorship rows." />
  }
  const first = years[0]
  const last = years[years.length - 1]
  const low = years.reduce((m, y) => (y.share_missing < m.share_missing ? y : m), first)
  const high = years.reduce((m, y) => (y.share_missing > m.share_missing ? y : m), first)
  const hi = Math.max(0.5, Math.ceil(high.share_missing * 10) / 10)
  const examples = first === last ? [first] : [first, last]
  // Year ticks counted back from the latest year, so the last column is always labelled.
  const step = desktop ? 2 : 3
  const xTicks = years.filter((_, i) => (years.length - 1 - i) % step === 0).map((y) => String(y.year))

  return (
    <ChartCard
      className="h-full"
      title="Stocks missing from the backtest"
      subtitle="Share of each year's 100 most traded stocks that today's list does not contain."
      summary={
        `In ${first.year}, ${pct0(first.share_missing)} of the stocks that were among the 100 most traded are not in today's list. ` +
        `The gap was smallest in ${low.year} at ${pct0(low.share_missing)} and is ${pct0(last.share_missing)} in ${last.year}.`
      }
      caption={
        <>
          In the early years the missing stocks are merged, delisted or faded companies: that is the survivorship that flatters every
          backtest on today's list. In the latest years they are mostly recent listings the hand-made list has not added yet.
        </>
      }
      table={{
        columns: [
          { key: 'year', label: 'Year', format: (v) => String(v) },
          { key: 'top100_ever', label: 'In the top 100 that year', format: (v) => fmtInt(v as number) },
          { key: 'missing', label: 'Missing today', format: (v) => fmtInt(v as number) },
          { key: 'share_missing', label: 'Share missing', format: (v) => pct0(v as number) },
          { key: 'examples', label: 'Examples' },
        ],
        rows: years.map((y) => ({ year: y.year, top100_ever: y.top100_ever, missing: y.missing, share_missing: y.share_missing, examples: y.examples })),
      }}
    >
      <ColumnChart
        height={292}
        data={years.map((y) => ({ ...y, year: String(y.year) }))}
        xKey="year"
        xTicks={xTicks}
        series={[{ key: 'share_missing', label: 'Share missing', color: 'var(--chart-muted)' }]}
        yFormat={fmtAxisPct}
        yDomain={[0, hi]}
        tooltipFormat={pct0}
        labelLastAndExtremes
        tooltipFooter={(row) => (
          <>
            {String(row.missing)} of the {String(row.top100_ever)} stocks that were in the top 100 during {String(row.year)} are not in
            today's list
            <br />
            <span className="text-fg-3">e.g. {String(row.examples)}</span>
          </>
        )}
      />
      <dl className="mt-4 grid gap-x-6 gap-y-3 border-t border-line-subtle pt-3.5 sm:grid-cols-2">
        {examples.map((y) => (
          <div key={y.year} className="min-w-0">
            <dt className="text-[12px] leading-4 text-fg-3">
              <span className="font-mono font-medium text-fg-1">{y.year}</span>
              <span className="mx-1.5 text-fg-disabled">·</span>
              {fmtInt(y.missing)} of {fmtInt(y.top100_ever)} missing, for example
            </dt>
            <dd className="mt-1 font-mono text-[12px] leading-[18px] text-fg-2">{y.examples}</dd>
          </div>
        ))}
      </dl>
    </ChartCard>
  )
}
