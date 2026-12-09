import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { cn } from '@/lib/cn'
import { fmtDate, fmtWeekday } from '@/lib/dates'
import { fmtOrdinal, fmtPct } from '@/lib/format'
import { tidy } from '@/lib/text'
import { DEFAULT_ALLOCATION, MODE_META, STATUS_META, modeOf } from '@/data/constants'
import type { Plan } from '@/data/types'
import { Callout, Popover, TONE_SOFT, TONE_TEXT, type Tone } from '@/components/ui'
import {
  ArrowRight, Check, ChevronDown, CirclePause, Database, Gauge, ICON_SM, ShieldCheck, TriangleAlert, type LucideIcon,
} from '@/components/ui/icons'
import { buildChecks, tally, type SheetCheck } from '../lib'

// ---------------------------------------------------------------- one pill
interface PillProps {
  label: string
  value: ReactNode
  /** Extra words after the value that leave on a narrow screen. */
  detail?: ReactNode
  tone: Tone
  icon: LucideIcon
  /** The mode pill is the one that is tinted: it is the answer to "do I act on this?". */
  tinted?: boolean
  title: string
  wide?: boolean
  children: ReactNode
}

function Pill({ label, value, detail, tone, icon: Icon, tinted = false, title, wide = false, children }: PillProps) {
  return (
    <Popover
      title={title}
      className={wide ? 'w-[380px]' : 'w-[320px]'}
      trigger={
        <button
          type="button"
          className={cn(
            'tap group inline-flex h-8 max-w-full items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 text-[13px] leading-5 max-lg:h-9 max-lg:px-3',
            'transition-colors duration-[120ms] ease-standard',
            tinted
              ? cn(TONE_SOFT[tone], 'font-medium text-fg-1 hover:brightness-95')
              : 'border border-line bg-surface-1 text-fg-1 hover:border-line-strong data-[state=open]:border-line-strong',
          )}
        >
          <Icon {...ICON_SM} className={cn('shrink-0', TONE_TEXT[tone])} />
          <span className={tinted ? 'text-fg-2' : 'text-fg-3'}>{label}:</span>
          <span className="min-w-0 truncate font-medium">{value}</span>
          {detail ? <span className="min-w-0 truncate text-fg-2 max-sm:hidden">· {detail}</span> : null}
          <ChevronDown {...ICON_SM} size={12} className="shrink-0 text-fg-3 transition-transform duration-[180ms] ease-standard group-data-[state=open]:rotate-180" />
        </button>
      }
    >
      {children}
    </Popover>
  )
}

function Row({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div className="flex items-baseline justify-between gap-4 border-b border-line-subtle py-1.5 last:border-b-0 last:pb-0">
      <dt className="text-[12.5px] leading-[18px] text-fg-2">{label}</dt>
      <dd className="tnum text-right text-[12.5px] font-medium leading-[18px] text-fg-1">{value}</dd>
    </div>
  )
}

function Mark({ tone }: { tone: Tone }) {
  const word = tone === 'pos' ? 'Pass' : tone === 'neutral' ? 'Not yet' : tone === 'neg' ? 'Alert' : 'Check'
  return (
    <span className={cn('mt-px flex size-[18px] shrink-0 items-center justify-center rounded-full', tone === 'pos' ? 'bg-pos-soft text-pos' : tone === 'neutral' ? 'bg-neutral-soft text-fg-3' : tone === 'neg' ? 'bg-neg-soft text-neg' : 'bg-warn-soft text-warn')}>
      {tone === 'pos' ? <Check {...ICON_SM} size={11} strokeWidth={2.5} /> : tone === 'neutral' ? <span aria-hidden className="size-1.5 rounded-full bg-current" /> : <TriangleAlert {...ICON_SM} size={11} />}
      <span className="sr-only">{word}:</span>
    </span>
  )
}

const MAX_NAMES = 8

