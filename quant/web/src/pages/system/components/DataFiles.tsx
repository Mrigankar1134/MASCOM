import { cn } from '@/lib/cn'
import { fmtAge, fmtStampIST, fmtStampShortIST } from '@/lib/dates'
import { DASH } from '@/lib/format'
import { Badge, Button, Card, DataTable, Tooltip, type Column } from '@/components/ui'
import {
  Check, CircleAlert, CircleCheck, Clock, Database, History, ICON, ICON_SM, RefreshCw, TriangleAlert,
} from '@/components/ui/icons'
import { TONE_SOLID, TONE_TEXT } from '@/components/ui/tone'
import { fmtIn, type DataSummary, type FileRow, type ScheduleNow, type Job } from '../lib'

// ---------------------------------------------------------------- banner
export interface DataStatusBannerProps {
  summary: DataSummary
  now: Date
  /** The job that rebuilds the site's data, when meta.json lists it. */
  webJob: Job | null
  /** Where the clock is in the schedule; null while meta.json is loading or missing. */
  clock: ScheduleNow | null
}

const BANNER_ICON = { pos: CircleCheck, warn: TriangleAlert, neg: CircleAlert, neutral: Database } as const

/** The answer to "is the data current?": one word, one sentence, the last build and the next one. */
export function DataStatusBanner({ summary, now, webJob, clock }: DataStatusBannerProps) {
  const Icon = BANNER_ICON[summary.tone]
  const nextIn =
    webJob && webJob.start !== null && clock
      ? webJob.start > clock.minute
        ? webJob.start - clock.minute
        : webJob.start + 1440 - clock.minute
      : null
  return (
    <section aria-label="Data status" className="card relative overflow-hidden">
      <span aria-hidden className={cn('absolute inset-y-0 left-0 w-[3px]', summary.tone === 'neutral' ? 'bg-line-strong' : TONE_SOLID[summary.tone])} />
      <div className="flex flex-col gap-5 py-5 pl-6 pr-5 sm:py-6 sm:pl-7 sm:pr-6 lg:flex-row lg:items-center lg:justify-between lg:gap-10">
        <div className="min-w-0" aria-live="polite">
          <p className="text-overline text-fg-3">Data status</p>
          {summary.loading ? (
            <div aria-hidden className="mt-3">
              <div className="qm-skeleton h-8 w-40" />
              <div className="qm-skeleton mt-3 h-3.5 w-80 max-w-full" />
            </div>
          ) : (
            <>
              <div className="mt-2 flex items-center gap-3">
                <Icon aria-hidden size={28} strokeWidth={1.75} className={cn('shrink-0', TONE_TEXT[summary.tone])} />
                <p className="text-display text-fg-1">{summary.word}</p>
              </div>
              <p className="mt-2 max-w-[64ch] text-body text-fg-2">{summary.sentence}</p>
            </>
          )}
        </div>
        <div className="shrink-0 border-t border-line-subtle pt-4 lg:min-w-[380px] lg:border-l lg:border-t-0 lg:pl-10 lg:pt-0">
          <dl className="grid grid-cols-2 gap-x-8 gap-y-3">
            <div className="min-w-0">
              <dt className="text-overline text-fg-3">Last build</dt>
              <dd className="mt-1 text-h3 text-fg-1">
                {summary.lastBuild ? (
                  <>
                    <span className="tnum">{fmtStampShortIST(summary.lastBuild)}</span>
                    <span className="mt-0.5 block text-small font-normal text-fg-3">{fmtAge(summary.lastBuild, now)}</span>
                  </>
                ) : (
                  <span className="text-fg-3">{DASH}</span>
                )}
              </dd>
            </div>
            <div className="min-w-0">
              <dt className="text-overline text-fg-3">Next rebuild</dt>
              <dd className="mt-1 text-h3 text-fg-1">
                {webJob && webJob.start !== null ? (
                  <>
                    <span className="tnum">{webJob.time} IST</span>
                    <span className="mt-0.5 block text-small font-normal text-fg-3">
                      {nextIn !== null ? `${fmtIn(nextIn)}, every evening` : 'Every evening'}
                    </span>
                  </>
                ) : (
                  <span className="text-fg-3">{DASH}</span>
                )}
              </dd>
            </div>
          </dl>
        </div>
      </div>
    </section>
  )
}

// ---------------------------------------------------------------- table
const Bar = ({ w }: { w: string }) => <span aria-hidden className={cn('qm-skeleton inline-block h-3 align-middle', w)} />

function HealthBadge({ row }: { row: FileRow }) {
  switch (row.health) {
    case 'loading':
      return <Bar w="w-16" />
    case 'missing':
      return (
        <span className="inline-flex items-center gap-2">
          <Badge tone="neg" icon={<CircleAlert {...ICON_SM} size={12} />}>Missing</Badge>
          {row.retry ? (
            <Button variant="soft" size="sm" onClick={row.retry} icon={<RefreshCw {...ICON_SM} size={13} />} className="h-7 px-2 text-[12.5px] max-lg:h-9 max-lg:px-3">
              Retry
            </Button>
          ) : null}
        </span>
      )
    case 'fresh':
      return <Badge tone="pos" icon={<Check {...ICON_SM} size={12} strokeWidth={2.25} />}>Fresh</Badge>
    case 'old':
      return (
        <Tooltip content="Older than 30 hours: it missed the last evening rebuild.">
          <span tabIndex={0} className="inline-flex rounded-sm">
            <Badge tone="warn" icon={<Clock {...ICON_SM} size={12} />}>Over a day old</Badge>
          </span>
        </Tooltip>
      )
    case 'stale':
      return (
        <Tooltip content="Older than 78 hours: several evening rebuilds were missed.">
          <span tabIndex={0} className="inline-flex rounded-sm">
            <Badge tone="warn" icon={<TriangleAlert {...ICON_SM} size={12} />}>Stale</Badge>
          </span>
        </Tooltip>
      )
    case 'ondemand':
      return (
        <Tooltip content="Rebuilt only when the research is re-run, so its age is not a fault.">
          <span tabIndex={0} className="inline-flex rounded-sm">
            <Badge tone="neutral" icon={<History {...ICON_SM} size={12} />}>On demand</Badge>
          </span>
        </Tooltip>
      )
  }
}

