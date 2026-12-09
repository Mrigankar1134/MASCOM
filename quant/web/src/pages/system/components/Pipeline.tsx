import type { ReactNode } from 'react'
import { BrainCircuit, ClipboardList, DatabaseZap, MonitorSmartphone, UserRound } from 'lucide-react'
import { cn } from '@/lib/cn'
import { ArrowDown, ArrowRight, ICON, ICON_SM, type LucideIcon } from '@/components/ui/icons'
import { HONESTY_COPY } from '@/components/domain'
import type { Job } from '../lib'

interface Stage {
  key: string
  title: string
  icon: LucideIcon
  text: ReactNode
  /** Jobs from meta.schedule that belong to this stage, by name. */
  jobs: string[]
  /** One line of live detail from the data, when it loaded. */
  detail?: string | null
}

function JobChip({ job }: { job: Job }) {
  return (
    <li
      title={job.what}
      className={cn(
        'inline-flex h-6 items-center gap-1.5 whitespace-nowrap rounded-sm border px-1.5 font-mono text-[11.5px] leading-none',
        job.feedsSite ? 'border-transparent bg-accent-soft text-fg-1' : 'border-line bg-transparent text-fg-2',
      )}
    >
      <span className={job.feedsSite ? 'text-fg-2' : 'text-fg-3'}>{job.time}</span>
      {job.job}
    </li>
  )
}

export interface PipelineProps {
  /** Empty while meta.json is loading or missing: the stages still read correctly without job chips. */
  jobs: Job[]
  /** universe.model, e.g. "v3 (size-neutral Ridge, 3-month target)". */
  model: string | null
  /** Number of data files that loaded. */
  filesReady: number
  filesTotal: number
}

/** Sources → models → sheet → site, and then a person. Static copy; the job chips come from meta.schedule. */
export function Pipeline({ jobs, model, filesReady, filesTotal }: PipelineProps) {
  const stages: Stage[] = [
    {
      key: 'sources', title: 'Sources', icon: DatabaseZap,
      text: "Daily closes, checked against NSE's own bhavcopy. Five-minute bars. NSE corporate filings, read through the day.",
      jobs: ['fyers-auto', 'collect', 'news'],
    },
    {
      key: 'models', title: 'Models', icon: BrainCircuit,
      text: 'The 3-month model ranks the 100 most traded stocks. The intraday tracker and the daily calls run beside it and are only tracked.',
      jobs: ['track-train', 'track-snapshot', 'track-report', 'picks'],
      detail: model ? `Ranking model: ${model}` : null,
    },
    {
      key: 'sheet', title: 'Sheet', icon: ClipboardList,
      text: 'Data checks, the news gate and a tax-aware optimiser turn the ranking into the rebalance sheet: orders, limits and guardrails.',
      jobs: ['plan'],
    },
    {
      key: 'site', title: 'Site', icon: MonitorSmartphone,
      text: 'The web job writes seven JSON files. This site only reads them; it computes nothing that is not in a file. Its one write is a tradebook you choose to import on Today.',
      jobs: ['web'],
      detail: `${filesReady} of ${filesTotal} files loaded now`,
    },
  ]
  const byName = new Map(jobs.map((j) => [j.job, j]))
  const used = new Set(stages.flatMap((s) => s.jobs))
  const others = jobs.filter((j) => !used.has(j.job))

  return (
    <div className="flex flex-col gap-3 lg:gap-4">
      <ol className="grid gap-x-0 gap-y-0 xl:grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)_auto_minmax(0,1fr)_auto_minmax(0,1fr)]">
        {stages.map((s, i) => {
          const Icon = s.icon
          const chips = s.jobs
            .map((n) => byName.get(n))
            .filter((j): j is Job => j !== undefined)
            .sort((a, b) => (a.start ?? 0) - (b.start ?? 0))
          return (
            <li key={s.key} className="contents">
              <div className="card flex h-full min-w-0 flex-col p-4 sm:p-5">
                <div className="flex items-center gap-3">
                  <span aria-hidden className="flex size-9 shrink-0 items-center justify-center rounded-md border border-line-subtle bg-surface-2 text-fg-2">
                    <Icon size={18} strokeWidth={1.75} />
                  </span>
                  <div className="min-w-0">
                    <p className="text-overline text-fg-3">Step {i + 1}</p>
                    <h3 className="text-h3 text-fg-1">{s.title}</h3>
                  </div>
                </div>
                <p className="mt-3 text-small text-fg-2">{s.text}</p>
                {s.detail ? <p className="mt-2 text-[12.5px] leading-[18px] text-fg-3">{s.detail}</p> : null}
                {chips.length > 0 ? (
                  <ul aria-label={`${s.title}: scheduled jobs`} className="flex flex-wrap gap-1.5 pt-4">
                    {chips.map((j) => (
                      <JobChip key={j.job} job={j} />
                    ))}
                  </ul>
                ) : null}
              </div>
              {i < stages.length - 1 ? (
                <div aria-hidden className="flex items-center justify-center py-1.5 text-fg-3 xl:px-2 xl:py-0">
                  <ArrowRight {...ICON} className="max-xl:hidden" />
                  <ArrowDown {...ICON} className="xl:hidden" />
                </div>
              ) : null}
            </li>
          )
        })}
      </ol>

      {/* Where the pipeline stops: a person. */}
      <div className="flex flex-col gap-3 rounded-md border border-dashed border-line px-4 py-3.5 sm:flex-row sm:items-center sm:px-5">
        <span aria-hidden className="flex size-9 shrink-0 items-center justify-center rounded-md border border-line-subtle bg-surface-1 text-fg-2">
          <UserRound size={18} strokeWidth={1.75} />
        </span>
        <div className="min-w-0 flex-1">
          <p className="text-h3 text-fg-1">Then a person decides</p>
          <p className="mt-0.5 text-small text-fg-2">
            The pipeline stops at the sheet and this site. While the engine is in research mode its orders are tracked on paper; whatever
            is bought or sold, a person decides and does it by hand. {HONESTY_COPY['not-advice']}
          </p>
        </div>
        {others.length > 0 ? (
          <div className="flex shrink-0 flex-wrap items-center gap-2 text-[12.5px] leading-[18px] text-fg-3 sm:max-w-[40%] sm:justify-end">
            <span className="inline-flex items-center gap-1">
              Also every night
              <ArrowRight {...ICON_SM} size={12} />
            </span>
            <ul className="flex flex-wrap gap-1.5">
              {others.map((j) => (
                <JobChip key={j.job} job={j} />
              ))}
            </ul>
          </div>
        ) : null}
      </div>
    </div>
  )
}