function CheckList({ rows }: { rows: SheetCheck[] }) {
  return (
    <ul className="flex flex-col">
      {rows.map((r) => (
        <li key={r.label} className="flex gap-2.5 border-b border-line-subtle py-2 first:pt-0 last:border-b-0 last:pb-0">
          <Mark tone={r.tone} />
          <div className="min-w-0">
            <p className="text-[12.5px] font-medium leading-[18px] text-fg-1">{r.label}</p>
            <p className="text-[12.5px] leading-[18px] text-fg-2">{r.text}</p>
            {r.names.length > 0 ? (
              <p className="mt-0.5 text-[12px] leading-[18px] text-fg-2">
                <span className="font-mono text-fg-1">{r.names.slice(0, MAX_NAMES).map((n) => (n.note ? `${n.ticker} (${n.note})` : n.ticker)).join(', ')}</span>
                {r.names.length > MAX_NAMES ? ` and ${r.names.length - MAX_NAMES} more` : ''}
              </p>
            ) : null}
            <p className="text-[12px] leading-[18px] text-fg-3">{r.effect}</p>
          </div>
        </li>
      ))}
    </ul>
  )
}

// ---------------------------------------------------------------- the strip
/**
 * The one status line of Today. The mode says whether the orders are more than paper; the other
 * four pills are the sheet's own state. Each opens the numbers behind it.
 */
