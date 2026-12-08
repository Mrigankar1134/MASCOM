import { fmtMonth } from '@/lib/dates'
import { fmtInt } from '@/lib/format'
import { sum } from '@/lib/stats'
import { EVENT_CLASS_META } from '@/data/constants'
import type { EventClass } from '@/data/types'
import { ChartCard, ChartLegend } from '@/components/charts'
import { ColumnChart } from '@/components/charts/recharts'
import { EmptyState } from '@/components/ui'
import { ChartLine, ICON } from '@/components/ui/icons'
import { monthShort, type MonthRow } from '../lib'

/** Bottom → top. Red and amber are never stacked with these: they get their own rows below. */
const ROUTINE: EventClass[] = ['MATERIAL', 'EARNINGS', 'CATALYST_POS']
const RARE: EventClass[] = ['HARD_VETO', 'CATALYST_NEG']
/** One y-axis width for all three charts, so a month sits at the same x in each. */
const Y_AXIS = 40

const series = (c: EventClass) => ({ key: c, label: EVENT_CLASS_META[c].label, color: EVENT_CLASS_META[c].color })
const januaries = (rows: MonthRow[]) => rows.filter((m) => m.month.endsWith('-01')).map((m) => m.month)
const year = (m: string) => m.slice(0, 4)

export function NoMonthlyHistory() {
  return (
    <EmptyState
      variant="card"
      icon={<ChartLine {...ICON} size={18} />}
      title="No monthly history yet"
      body="Counts per month appear once the filings ledger has been backfilled and the site data rebuilt."
    />
  )
}

/** Routine volume: material, earnings and positive catalysts stacked per month; the month in progress is marked. */
export function RoutineVolumeChart({ rows }: { rows: MonthRow[] }) {
  const first = rows[0]?.month
  const last = rows[rows.length - 1]?.month
  const totals = rows.map((r) => sum(ROUTINE.map((c) => r[c])))
  // The busiest finished month, for the summary sentence.
  let peak = 0
  totals.forEach((v, i) => {
    if (i < rows.length - 1 && v > totals[peak]) peak = i
  })

  return (
    <ChartCard
      title="Material filings per month"
      subtitle="Earnings seasons are the quarterly peaks."
      height={280}
      legend={
        <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-1.5">
          <ChartLegend items={[...ROUTINE].reverse().map((c) => ({ ...series(c), shape: 'rect' as const }))} />
          {/* The month in progress is drawn lighter; this key says so without covering the columns. */}
          <p className="flex items-center gap-1.5 text-[12.5px] leading-4 text-fg-2">
            <span aria-hidden className="flex h-2.5 w-2.5 shrink-0 flex-col gap-px overflow-hidden rounded-[2px] opacity-55">
              {[...ROUTINE].reverse().map((c) => (
                <span key={c} className="flex-1" style={{ background: EVENT_CLASS_META[c].color }} />
              ))}
            </span>
            Lighter column: {last ? monthShort(last) : 'last month'} to date
          </p>
        </div>
      }
      summary={`Material filings per month from ${fmtMonth(first)} to ${fmtMonth(last)}, stacked by class. The busiest month was ${fmtMonth(rows[peak]?.month)} with ${fmtInt(totals[peak])}; ${fmtMonth(last)} is the month so far with ${fmtInt(totals[totals.length - 1])}.`}
      caption={`Counted in the month a filing was published. ${fmtMonth(last)} is the month to date, drawn lighter. Hard vetoes and negative catalysts are too rare for this scale; they are shown separately below.`}
      table={{
        columns: [
          { key: 'month', label: 'Month', format: (v) => (String(v) === last ? `${fmtMonth(String(v))} (to date)` : fmtMonth(String(v))) },
          ...ROUTINE.map((c) => ({ key: c, label: EVENT_CLASS_META[c].label })),
          { key: 'total', label: 'Total' },
        ],
        rows: rows.map((r, i) => ({ month: r.month, MATERIAL: r.MATERIAL, EARNINGS: r.EARNINGS, CATALYST_POS: r.CATALYST_POS, total: totals[i] })),
      }}
    >
      <ColumnChart
        height={280}
        data={rows}
        xKey="month"
        stacked
        series={ROUTINE.map(series)}
        yFormat={(v) => fmtInt(v)}
        yAxisWidth={Y_AXIS}
        xTicks={januaries(rows)}
        xFormat={year}
        tooltipLabelFormat={(m) => (m === last ? `${fmtMonth(m)}, to date` : fmtMonth(m))}
        tooltipFooter={(row) => <>Total {fmtInt(sum(ROUTINE.map((c) => Number(row[c] ?? 0))))}</>}
        highlightX={last}
      />
    </ChartCard>
  )
}

