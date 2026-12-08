import { fmtInt, fmtPct } from '@/lib/format'
import type { News } from '@/data/types'
import { KpiCard, StaggerGroup } from '@/components/ui'
import { ICON, Layers, Newspaper, OctagonAlert, Wallet } from '@/components/ui/icons'
import type { FeedItem } from '../lib'

export interface NewsKpisProps {
  news: News
  items: FeedItem[]
  /** False when plan.json is missing or has no sheet. */
  planKnown: boolean
  windowDays: number | null
}

function listTickers(tickers: string[], max = 4): string {
  const head = tickers.slice(0, max).join(', ')
  return tickers.length > max ? `${head} +${tickers.length - max}` : head
}

/** The four headline counts: everything read, what was material, what touches the plan, what blocks adding. */
export function NewsKpis({ news, items, planKnown, windowDays }: NewsKpisProps) {
  const since = news.monthly[0]?.month.slice(0, 4) ?? null
  const total = news.total_filings ?? null
  const material = news.material ?? null
  const share = total && material !== null ? material / total : null
  const win = windowDays ? ` · ${windowDays} days` : ''
  const none = items.length === 0

  const onPlan = items.filter((i) => i.inPlan)
  const planTickers = [...new Set(onPlan.map((i) => i.ticker))]

  const vetoes = items.filter((i) => i.cls === 'HARD_VETO')
  const vetoTickers = [...new Set(vetoes.map((i) => i.ticker))]
  const vetoOnPlan = [...new Set(vetoes.filter((i) => i.inPlan).map((i) => i.ticker))]

  return (
    <StaggerGroup className="grid grid-cols-2 gap-3 lg:grid-cols-4 lg:gap-4">
      <KpiCard
        label={since ? `Filings since ${since}` : 'Filings read'}
        value={fmtInt(total)}
        sub={total === null ? 'No ledger yet' : 'Every NSE announcement in the ledger'}
        icon={<Newspaper {...ICON} />}
      />
      <KpiCard
        label="Material"
        value={fmtInt(material)}
        sub={share === null ? 'Routine notices are dropped' : `${fmtPct(share)} of all filings; routine notices are dropped`}
        icon={<Layers {...ICON} />}
      />
      <KpiCard
        label={`On plan stocks${win}`}
        value={planKnown && !none ? fmtInt(onPlan.length) : fmtInt(null)}
        tone={planKnown && onPlan.length > 0 ? 'accent' : undefined}
        sub={
          none
            ? 'No filings yet'
            : !planKnown
            ? 'Plan not available'
            : onPlan.length === 0
              ? 'No filing touches the plan'
              : <span className="font-mono text-[12px]">{listTickers(planTickers)}</span>
        }
        icon={<Wallet {...ICON} />}
      />
      <KpiCard
        label={`Hard vetoes${win}`}
        value={none ? fmtInt(null) : fmtInt(vetoes.length)}
        tone={vetoOnPlan.length > 0 ? 'warn' : undefined}
        sub={
          none
            ? 'No filings yet'
            : vetoes.length === 0
            ? 'Nothing blocks adding'
            : vetoOnPlan.length > 0
              ? <><span className="font-mono text-[12px]">{listTickers(vetoOnPlan)}</span>: no adding for 10 sessions</>
              : planKnown
                ? <><span className="font-mono text-[12px]">{listTickers(vetoTickers)}</span>, not in the plan</>
                : <span className="font-mono text-[12px]">{listTickers(vetoTickers)}</span>
        }
        icon={<OctagonAlert {...ICON} />}
      />
    </StaggerGroup>
  )
}