export function StatusStrip({ plan }: { plan: Plan }) {
  const mode = modeOf(plan.mode)
  const modeMeta = MODE_META[mode]
  const status = STATUS_META[plan.status] ?? STATUS_META.ACTIVE
  const r = plan.regime
  const g = plan.guardrails
  const guard = tally(g.map((x) => ({ tone: (x.pass ? 'pos' : 'warn') as Tone })))
  const checks = buildChecks(plan)
  const data = tally(checks)
  const allocation = plan.default_allocation?.trim() || DEFAULT_ALLOCATION
  const gate = plan.gate
  const vs200 = Number.isFinite(r.nifty_vs_200d) ? `NIFTY ${fmtPct(r.nifty_vs_200d, { signed: true })} vs 200d` : null
  const rebalance = plan.rebalance_due
    ? `Due on this sheet${plan.last_rebalance ? ` (last ${fmtDate(plan.last_rebalance)})` : ''}`
    : plan.next_rebalance
      ? `Not due; next about ${fmtDate(plan.next_rebalance)}`
      : 'Not due'

  return (
    <section aria-label="Status" className="flex flex-col gap-2.5">
      <div className="flex flex-wrap items-center gap-2">
        <Pill label="Mode" value={modeMeta.word} tone={modeMeta.tone} icon={modeMeta.icon} tinted title="Mode" wide>
          <p className="text-small text-fg-1">{plan.mode_reason?.trim() ? tidy(plan.mode_reason) : modeMeta.sentence}</p>
          {gate ? (
            <dl className="mt-2.5 border-t border-line-subtle pt-1.5">
              <Row label="Engine, after tax" value={`${fmtPct(gate.engine_after_tax)} a year`} />
              <Row label="Momentum 30 fund, after tax" value={`${fmtPct(gate.gate_after_tax)} a year`} />
              {gate.period[0] && gate.period[1] ? <Row label="Measured over" value={`${fmtDate(gate.period[0])} – ${fmtDate(gate.period[1])}`} /> : null}
              <Row label="Gate" value={gate.passed ? 'Passed' : 'Not passed'} />
            </dl>
          ) : null}
          {gate?.name ? <p className="mt-2 text-[12px] leading-[18px] text-fg-3">The gate: {gate.name.charAt(0).toLowerCase() + gate.name.slice(1)}.</p> : null}
          {mode === 'research' ? (
            <p className="mt-2 text-[12.5px] leading-[18px] text-fg-2">Default allocation: <span className="text-fg-1">{allocation}</span>.</p>
          ) : null}
          <Link to="/evidence" className="tap group mt-2.5 inline-flex items-center gap-1 rounded-xs text-[12.5px] font-medium text-accent-fg hover:underline">
            See the evidence
            <ArrowRight {...ICON_SM} size={12} className="transition-transform duration-[120ms] ease-standard group-hover:translate-x-0.5" />
          </Link>
        </Pill>

        <Pill label="Checks" value={status.word} tone={status.tone} icon={status.icon} title="Data, model and crash-risk checks on the sheet">
          <p className="text-small text-fg-1">{status.sentence}</p>
          {plan.reasons.length > 0 ? (
            <ul className="mt-1.5 flex list-disc flex-col gap-1 pl-4 text-[12.5px] leading-[18px] text-fg-1 marker:text-fg-3">
              {plan.reasons.map((x, i) => <li key={i}>{x}</li>)}
            </ul>
          ) : null}
          <dl className="mt-2.5 border-t border-line-subtle pt-1.5">
            <Row label="Sheet for" value={`${fmtWeekday(plan.date)} ${fmtDate(plan.date)}`} />
            <Row label="Rebalance" value={rebalance} />
            {plan.crash_trim ? <Row label="Crash-risk trim" value="To half size on this sheet" /> : null}
          </dl>
          <p className="mt-2 text-[12px] leading-[18px] text-fg-3">This is the state of the sheet's data and of the market regime. It does not say whether to trade: the mode does.</p>
        </Pill>

        <Pill
          label="Regime"
          value={r.crash_state ? 'Crash-risk' : 'Normal'}
          detail={vs200}
          tone={r.crash_state ? 'warn' : 'pos'}
          icon={Gauge}
          title="Market regime"
        >
          <dl>
            <Row label="NIFTY vs its 200-day average" value={fmtPct(r.nifty_vs_200d, { signed: true })} />
            <Row label="20-day volatility" value={`${fmtPct(r.vol_20d)} · ${fmtOrdinal(r.vol_pctile_3y * 100)} percentile of 3 years`} />
            <Row label="Stocks above their 50-day average" value={fmtPct(r.breadth_50d, { digits: 0 })} />
            <Row label="Crash-risk state" value={r.crash_state ? 'On' : 'Off'} />
          </dl>
          <p className="mt-2 text-[12px] leading-[18px] text-fg-3">What the crash guard looks at. When the crash-risk state is on, the sheet targets half its normal size.</p>
        </Pill>

        <Pill
          label="Guardrails"
          value={g.length > 0 ? `${guard.pass}/${guard.total} pass` : 'none yet'}
          tone={g.length > 0 ? guard.tone : 'neutral'}
          icon={ShieldCheck}
          title="Guardrails"
          wide
        >
          {g.length > 0 ? (
            <ul className="flex flex-col">
              {g.map((x) => (
                <li key={x.metric} className="flex gap-2.5 border-b border-line-subtle py-1.5 first:pt-0 last:border-b-0 last:pb-0">
                  <Mark tone={x.pass ? 'pos' : 'warn'} />
                  <div className="flex min-w-0 flex-1 flex-wrap items-baseline justify-between gap-x-3">
                    <span className="text-[12.5px] leading-[18px] text-fg-1">{x.metric}</span>
                    <span className="tnum text-[12.5px] leading-[18px] text-fg-2">
                      <span className="font-medium text-fg-1">{x.value ? tidy(x.value) : '—'}</span>
                      {x.limit ? <> · limit {tidy(x.limit)}</> : null}
                    </span>
                  </div>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-small text-fg-2">The guardrail table appears once the sheet has target weights.</p>
          )}
          <p className="mt-2 text-[12px] leading-[18px] text-fg-3">Hard limits the optimiser must respect, re-checked after whole-share rounding.</p>
        </Pill>

        <Pill label="Data checks" value={`${data.pass}/${data.total} pass`} tone={data.tone} icon={Database} title="Data checks" wide>
          <CheckList rows={checks} />
        </Pill>
      </div>

      <p className="max-w-[96ch] text-small text-fg-2">
        {mode === 'research' ? (
          <>
            Default allocation: <span className="font-medium text-fg-1">{allocation}</span>. The orders below are paper-tracked for research.
          </>
        ) : (
          <>The engine passed its gate. The orders below are the allocation; you place them yourself.</>
        )}
      </p>

      {plan.status === 'PAUSED' ? (
        <Callout tone="warn" icon={<CirclePause {...ICON_SM} size={16} />} title="The sheet is paused: no changes today">
          {plan.reasons.length > 0 ? (
            <ul className="mt-1 flex list-disc flex-col gap-1 pl-4 marker:text-fg-3">
              {plan.reasons.map((x, i) => <li key={i} className="text-fg-1">{x}</li>)}
            </ul>
          ) : (
            'A data or model check failed. The sheet is rebuilt at 20:15 IST.'
          )}
        </Callout>
      ) : plan.status === 'HALF-SIZE' ? (
        <Callout tone="warn" title="Half size: the crash-risk state is on">
          {status.sentence}
          {plan.crash_trim ? ' The trim to half size is on this sheet.' : ''}
        </Callout>
      ) : null}
    </section>
  )
}
