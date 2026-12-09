import type { ReactNode } from 'react'
import { cn } from '@/lib/cn'
import { DASH, fmtBand, fmtINR, fmtInt, fmtPct, fmtSignedInt, fmtSignedNum } from '@/lib/format'
import { sectorLabel } from '@/data/constants'
import { DriverChips, EventClassBadge, TierBadge } from '@/components/domain'
import { Badge, IconButton, Sheet } from '@/components/ui'
import { ChevronRight, Flag, ICON, ICON_SM, Info, Scale } from '@/components/ui/icons'
import { renderBold, type BlotterRow } from '../lib'
import { ActionCell, belowOneShareText } from './Cells'

function Stat({ label, value, sub }: { label: string; value: ReactNode; sub?: ReactNode }) {
  return (
    <div className="min-w-0 rounded-md border border-line-subtle bg-surface-2 px-3 py-2.5">
      <dt className="text-[12px] leading-4 text-fg-2">{label}</dt>
      <dd className="mt-1 flex items-baseline gap-2">
        <span className="tnum text-h2 text-fg-1">{value}</span>
        {sub ? <span className="tnum truncate text-[12.5px] leading-[18px] text-fg-2">{sub}</span> : null}
      </dd>
    </div>
  )
}

function Block({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="border-t border-line-subtle pt-4">
      <h3 className="mb-2 text-overline text-fg-2">{title}</h3>
      {children}
    </section>
  )
}

/** Two thin bars on one scale: share of risk against share of money. */
function RiskVsMoney({ risk, money }: { risk: number; money: number }) {
  const max = Math.max(risk, money, 1e-9)
  const rows = [
    { label: 'Share of portfolio risk', v: risk, cls: 'bg-accent' },
    { label: 'Share of the money', v: money, cls: 'bg-chart-muted' },
  ]
  const diff = risk - money
  return (
    <div>
      <ul className="flex flex-col gap-2">
        {rows.map((r) => (
          <li key={r.label} className="grid grid-cols-[10.5rem_minmax(0,1fr)_3.25rem] items-center gap-3">
            <span className="text-small text-fg-2">{r.label}</span>
            <span aria-hidden className="relative h-3.5">
              <span className="absolute inset-y-0 left-0 w-px bg-chart-axis" />
              <span
                className={cn('absolute left-0 top-1/2 h-2 -translate-y-1/2 rounded-r-[4px]', r.cls)}
                style={{ width: `${(r.v / max) * 100}%`, minWidth: 2 }}
              />
            </span>
            <span className="text-mono text-right text-fg-1">{fmtPct(r.v)}</span>
          </li>
        ))}
      </ul>
      <p className="mt-2 text-[12.5px] leading-[18px] text-fg-2">
        {Math.abs(diff) < 0.0005
          ? 'It carries about as much risk as its weight.'
          : diff > 0
            ? 'It carries more risk than its weight: a more volatile or more correlated holding.'
            : 'It carries less risk than its weight: a steadier holding.'}
      </p>
    </div>
  )
}

export interface WhySheetProps {
  row: BlotterRow | null
  open: boolean
  onOpenChange: (open: boolean) => void
  /** Position of the row among the lines being stepped through (0-based), and how many there are. */
  index: number
  count: number
  onStep: (delta: -1 | 1) => void
}

