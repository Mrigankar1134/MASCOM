import { cn } from '@/lib/cn'
import { driverLabel, driverSentence } from '@/lib/drivers'
import { EVENT_CLASS_META, MODE_META, STATUS_META, horizonMeta, modeOf, verdictMeta } from '@/data/constants'
import type { EventClass, OrderAction, PlanStatus } from '@/data/types'
import { Badge } from '@/components/ui/Badge'
import { ArrowDown, ArrowUp, CircleDot, CircleMinus, FileText, ICON_SM } from '@/components/ui/icons'
import { TONE_SOFT, TONE_TEXT } from '@/components/ui/tone'

// ---------------------------------------------------------------- StatusPill
export interface StatusPillProps {
  status: PlanStatus | null
  compact?: boolean
  /** Words shown when there is no status (default "No sheet yet"). */
  fallback?: string
  className?: string
}

/** The sheet's data / regime status, always icon + word. It never says whether to trade: that is the mode. */
export function StatusPill({ status, compact = false, fallback = 'No sheet yet', className }: StatusPillProps) {
  const meta = status ? STATUS_META[status] : null
  const Icon = meta?.icon ?? CircleMinus
  const tone = meta?.tone ?? 'neutral'
  return (
    <span
      className={cn(
        'inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full font-medium text-fg-1',
        compact ? 'h-6 px-2 text-[12px]' : 'h-7 px-2.5 text-[12.5px]',
        TONE_SOFT[tone],
        className,
      )}
    >
      <Icon {...ICON_SM} className={cn('shrink-0', TONE_TEXT[tone])} />
      <span className="sr-only">Sheet status: </span>
      {meta?.word ?? fallback}
    </span>
  )
}

// ---------------------------------------------------------------- ModePill
export interface ModePillProps {
  /** plan.mode; null when the sheet names none (reads as research); undefined when there is no sheet. */
  mode: string | null | undefined
  compact?: boolean
  /** Words shown when there is no sheet (default "No sheet yet"). */
  fallback?: string
  className?: string
}

/**
 * Whether the engine's orders are more than paper. Amber "Research" unless the sheet says "live" in
 * so many words. Lives in the top bar on every page.
 */
export function ModePill({ mode, compact = false, fallback = 'No sheet yet', className }: ModePillProps) {
  const meta = mode === undefined ? null : MODE_META[modeOf(mode)]
  const Icon = meta?.icon ?? CircleMinus
  const tone = meta?.tone ?? 'neutral'
  return (
    <span
      className={cn(
        'inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full font-medium text-fg-1',
        compact ? 'h-6 px-2 text-[12px]' : 'h-7 px-2.5 text-[12.5px]',
        TONE_SOFT[tone],
        className,
      )}
    >
      <Icon {...ICON_SM} className={cn('shrink-0', TONE_TEXT[tone])} />
      {meta ? <span className="sr-only">Mode: </span> : null}
      {meta ? (compact ? meta.short : meta.word) : fallback}
    </span>
  )
}

// ---------------------------------------------------------------- ActionBadge
export interface ActionBadgeProps { action: OrderAction; belowOneShare?: boolean; className?: string }

/** BUY / ADD on a positive wash, SELL / TRIM on a negative wash, HOLD neutral. Arrow + word, never colour alone. */
export function ActionBadge({ action, belowOneShare = false, className }: ActionBadgeProps) {
  if (action === 'BUY' || action === 'ADD') {
    return <Badge tone="pos" icon={<ArrowUp {...ICON_SM} size={12} strokeWidth={2.25} />} className={cn('font-semibold tracking-[0.03em]', className)}>{action}</Badge>
  }
  if (action === 'SELL' || action === 'TRIM') {
    return <Badge tone="neg" icon={<ArrowDown {...ICON_SM} size={12} strokeWidth={2.25} />} className={cn('font-semibold tracking-[0.03em]', className)}>{action}</Badge>
  }
  return (
    <Badge tone="neutral" icon={<CircleDot {...ICON_SM} size={12} />} className={className}>
      {belowOneShare ? 'Below one share' : <span className="font-semibold tracking-[0.03em]">HOLD</span>}
    </Badge>
  )
}

// ---------------------------------------------------------------- TierBadge
export interface TierBadgeProps { tier: number | null; className?: string }

