import { useMemo, useState } from 'react'
import { cn } from '@/lib/cn'
import { fmtNum, fmtPct, fmtSignedNum, fmtT } from '@/lib/format'
import type { LadderRow } from '@/data/types'
import { ChartCard } from '@/components/charts'
import { EmptyState, Segmented } from '@/components/ui'
import { ChevronRight, ICON } from '@/components/ui/icons'
import { LadderChart, type LadderGroup } from './LadderChart'
import { splitCurrent } from './tidy'

type Horizon = LadderRow['horizon']

const HORIZON: Record<Horizon, { label: string; per: string; domainMax: number }> = {
  '3m': { label: '3 months', per: 'quarter', domainMax: 0.045 },
  '1m': { label: '1 month', per: 'month', domainMax: 0.012 },
}
const HORIZON_ORDER: Horizon[] = ['3m', '1m']

const pct2 = (v: number) => fmtPct(v, { digits: 2, signed: true })

function Step({ label, value, unit, detail, current = false }: { label: string; value: string; unit: string; detail: string; current?: boolean }) {
  return (
    <div
      className={cn(
        'min-w-0 flex-1 rounded-md border px-3.5 py-3',
        current ? 'border-line bg-accent-soft/50 shadow-[inset_2px_0_0_var(--accent)]' : 'border-line-subtle bg-surface-2/60',
      )}
    >
      <p className="text-overline text-fg-3">{label}</p>
      <p className="mt-1.5 flex items-baseline gap-1.5">
        <span className="text-[22px] font-semibold leading-7 tracking-[-0.015em] text-fg-1">{value}</span>
        <span className="text-small text-fg-3">{unit}</span>
      </p>
      <p className="mt-1 text-[12.5px] leading-[18px] text-fg-2">{detail}</p>
    </div>
  )
}

/**
 * The model ladder: raw edge against the size-neutral edge for every variant.
 * The story it has to tell: the raw numbers climbed with a tilt to smaller stocks, and the
 * current model is the one that removed the tilt.
 */
