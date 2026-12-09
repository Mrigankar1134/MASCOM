import { Link } from 'react-router'
import { cn } from '@/lib/cn'
import { fmtInt } from '@/lib/format'
import { bare, parseFlag } from '@/lib/ticker'
import { EVENT_CLASS_META, EVENT_CLASS_ORDER } from '@/data/constants'
import type { EventClass, Order } from '@/data/types'
import type { DataState } from '@/data/useData'
import type { PlanFile } from '@/data/types'
import { EventClassBadge } from '@/components/domain'
import { Button, Card, CardHeader, Skeleton } from '@/components/ui'
import { ArrowRight, ClipboardList, Flag, ICON, ICON_SM, RefreshCw, Scale, ShieldCheck } from '@/components/ui/icons'
import type { FeedItem } from '../lib'

// ---------------------------------------------------------------- flags on today's plan
export interface PlanFlagsProps {
  plan: DataState<PlanFile>
  /** Plan orders with a filing flag; null when there is no sheet. */
  flagged: Order[] | null
  items: FeedItem[]
  /** Narrows the feed to one ticker. */
  onPick: (ticker: string) => void
  activeTicker: string
  windowDays: number | null
}

/** What the filings did to today's sheet: the flags it carries on stocks the plan holds. */
export function PlanFlags({ plan, flagged, items, onPick, activeTicker, windowDays }: PlanFlagsProps) {
  const count = (ticker: string) => items.filter((i) => i.ticker === ticker).length
  const vetoes = flagged?.filter((o) => parseFlag(o.flag).cls === 'HARD_VETO').length ?? 0

  let body
  if (plan.status === 'loading') {
    body = <Skeleton variant="text" rows={4} />
  } else if (plan.status === 'error') {
    body = (
      <div className="flex flex-col items-start gap-3">
        <p className="text-small text-fg-2">
          plan.json could not be loaded, so the feed cannot say which filings touch the plan. The filings themselves are complete.
        </p>
        <Button variant="soft" size="sm" onClick={plan.retry} icon={<RefreshCw {...ICON_SM} />}>
          Retry
        </Button>
      </div>
    )
  } else if (flagged === null) {
    body = (
      <p className="flex items-start gap-2.5 text-small text-fg-2">
        <ClipboardList {...ICON} className="mt-0.5 shrink-0 text-fg-3" />
        No rebalance sheet yet. The server writes it at 20:15 IST; flags appear here after the first run.
      </p>
    )
  } else if (flagged.length === 0) {
    body = (
      <p className="flex items-start gap-2.5 text-small text-fg-2">
        <ShieldCheck {...ICON} className="mt-0.5 shrink-0 text-pos" />
        No stock in today's plan carries a filing flag.
      </p>
    )
  } else {
    body = (
      <ul className="-mx-2 flex flex-col">
        {flagged.map((o) => {
          const ticker = bare(o.ticker)
          const f = parseFlag(o.flag)
          const n = count(ticker)
          const on = activeTicker.trim().toUpperCase() === ticker
          return (
            <li key={o.ticker}>
              <button
                type="button"
                aria-pressed={on}
                onClick={() => onPick(on ? '' : ticker)}
                title={on ? 'Show every filing again' : `Show ${ticker} in the feed`}
                className={cn(
                  'group flex w-full flex-col gap-1 rounded-sm px-2 py-2.5 text-left transition-colors duration-[120ms] ease-standard hover:bg-surface-2',
                  on && 'bg-surface-2',
                )}
              >
                <span className="flex w-full flex-wrap items-center gap-x-2 gap-y-1">
                  <span className="font-mono text-[13px] font-medium leading-5 text-fg-1">{ticker}</span>
                  {f.cls ? <EventClassBadge cls={f.cls} /> : null}
                  <span className="ml-auto inline-flex items-center gap-1 whitespace-nowrap text-[12px] text-fg-3 transition-colors duration-[120ms] group-hover:text-fg-1">
                    {n > 0 ? (
                      <>
                        <span className="tnum">{fmtInt(n)}</span> {n === 1 ? 'filing' : 'filings'}
                      </>
                    ) : (
                      'In the feed'
                    )}
                    <ArrowRight {...ICON_SM} size={12} className={cn('transition-transform duration-[120ms] ease-standard group-hover:translate-x-0.5', on && 'rotate-180')} />
                  </span>
                </span>
                <span className="line-clamp-2 text-[12.5px] leading-[18px] text-fg-2">{/[.!?…]$/.test(f.text.trim()) ? f.text.trim() : `${f.text.trim()}…`}</span>
              </button>
            </li>
          )
        })}
      </ul>
    )
  }

  return (
    <Card>
      <CardHeader
        as="h2"
        title="On today's plan"
        description={
          flagged && flagged.length > 0
            ? vetoes > 0
              ? `${flagged.length} plan ${flagged.length === 1 ? 'stock carries a flag' : 'stocks carry a flag'}; ${vetoes} ${vetoes === 1 ? 'is a hard veto: no adding' : 'are hard vetoes: no adding'}.`
              : `${flagged.length} plan ${flagged.length === 1 ? 'stock carries a flag' : 'stocks carry a flag'}${windowDays ? ` from the last ${windowDays} days` : ''}. None blocks adding.`
            : 'Flags the sheet carries on stocks the plan holds.'
        }
        badge={flagged && flagged.length > 0 ? <Flag {...ICON_SM} className="text-warn" /> : undefined}
        className="mb-2"
      />
      {body}
    </Card>
  )
}