/** Decile 1–10 as an accent tint (8%…44%); the number is always printed. Null = not eligible. */
export function TierBadge({ tier, className }: TierBadgeProps) {
  if (tier === null || tier === undefined || !Number.isFinite(tier)) {
    return (
      <span
        title="Not in the 100 most traded"
        className={cn('inline-flex h-5 w-7 items-center justify-center rounded-xs border border-dashed border-line-strong font-mono text-[12px] text-fg-3', className)}
      >
        —<span className="sr-only">Not in the 100 most traded</span>
      </span>
    )
  }
  const n = Math.max(1, Math.min(10, Math.round(tier)))
  return (
    <span
      title={`Tier ${n} of 10`}
      className={cn('inline-flex h-5 w-7 items-center justify-center rounded-xs font-mono text-[12px] font-medium text-fg-1', className)}
      style={{ background: `color-mix(in oklab, var(--accent) ${4 + n * 4}%, var(--surface-2))` }}
    >
      <span className="sr-only">Tier </span>
      {n}
    </span>
  )
}

// ---------------------------------------------------------------- EventClassBadge
export interface EventClassBadgeProps {
  cls: string
  /** Let a long label wrap (unknown classes carry free text from the data); default is one line. */
  wrap?: boolean
  className?: string
}

function titleCase(s: string): string {
  const t = s.replace(/_/g, ' ').toLowerCase()
  return t.charAt(0).toUpperCase() + t.slice(1)
}

/** Filing class: its own icon and hue as a small mark, label in text ink. Unknown classes fall back to neutral. */
export function EventClassBadge({ cls, wrap = false, className }: EventClassBadgeProps) {
  const meta = (EVENT_CLASS_META as Record<string, (typeof EVENT_CLASS_META)[EventClass] | undefined>)[cls]
  // `cn` does not merge utilities, so the overrides are marked important.
  const wrapping = wrap ? 'h-auto! min-h-5 shrink! whitespace-normal! py-0.5 text-left leading-4' : undefined
  if (!meta) {
    return <Badge tone="neutral" icon={<FileText {...ICON_SM} size={12} />} className={cn(wrapping, className)}>{cls ? titleCase(cls) : 'Filing'}</Badge>
  }
  const Icon = meta.icon
  return (
    <span
      className={cn('inline-flex h-5 shrink-0 items-center gap-1.5 whitespace-nowrap rounded-sm px-1.5 text-caption text-fg-1', wrapping, className)}
      style={{ background: `color-mix(in oklab, ${meta.color} 14%, transparent)` }}
    >
      <Icon {...ICON_SM} size={12} style={{ color: meta.color }} className="shrink-0" />
      {meta.label}
    </span>
  )
}

// ---------------------------------------------------------------- VerdictBadge / HorizonBadge
export function VerdictBadge({ status, className }: { status: string; className?: string }) {
  const m = verdictMeta(status)
  const Icon = m.icon
  return <Badge tone={m.tone} icon={<Icon {...ICON_SM} size={12} strokeWidth={2.25} />} className={className}>{m.word}</Badge>
}

export function HorizonBadge({ status, className }: { status: string; className?: string }) {
  const m = horizonMeta(status)
  const Icon = m.icon
  return <Badge tone={m.tone} icon={<Icon {...ICON_SM} size={12} />} className={className}>{m.word}</Badge>
}

// ---------------------------------------------------------------- DriverChips
/** "momentum and trend (+)" → "Trend helps": what the feature group did to the score, never its level. */
export function DriverChips({ drivers, className }: { drivers: string[]; className?: string }) {
  if (!drivers || drivers.length === 0) return <span className="text-fg-3">—</span>
  return (
    <span className={cn('inline-flex flex-wrap gap-1', className)}>
      {drivers.map((raw, i) => {
        const d = driverLabel(raw)
        return (
          <span
            key={i}
            title={driverSentence(d)}
            className="inline-flex h-5 items-center gap-1 whitespace-nowrap rounded-sm bg-neutral-soft px-1.5 font-sans text-[12px] leading-4 text-fg-2"
          >
            {d.up === null ? null : (
              <span aria-hidden className={cn('font-mono text-[12px] font-semibold', d.up ? 'text-pos' : 'text-neg')}>{d.up ? '+' : '−'}</span>
            )}
            {d.text}
          </span>
        )
      })}
    </span>
  )
}
