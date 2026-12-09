import { cn } from '@/lib/cn'
import { bare, flagTopic, parseFlag } from '@/lib/ticker'
import { STRATEGY_META, sectorLabel } from '@/data/constants'
import type { StrategyKey } from '@/data/types'
import { Flag, ICON, ICON_SM, Info, OctagonAlert, Scale } from '@/components/ui/icons'
import { Tooltip } from '@/components/ui/Tooltip'
import { EventClassBadge } from './Badges'

// ---------------------------------------------------------------- FlagMark
export interface FlagMarkProps {
  /** Event class from `parseFlag` (null = no class). */
  cls: string | null
  size?: number
  className?: string
}

/**
 * The small mark beside a flagged ticker. A hard veto (the one class that stops the plan adding)
 * gets its own icon and hue; every other flag is the amber flag. Decorative: pair it with text.
 */
export function FlagMark({ cls, size = 13, className }: FlagMarkProps) {
  return cls === 'HARD_VETO' ? (
    <OctagonAlert {...ICON_SM} size={size} className={cn('shrink-0', className)} style={{ color: 'var(--e-veto)' }} />
  ) : (
    <Flag {...ICON_SM} size={size} className={cn('shrink-0 text-warn', className)} />
  )
}

// ---------------------------------------------------------------- TickerCell
export interface TickerCellProps {
  ticker: string
  sector?: string
  /** The producer's flag string; parsed with `parseFlag`, shown as a mark with the class and text in a tooltip. */
  flag?: string
  /** Accent dot: the stock is in today's plan. */
  inPlan?: boolean
  className?: string
}

/** Mono ticker (never with ".NS"), sector name as a sub-line, optional plan dot and flag. */
export function TickerCell({ ticker, sector, flag, inPlan = false, className }: TickerCellProps) {
  const info = flag && flag.trim() ? parseFlag(flag) : null
  return (
    <span className={cn('inline-flex min-w-0 flex-col justify-center', className)}>
      <span className="inline-flex items-center gap-1.5">
        <span className="font-mono text-[13px] font-medium leading-5 text-fg-1">{bare(ticker)}</span>
        {inPlan ? (
          <Tooltip content="In today's plan">
            <span tabIndex={0} className="inline-flex size-3 items-center justify-center rounded-full">
              <span aria-hidden className="size-1.5 rounded-full bg-accent" />
              <span className="sr-only">In today's plan</span>
            </span>
          </Tooltip>
        ) : null}
        {info ? (
          <Tooltip
            content={
              <span className="flex flex-col items-start gap-1.5 py-0.5">
                {info.cls ? <EventClassBadge cls={info.cls} /> : null}
                <span>{info.text}</span>
              </span>
            }
          >
            <span tabIndex={0} className="inline-flex min-w-0 items-center gap-1 rounded-xs">
              <FlagMark cls={info.cls} />
              <span aria-hidden className="max-w-[9.5rem] truncate text-[11.5px] leading-4 text-fg-3">{flagTopic(info)}</span>
              <span className="sr-only">Flag: {flagTopic(info)}. {info.text}</span>
            </span>
          </Tooltip>
        ) : null}
      </span>
      {sector ? <span className="truncate text-[12px] leading-4 text-fg-3">{sectorLabel(sector)}</span> : null}
    </span>
  )
}

// ---------------------------------------------------------------- StrategySwatch
export interface StrategySwatchProps { k: StrategyKey | 'momentum_etf'; label?: boolean; className?: string }

/** Line-key in the strategy's fixed colour, optionally followed by its short label in text ink. */
export function StrategySwatch({ k, label = false, className }: StrategySwatchProps) {
  const meta = STRATEGY_META[k]
  return (
    <span className={cn('inline-flex items-center gap-2', className)}>
      <span
        aria-hidden
        className={cn('w-3.5 shrink-0 rounded-full', meta?.emphasis ? 'h-[3px]' : 'h-0.5')}
        style={{ background: meta?.color ?? 'var(--chart-muted)' }}
      />
      {label ? <span className={meta?.emphasis ? 'font-medium text-fg-1' : 'text-fg-1'}>{meta?.label ?? k}</span> : null}
    </span>
  )
}

// ---------------------------------------------------------------- HonestyNote
export type HonestyKind = 'backtest' | 'survivorship' | 'not-advice' | 'momentum' | 'intraday' | 'mode'

export const HONESTY_COPY: Record<HonestyKind, string> = {
  'not-advice': 'Research output, not investment advice. The system never places orders.',
  backtest: 'Backtest, not a promise. Out of sample, after costs of 0.20% a side.',
  survivorship:
    "On today's stock list every backtest except NIFTYBEES and the real ETF is flattered by survivorship: about 6% a year (measured on NSE's point-in-time universe, which includes delisted companies).",
  mode:
    'The 3-month engine is research and paper only: on the point-in-time universe it did not beat a Momentum 30 fund after tax. The default allocation is the fund.',
  momentum:
    'After the India market, size, value and momentum factors the remaining alpha is +1.6% a year (t 0.7): not significant. Most of the edge is momentum exposure.',
  intraday: 'The intraday signal is real but smaller than trading costs. It is tracked, not traded.',
}

export interface HonestyNoteProps { kind: HonestyKind; compact?: boolean; className?: string }

/** Fixed honesty copy. Compact = one quiet line; default = a small bordered note. */
export function HonestyNote({ kind, compact = false, className }: HonestyNoteProps) {
  const text = HONESTY_COPY[kind]
  if (compact) {
    return (
      <p className={cn('flex items-start gap-1.5 text-[12.5px] leading-[18px] text-fg-3', className)}>
        <Info {...ICON_SM} size={13} className="mt-[2.5px] shrink-0" />
        <span>{text}</span>
      </p>
    )
  }
  return (
    <p role="note" className={cn('flex items-start gap-2.5 rounded-md border border-line-subtle bg-surface-2 px-3.5 py-2.5 text-small text-fg-2', className)}>
      <Scale {...ICON} className="mt-0.5 shrink-0 text-fg-3" />
      <span>{text}</span>
    </p>
  )
}