function FileName({ row }: { row: FileRow }) {
  return (
    <span className="flex flex-col py-2">
      <span className="font-mono text-[13px] font-medium leading-5 text-fg-1">
        {row.name}
        <span className="text-fg-3">.json</span>
      </span>
      <span className="text-[12px] leading-4 text-fg-3">{row.feeds}</span>
    </span>
  )
}

const dash = <span className="text-fg-3">{DASH}</span>

export interface DataFilesTableProps {
  rows: FileRow[]
  now: Date
  /** plan.source: where the sheet came from. */
  source: string | null
  /** The web job's time from meta.schedule ("20:40"), when known. */
  webTime: string | null
}

/** Seven rows, one per file. A file that fails to load keeps its row, marked Missing with a retry. */
export function DataFilesTable({ rows, now, source, webTime }: DataFilesTableProps) {
  const daily = rows.filter((r) => r.cadence === 'daily').length
  const columns: Column<FileRow>[] = [
    { id: 'file', header: 'File', accessor: (r) => r.name, sortable: false, cell: (r) => <FileName row={r} /> },
    {
      id: 'cadence', header: 'Rebuilt', accessor: (r) => r.cadence, sortable: false, hideBelow: 'lg',
      cell: (r) => <span className="text-fg-2">{r.cadence === 'daily' ? 'Every evening' : 'With the research'}</span>,
    },
    {
      id: 'built', header: 'Built', accessor: (r) => r.stamp, sortable: false,
      cell: (r) =>
        r.health === 'loading' ? <Bar w="w-28" /> : r.stamp ? <span className="tnum" title={fmtStampIST(r.stamp)}>{fmtStampShortIST(r.stamp)}</span> : dash,
    },
    {
      id: 'age', header: 'Age', accessor: (r) => r.hours, sortable: false,
      cell: (r) => (r.health === 'loading' ? <Bar w="w-12" /> : r.stamp ? <span className="text-fg-2">{fmtAge(r.stamp, now)}</span> : dash),
    },
    {
      id: 'asof', header: 'As of', accessor: (r) => r.asOf, sortable: false,
      cell: (r) =>
        r.health === 'loading' ? (
          <Bar w="w-20" />
        ) : r.asOf ? (
          <span className="flex flex-col py-2">
            <span className="tnum leading-5">{r.asOf}</span>
            <span className="text-[12px] leading-4 text-fg-3">{r.asOfLabel}</span>
          </span>
        ) : r.asOfLabel ? (
          <span className="text-fg-3">{r.asOfLabel}</span>
        ) : (
          dash
        ),
    },
    { id: 'state', header: 'State', accessor: (r) => r.health, sortable: false, cell: (r) => <HealthBadge row={r} /> },
  ]

  return (
    <Card padding="none" className="overflow-hidden">
      <DataTable
        columns={columns}
        rows={rows}
        rowKey={(r) => r.name}
        caption="Data files: when each was built, how old it is and what date it describes"
        stickyHeader={false}
        mobileCard={(r) => (
          <div className="flex flex-col gap-2">
            <div className="flex items-start justify-between gap-3">
              <FileName row={r} />
              <span className="pt-2"><HealthBadge row={r} /></span>
            </div>
            {r.health === 'missing' ? (
              <p className="text-[12.5px] leading-[18px] text-fg-3">
                <span className="font-mono text-[12px]">{r.error?.message}</span>
              </p>
            ) : r.health === 'loading' ? null : (
              <dl className="grid grid-cols-2 gap-x-4 text-[12.5px] leading-[18px]">
                <div>
                  <dt className="text-fg-3">Built</dt>
                  <dd className="tnum text-fg-1">{fmtStampShortIST(r.stamp)}</dd>
                  <dd className="text-fg-3">{fmtAge(r.stamp, now)}</dd>
                </div>
                <div>
                  <dt className="text-fg-3">{r.asOf ? r.asOfLabel : 'As of'}</dt>
                  <dd className={r.asOf ? 'tnum text-fg-1' : 'text-fg-3'}>{r.asOf ?? r.asOfLabel ?? DASH}</dd>
                </div>
              </dl>
            )}
          </div>
        )}
      />
      <div className="flex flex-col gap-1.5 border-t border-line-subtle px-4 py-3 text-[12.5px] leading-[18px] text-fg-3 sm:px-5">
        <p>
          The web job rebuilds the {daily} daily files every evening{webTime ? ` at ${webTime} IST` : ''}, after the plan. On weekends and market holidays the build
          is new but the market date under "As of" does not move; that is expected. Performance and research are rewritten only when the
          research is re-run.
        </p>
        {source ? (
          <p className="flex items-start gap-1.5">
            <Database {...ICON} size={13} className="mt-[2.5px] shrink-0" />
            <span>
              Sheet source: <span className="font-mono text-[12px] text-fg-2">{source}</span>
            </span>
          </p>
        ) : null}
      </div>
    </Card>
  )
}
