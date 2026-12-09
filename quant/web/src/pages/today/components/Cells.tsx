import { cn } from '@/lib/cn'
import { flagTopic } from '@/lib/ticker'
import { driverLabel, driverSentence } from '@/lib/drivers'
import { DASH, fmtINR, fmtPct } from '@/lib/format'
import { sectorLabel } from '@/data/constants'
import { ActionBadge, EventClassBadge, FlagMark } from '@/components/domain'
import { Tooltip } from '@/components/ui'
import { Activity, FileText, ICON_SM, TriangleAlert } from '@/components/ui/icons'
import { noteAlert, plainNote, type BlotterRow } from '../lib'

/** The action badge; "Below one share" rows explain themselves on hover and focus (G8). */
export function ActionCell({ row, tooltip = true }: { row: BlotterRow; tooltip?: boolean }) {
  const o = row.order
  const badge = <ActionBadge action={o.action} belowOneShare={row.belowOneShare} />
  if (!row.belowOneShare || !tooltip) return badge
  return (
    <Tooltip content={belowOneShareText(row)} focusable>
      {badge}
    </Tooltip>
  )
}

export function belowOneShareText(row: BlotterRow): string {
  return `The target of ${fmtINR(row.targetValue)} is less than one share at ${fmtINR(row.order.price, { digits: 2 })}.`
}

/** Target weight with a thin bar scaled to the largest weight on the sheet. */
export function WeightCell({ row, max, bar = true, className }: { row: BlotterRow; max: number; bar?: boolean; className?: string }) {
  const w = row.order.target_weight
  const frac = max > 0 ? Math.max(0, Math.min(1, w / max)) : 0
  // A target that rounds to zero shares is drawn muted: wanted, but not held.
  const unfilled = row.order.target_qty === 0
  return (
    <span className={cn('inline-flex items-center justify-end gap-2', className)}>
      {bar ? (
        <span aria-hidden className="relative h-3.5 w-10 shrink-0">
          <span className="absolute inset-y-0 left-0 w-px bg-chart-axis" />
          <span
            className={cn(
              'absolute left-0 top-1/2 h-1.5 -translate-y-1/2 rounded-r-[3px]',
              unfilled ? 'bg-line-strong' : 'bg-accent',
            )}
            style={{ width: `${frac * 100}%`, minWidth: w > 0 ? 2 : 0 }}
          />
        </span>
      ) : null}
      <span className={cn('text-mono min-w-[5ch] text-right', unfilled ? 'text-fg-3' : 'text-fg-1')}>{fmtPct(w)}</span>
    </span>
  )
}

/**
 * The two feature groups that moved the score most, in plain words: "Trend helps", "Risk profile hurts".
 * The words describe what the group did to the score, never its level.
 */
export function DriverPair({ drivers, className }: { drivers: string[]; className?: string }) {
  if (drivers.length === 0) return <span className="text-fg-3">{DASH}</span>
  return (
    <span className={cn('inline-flex items-center gap-1', className)}>
      {drivers.map((raw, i) => {
        const d = driverLabel(raw)
        return (
          <span
            key={i}
            title={driverSentence(d)}
            className="inline-flex h-5 items-center gap-1 whitespace-nowrap rounded-sm bg-neutral-soft px-1.5 font-sans text-[12px] leading-4 text-fg-2"
          >
            {d.up === null ? null : (
              <span aria-hidden className={cn('font-mono text-[12px] font-semibold', d.up ? 'text-pos' : 'text-neg')}>
                {d.up ? '+' : '−'}
              </span>
            )}
            {d.text}
          </span>
        )
      })}
    </span>
  )
}

/**
 * When to place the order: a short tag, the full advice on hover (and as hidden text for screen
 * readers; the row's sheet shows it in full), and quietly where it came from.
 */
export function TimingCell({ row, stacked = true }: { row: BlotterRow; stacked?: boolean }) {
  const t = row.timing
  if (!t) return <span className="font-sans text-fg-3">{DASH}</span>
  const source = t.tracker ? `Tracker${t.time ? ` ${t.time}` : ''}` : 'Default'
  return (
    <Tooltip
      content={
        <span className="flex flex-col gap-1 py-0.5">
          <span>{t.full}</span>
          <span className="text-fg-3">
            {t.tracker ? `From the intraday tracker${t.time ? ` at ${t.time} IST` : ''}.` : 'The default. The intraday tracker has not revised it.'}
          </span>
        </span>
      }
    >
      <span className={cn('inline-flex min-w-0 font-sans', stacked ? 'flex-col' : 'flex-wrap items-baseline gap-x-2')}>
        <span className={cn('inline-flex items-center gap-1.5 whitespace-nowrap text-[13px] leading-5', t.tracker ? 'font-medium text-fg-1' : 'text-fg-2')}>
          {t.tracker ? <Activity {...ICON_SM} size={12} className="shrink-0 text-accent-fg" /> : null}
          {t.tag}
        </span>
        <span className="whitespace-nowrap text-[11.5px] leading-4 text-fg-3">{source}</span>
        <span className="sr-only">: {t.full}</span>
      </span>
    </Tooltip>
  )
}

/**
 * Ticker, sector, flag and note marks for a blotter row.
 * (Local twin of TickerCell that also carries the tax-note mark; kept local, see README.md.)
 */
export function StockCell({ row, interactive = true }: { row: BlotterRow; interactive?: boolean }) {
  const o = row.order
  const flagMark = (
    <span tabIndex={interactive ? 0 : undefined} className="inline-flex min-w-0 items-center gap-1 rounded-xs">
      <FlagMark cls={row.flag?.cls ?? null} />
      <span aria-hidden className="max-w-[9rem] truncate font-sans text-[11.5px] leading-4 text-fg-3">{flagTopic(row.flag ?? null)}</span>
      <span className="sr-only">{row.flag?.cls === 'HARD_VETO' ? 'Hard veto' : 'Flag'}: {row.flag?.text}</span>
    </span>
  )
  const alert = noteAlert(o.note)
  const noteMark = alert ? (
    <span
      tabIndex={interactive ? 0 : undefined}
      className="inline-flex h-[18px] items-center gap-1 rounded-sm bg-warn-soft px-1 font-sans text-[11.5px] font-medium leading-4 text-fg-1"
    >
      <TriangleAlert {...ICON_SM} size={11} className="text-warn" />
      {alert}
      <span className="sr-only">: {plainNote(o.note)}</span>
    </span>
  ) : (
    <span tabIndex={interactive ? 0 : undefined} className="inline-flex rounded-xs text-fg-3">
      <FileText {...ICON_SM} size={13} />
      <span className="sr-only">Note: {plainNote(o.note)}</span>
    </span>
  )
  return (
    <span className="inline-flex min-w-0 flex-col justify-center">
      <span className="inline-flex items-center gap-1.5">
        <span className="font-mono text-[13px] font-medium leading-5 text-fg-1">{row.ticker}</span>
        {row.flag ? (
          interactive ? (
            <Tooltip
              content={
                <span className="flex flex-col items-start gap-1.5 py-0.5">
                  {row.flag.cls ? <EventClassBadge cls={row.flag.cls} /> : null}
                  <span>{row.flag.text}</span>
                </span>
              }
            >
              {flagMark}
            </Tooltip>
          ) : (
            flagMark
          )
        ) : null}
        {o.note ? interactive ? <Tooltip content={plainNote(o.note)}>{noteMark}</Tooltip> : noteMark : null}
      </span>
      <span className="truncate font-sans text-[12px] leading-4 text-fg-3">{sectorLabel(o.sector)}</span>
    </span>
  )
}