/** The two risk-relevant classes as small multiples on one shared scale: never stacked together. */
export function RareClassesChart({ rows }: { rows: MonthRow[] }) {
  const first = rows[0]?.month
  const last = rows[rows.length - 1]?.month
  const total = (c: EventClass) => sum(rows.map((r) => r[c]))
  const top = Math.max(4, ...rows.map((r) => Math.max(r.HARD_VETO, r.CATALYST_NEG)))
  const yMax = top % 2 === 0 ? top : top + 1
  const months = (c: EventClass) => rows.filter((r) => r[c] > 0).length

  return (
    <ChartCard
      title="The rare ones"
      subtitle={`Hard vetoes and negative catalysts per month: ${fmtInt(total('HARD_VETO'))} and ${fmtInt(total('CATALYST_NEG'))} since ${first ? year(first) : 'the start'}.`}
      summary={`Hard vetoes and negative catalysts per month from ${fmtMonth(first)} to ${fmtMonth(last)}. ${fmtInt(total('HARD_VETO'))} hard vetoes fell in ${fmtInt(months('HARD_VETO'))} of ${fmtInt(rows.length)} months and ${fmtInt(total('CATALYST_NEG'))} negative catalysts in ${fmtInt(months('CATALYST_NEG'))}; no month had more than ${fmtInt(Math.max(...rows.map((r) => Math.max(r.HARD_VETO, r.CATALYST_NEG))))} of either.`}
      caption={`Both rows share one scale (0 to ${fmtInt(yMax)}) and the same months as the chart above. Most months have none. ${fmtMonth(last)} is the month to date.`}
      table={{
        columns: [
          { key: 'month', label: 'Month', format: (v) => (String(v) === last ? `${fmtMonth(String(v))} (to date)` : fmtMonth(String(v))) },
          ...RARE.map((c) => ({ key: c, label: EVENT_CLASS_META[c].label })),
        ],
        rows: rows.map((r) => ({ month: r.month, HARD_VETO: r.HARD_VETO, CATALYST_NEG: r.CATALYST_NEG })),
      }}
    >
      <div className="flex flex-col">
        {RARE.map((c, i) => {
          const m = EVENT_CLASS_META[c]
          const Icon = m.icon
          const lastRow = i === RARE.length - 1
          return (
            <div key={c}>
              <p className="mb-1 flex items-center gap-1.5 text-[12.5px] leading-5 text-fg-2">
                <span aria-hidden className="size-2.5 shrink-0 rounded-[2px]" style={{ background: m.color }} />
                <Icon aria-hidden size={13} strokeWidth={1.75} className="shrink-0 text-fg-3" />
                <span className="font-medium text-fg-1">{m.label}</span>
                <span className="text-fg-3">
                  <span className="tnum text-fg-2">{fmtInt(total(c))}</span> in {fmtInt(months(c))} {months(c) === 1 ? 'month' : 'months'}
                </span>
              </p>
              <ColumnChart
                height={100}
                data={rows}
                xKey="month"
                series={[series(c)]}
                yFormat={(v) => fmtInt(v)}
                yAxisWidth={Y_AXIS}
                yDomain={[0, yMax]}
                yTicks={[0, yMax / 2, yMax]}
                xTicks={januaries(rows)}
                // Both rows keep their baseline; only the lower one prints the years they share.
                xFormat={lastRow ? year : () => ''}
                tooltipLabelFormat={(mo) => (mo === last ? `${fmtMonth(mo)}, to date` : fmtMonth(mo))}
                highlightX={last}
              />
            </div>
          )
        })}
      </div>
    </ChartCard>
  )
}