export function VariantLadder({ ladder }: { ladder: LadderRow[] }) {
  const horizons = HORIZON_ORDER.filter((h) => ladder.some((r) => r.horizon === h))
  const [picked, setPicked] = useState<Horizon>('3m')
  const horizon = horizons.includes(picked) ? picked : horizons[0]

  const view = useMemo(() => {
    if (!horizon) return null
    const rows = ladder.filter((r) => r.horizon === horizon)
    const ci = (() => {
      const marked = rows.findIndex((r) => splitCurrent(r.description).current)
      return marked >= 0 ? marked : rows.findIndex((r) => r.variant === 'v3')
    })()
    const current = ci >= 0 ? rows[ci] : null
    const before = ci > 0 ? rows.slice(0, ci) : []
    const after = ci >= 0 ? rows.slice(ci + 1) : []
    const groups: LadderGroup[] = current
      ? [
          { key: 'before', label: 'Before the size tilt was removed', rows: before },
          { key: 'current', label: 'Current model', rows: [current] },
          { key: 'after', label: 'Tested since', rows: after },
        ].filter((g) => g.rows.length > 0)
      : [{ key: 'all', label: 'Variants', rows }]
    const peak = before.reduce<LadderRow | null>((m, r) => (m === null || r.top_vs_avg > m.top_vs_avg ? r : m), null)
    const values = rows.flatMap((r) => [r.top_vs_avg, r.size_neutral])
    const hi = Math.max(HORIZON[horizon].domainMax, ...values.map((v) => v * 1.04))
    const lo = Math.min(0, ...values)
    const tilts = rows.map((r) => r.size_exposure)
    const tiltDomain: [number, number] = [Math.min(-0.7, ...tilts), Math.max(0.1, ...tilts)]
    return { rows, current, before, after, groups, peak, domain: [lo, hi] as [number, number], tiltDomain }
  }, [ladder, horizon])

  if (!horizon || !view || view.rows.length === 0) {
    return <EmptyState variant="card" title="No variant ladder yet" body="research.json has no ladder rows." />
  }

  const { rows, current, before, after, groups, peak, domain, tiltDomain } = view
  const per = HORIZON[horizon].per
  const lost = peak && peak.top_vs_avg > 0 ? 1 - peak.size_neutral / peak.top_vs_avg : null

  const summary = current
    ? `Top-fifth edge per ${per} for ${rows.length} model variants. ` +
      (peak ? `${peak.variant} has the highest raw edge at ${pct2(peak.top_vs_avg)}, but only ${pct2(peak.size_neutral)} once the size tilt is removed. ` : '') +
      `The current model ${current.variant} makes ${pct2(current.size_neutral)} size-neutral (${fmtT(current.size_neutral_t)}).`
    : `Top-fifth edge per ${per} for ${rows.length} model variants, raw and size-neutral.`

  const caption = current ? (
    <>
      {before.length > 0 ? (
        <>
          {before.length > 1 ? `${before[0].variant}–${before[before.length - 1].variant} look` : `${before[0].variant} looks`} strong only
          because {before.length > 1 ? 'they lean' : 'it leans'} on smaller stocks; the edge shrinks once size is removed.{' '}
        </>
      ) : null}
      {current.variant} (current) has no size tilt, so its dots coincide.
      {after.length > 0 ? ' Later variants do not clearly improve on it.' : ''}
    </>
  ) : undefined

  return (
    <ChartCard
      title="Variant ladder"
      subtitle={`Top fifth minus the average stock, per ${per}. Hollow: raw. Filled: after removing the size tilt.`}
      honesty="backtest"
      actions={
        horizons.length > 1 ? (
          <Segmented<Horizon>
            size="sm"
            ariaLabel="Horizon"
            value={horizon}
            onChange={setPicked}
            options={horizons.map((h) => ({ value: h, label: HORIZON[h].label }))}
          />
        ) : undefined
      }
      summary={summary}
      caption={caption}
      table={{
        columns: [
          { key: 'variant', label: 'Variant' },
          { key: 'description', label: 'Description' },
          { key: 'raw', label: 'Raw', format: (v) => fmtPct(v as number, { digits: 2 }) },
          { key: 'raw_t', label: 'Raw t', format: (v) => fmtNum(v as number, 1) },
          { key: 'neutral', label: 'Size-neutral', format: (v) => fmtPct(v as number, { digits: 2 }) },
          { key: 'neutral_t', label: 'Size-neutral t', format: (v) => fmtNum(v as number, 1) },
          { key: 'ic', label: 'IC', format: (v) => fmtNum(v as number, 3) },
          { key: 'ic_t', label: 'IC t', format: (v) => fmtNum(v as number, 1) },
          { key: 'tilt', label: 'Size tilt', format: (v) => fmtSignedNum(v as number, 2) },
        ],
        rows: rows.map((r) => ({
          variant: r.variant, description: r.description, raw: r.top_vs_avg, raw_t: r.top_t, neutral: r.size_neutral,
          neutral_t: r.size_neutral_t, ic: r.ic, ic_t: r.ic_t, tilt: r.size_exposure,
        })),
      }}
    >
      {current && peak && lost !== null ? (
        <div className="mb-5 flex flex-col items-stretch gap-2 md:flex-row">
          <Step
            label={`Highest raw edge · ${peak.variant}`}
            value={pct2(peak.top_vs_avg)}
            unit={`a ${per}`}
            detail={`${fmtT(peak.top_t)}, with a size tilt of ${fmtSignedNum(peak.size_exposure, 2)}: it leans on smaller stocks.`}
          />
          <ChevronRight {...ICON} className="hidden shrink-0 self-center text-fg-disabled md:block" />
          <Step
            label={`${peak.variant} with the tilt removed`}
            value={pct2(peak.size_neutral)}
            unit={`a ${per}`}
            detail={`${fmtT(peak.size_neutral_t)}. ${fmtPct(lost, { digits: 0 })} of the raw edge goes once size is taken out.`}
          />
          <ChevronRight {...ICON} className="hidden shrink-0 self-center text-fg-disabled md:block" />
          <Step
            current
            label={`Current model · ${current.variant}`}
            value={pct2(current.size_neutral)}
            unit={`a ${per}`}
            detail={`${fmtT(current.size_neutral_t)}, size tilt ${fmtSignedNum(current.size_exposure, 2)}: raw and size-neutral agree.`}
          />
        </div>
      ) : null}
      <LadderChart
        groups={groups}
        domain={domain}
        tiltDomain={tiltDomain}
        currentVariant={current?.variant ?? null}
        per={per}
        caption={`Raw and size-neutral top-fifth edge per ${per}, by model variant`}
      />
    </ChartCard>
  )
}