/** "Why {TICKER}": the reasons, the risk and the order ticket for one blotter line. */
export function WhySheet({ row, open, onOpenChange, index, count, onStep }: WhySheetProps) {
  if (!row) return null
  const o = row.order
  const balancing = o.tier !== null && o.tier <= 6
  const ticket: { label: string; value: ReactNode }[] = [
    { label: 'Order', value: o.qty === 0 ? 'None on this sheet' : `${fmtSignedInt(o.qty)} ${Math.abs(o.qty) === 1 ? 'share' : 'shares'}` },
    { label: 'Reference price', value: fmtINR(o.price, { digits: 2 }) },
    { label: 'Limit band (±0.3%)', value: fmtBand(o.limit_low, o.limit_high) },
    { label: 'Shares after the order', value: fmtInt(o.target_qty) },
    { label: 'Value after the order', value: fmtINR(o.target_qty * o.price) },
    { label: 'Estimated cost', value: o.qty === 0 ? DASH : fmtINR(o.est_cost, { digits: 2 }) },
  ]
  return (
    <Sheet
      open={open}
      onOpenChange={onOpenChange}
      title={`Why ${row.ticker}`}
    >
      <div className="flex flex-col gap-4">
        <div className="flex min-h-8 items-center justify-between gap-3">
          <p className="min-w-0 truncate text-small text-fg-2">{sectorLabel(o.sector)}<span className="max-sm:hidden"> · timing, reasons and order ticket</span></p>
          {count > 1 && index >= 0 ? (
            <div className="flex shrink-0 items-center gap-0.5">
              <IconButton
                ariaLabel="Previous line"
                size="sm"
                disabled={index <= 0}
                onClick={() => onStep(-1)}
                icon={<ChevronRight {...ICON} className="rotate-180" />}
              />
              <span className="tnum min-w-[4.5ch] text-center text-[12.5px] text-fg-2" aria-live="polite">
                <span className="sr-only">Line </span>
                {index + 1} of {count}
              </span>
              <IconButton
                ariaLabel="Next line"
                size="sm"
                disabled={index >= count - 1}
                onClick={() => onStep(1)}
                icon={<ChevronRight {...ICON} />}
              />
            </div>
          ) : null}
        </div>
        <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
          <ActionCell row={row} tooltip={false} />
          {o.qty !== 0 ? (
            <span className="text-mono text-fg-1">
              {fmtSignedInt(o.qty)} <span className="text-fg-2">at</span> {fmtBand(o.limit_low, o.limit_high)}
            </span>
          ) : null}
        </div>

        {row.belowOneShare ? (
          <p className="flex items-start gap-2 rounded-md border border-line-subtle bg-surface-2 px-3 py-2.5 text-small text-fg-2">
            <Info {...ICON_SM} className="mt-[3px] shrink-0 text-fg-3" />
            <span>{belowOneShareText(row)} Nothing is bought; the money stays in cash.</span>
          </p>
        ) : null}

        <dl className="grid grid-cols-2 gap-2">
          <Stat label="Target weight" value={fmtPct(o.target_weight)} sub={fmtINR(row.targetValue)} />
          <Stat label="Risk share" value={fmtPct(row.risk)} sub={row.risk === null ? 'Not held' : 'of portfolio risk'} />
        </dl>

        {row.timing ? (
          <Block title="When it would go in">
            <p className="text-small text-fg-1">{row.timing.full}</p>
            <p className="mt-1.5 text-[12.5px] leading-[18px] text-fg-2">
              {row.timing.tracker
                ? `From the intraday tracker${row.timing.time ? ` at ${row.timing.time} IST` : ''}. It can change again before the close.`
                : 'The default. The intraday tracker has not revised it.'}
            </p>
          </Block>
        ) : null}

        <Block title="Why it is on the sheet">
          {row.drivers.length > 0 ? (
            <>
              <DriverChips drivers={row.drivers} />
              <p className="mt-2 text-[12.5px] leading-[18px] text-fg-2">
                The two things that moved this stock's model score most. "Helps" raised the score and "hurts" lowered it: each is a
                contribution to the score, not a statement about the stock.
              </p>
            </>
          ) : (
            <p className="text-small text-fg-2">No driver breakdown for this stock.</p>
          )}
          {balancing ? (
            <p className="mt-3 flex items-start gap-2 text-small text-fg-2">
              <Scale {...ICON_SM} className="mt-[3px] shrink-0 text-fg-3" />
              <span>{o.target_qty > 0 ? 'Held' : 'Wanted'} mainly to balance risk against the equal-weight basket.</span>
            </p>
          ) : null}
        </Block>

        <Block title="Model rank">
          <dl className="flex flex-col">
            <div className="flex items-center justify-between gap-4 border-b border-line-subtle py-2 first:pt-0">
              <dt className="text-small text-fg-2">Tier (10 = best tenth of the 100 most traded)</dt>
              <dd><TierBadge tier={o.tier} /></dd>
            </div>
            <div className="flex items-baseline justify-between gap-4 py-2 last:pb-0">
              <dt className="text-small text-fg-2">Size-neutral z-score</dt>
              <dd className="text-mono text-fg-1">{o.z === null ? 'Not ranked' : fmtSignedNum(o.z, 2)}</dd>
            </div>
          </dl>
        </Block>

        {row.risk !== null ? (
          <Block title="Risk against weight">
            <RiskVsMoney risk={row.risk} money={row.moneyWeight} />
          </Block>
        ) : null}

        <Block title="Flag">
          {row.flag ? (
            <div className="flex flex-col items-start gap-2">
              {row.flag.cls ? (
                <EventClassBadge cls={row.flag.cls} />
              ) : (
                <Badge tone="warn" icon={<Flag {...ICON_SM} size={12} />}>Flag</Badge>
              )}
              <p className="text-small text-fg-1">{row.flag.text}</p>
              <p className="text-[12.5px] leading-[18px] text-fg-2">
                Flags never trade by themselves. Read the filing before acting on this line.
              </p>
            </div>
          ) : (
            <p className="text-small text-fg-2">No filing or surveillance flag on this stock.</p>
          )}
        </Block>

        <Block title="Tax and lot notes">
          {o.note ? <p className="text-small text-fg-2">{renderBold(o.note)}</p> : <p className="text-small text-fg-2">None for this order.</p>}
        </Block>

        <Block title="Order ticket">
          <dl className="flex flex-col">
            {ticket.map((t) => (
              <div key={t.label} className="flex items-baseline justify-between gap-4 border-b border-line-subtle py-2 last:border-b-0 last:pb-0">
                <dt className="text-small text-fg-2">{t.label}</dt>
                <dd className="text-mono text-right text-fg-1">{t.value}</dd>
              </div>
            ))}
          </dl>
        </Block>
      </div>
    </Sheet>
  )
}