// ---------------------------------------------------------------- what each class does
/** Examples of each class, from docs/NEWS.md. */
const EXAMPLES: Record<EventClass, string> = {
  HARD_VETO: 'SEBI order or show cause, auditor resignation, fraud by the company, default, search or raid, pledge invocation, delisting or suspension of the equity.',
  CATALYST_NEG: 'USFDA warning letter or import alert, plant shutdown or fire, rating downgrade, order cancellation.',
  CATALYST_POS: 'Material filings with a clearly positive direction.',
  EARNINGS: 'Results, and board outcomes with results.',
  MATERIAL: 'Orders, approvals, M&A, buybacks, bonuses, splits, block deals.',
}

/** How filings act on the plan: one class stops adding, the rest only flag. Static copy from docs/NEWS.md. */
export function ClassEffects({ vetoTotal, since }: { vetoTotal: number | null; since: string | null }) {
  return (
    <Card className="flex flex-col">
      <CardHeader
        as="h2"
        title="What each class does"
        description="A filing never trades by itself. One class stops the plan from adding to a stock; the rest only raise a flag on the sheet."
        className="mb-3"
      />
      <dl className="flex flex-col">
        {EVENT_CLASS_ORDER.map((cls) => {
          const m = EVENT_CLASS_META[cls]
          const acts = cls === 'HARD_VETO'
          return (
            <div key={cls} className="border-t border-line-subtle py-3 first:border-t-0 first:pt-0">
              <dt className="flex flex-wrap items-center gap-x-2 gap-y-1">
                <EventClassBadge cls={cls} />
                {acts ? (
                  <span className="text-[12px] font-medium leading-5 text-fg-1">The only class that acts</span>
                ) : null}
              </dt>
              <dd className="mt-1.5">
                <p className={cn('text-small', acts ? 'text-fg-1' : 'text-fg-2')}>{m.effect}</p>
                <p className="mt-0.5 text-[12.5px] leading-[18px] text-fg-3">{EXAMPLES[cls]}</p>
              </dd>
            </div>
          )
        })}
      </dl>

      <div className="mt-1 rounded-md border border-line-subtle bg-surface-2 px-3.5 py-3">
        <p className="flex items-center gap-2 text-overline text-fg-2">
          <Scale {...ICON_SM} className="shrink-0" />
          Event study{since ? `, since ${since}` : ''}
        </p>
        <p className="mt-1.5 text-small text-fg-1">
          Prices react before the system can trade and nothing is left to avoid afterwards, so the gate only stops adding to a stock whose
          filing a person should read first.
        </p>
        {vetoTotal !== null ? (
          <p className="mt-1.5 text-[12.5px] leading-[18px] text-fg-2">
            That is why a hard veto ({fmtInt(vetoTotal)} {since ? `since ${since}` : 'on record'}) blocks adding but never forces a sale.
          </p>
        ) : null}
        <Link
          to="/evidence/research"
          className="tap group mt-2 inline-flex items-center gap-1 rounded-xs text-small font-medium text-accent-fg hover:underline"
        >
          Event study
          <ArrowRight {...ICON_SM} className="transition-transform duration-[120ms] ease-standard group-hover:translate-x-0.5" />
        </Link>
      </div>

      <p className="mt-3 text-[12.5px] leading-[18px] text-fg-3">
        Rules, not a language model: a model trained on later text would already know how prices moved. Routine notices (trading windows,
        newspaper copies, AGM procedure) are dropped before scoring.
      </p>
    </Card>
  )
}
