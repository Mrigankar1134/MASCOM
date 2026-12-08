import type { CSSProperties } from 'react'
import { cn } from '@/lib/cn'
import { fmtTimeIST } from '@/lib/dates'
import { Card } from '@/components/ui'
import { Clock, ICON } from '@/components/ui/icons'
import { MARKET, fmtIn, hhmm, listAnd, runsOn, type Axis, type Job, type ScheduleNow } from '../lib'

/**
 * The daily job schedule as a timeline: one row per job, a dot for a single run and a bar for a window,
 * over a shared 08:00–24:00 axis with the market-hours band and the current IST time.
 *
 * One DOM, three layouts by container width (container queries, no JS):
 *   narrow  job and time, what it does, then a slim track under each row
 *   @xl     time | job + what | track
 *   @4xl    time | job | track | what
 * Every row carries its full text, so nothing depends on the marks or their colour.
 */

const ROW =
  'grid grid-cols-[minmax(0,1fr)_auto] gap-x-4 px-4 sm:px-5 [grid-template-areas:"job_time"_"what_what"_"track_track"] ' +
  '@xl:grid-cols-[5.75rem_minmax(0,13rem)_minmax(0,1fr)] @xl:[grid-template-areas:"time_job_track"_"._what_track"] ' +
  '@4xl:grid-cols-[5.75rem_8.25rem_minmax(0,1fr)_minmax(0,17rem)] @4xl:[grid-template-areas:"time_job_track_what"]'

const pos = (axis: Axis, minute: number) => ((minute - axis.start) / (axis.end - axis.start)) * 100

/** Hour labels and gridlines thin out as the track narrows: every hour, every second, every fourth. */
function hourClass(axis: Axis, h: number): string {
  const i = h - axis.start / 60
  if (i % 4 === 0) return 'block'
  if (i % 2 === 0) return 'hidden @xl:block'
  return 'hidden @5xl:block'
}

function Track({ axis, job, now, variant, resting = false }: { axis: Axis; job?: Job; now: number | null; variant: 'row' | 'head' | 'foot'; resting?: boolean }) {
  const left = (m: number): CSSProperties => ({ left: `${pos(axis, m)}%` })
  const nowIn = now !== null && now >= axis.start && now <= axis.end
  return (
    <div
      aria-hidden
      className={cn(
        'relative [grid-area:track]',
        variant === 'row' && 'mt-2.5 h-3 rounded-full bg-surface-2 @xl:mt-0 @xl:h-auto @xl:min-h-11 @xl:rounded-none @xl:bg-transparent',
        variant === 'head' && 'h-10',
        variant === 'foot' && 'h-7',
      )}
    >
      {/* Market hours: one band, continuous down the rows */}
      {variant !== 'foot' ? (
        <span
          className={cn(
            'absolute bg-neutral-soft',
            variant === 'head' ? 'bottom-0 top-[18px] rounded-t-sm' : 'inset-y-0',
          )}
          style={{ left: `${pos(axis, MARKET.open)}%`, width: `${pos(axis, MARKET.close) - pos(axis, MARKET.open)}%` }}
        />
      ) : null}

      {/* Hour gridlines (timeline layouts only) */}
      {variant === 'row'
        ? axis.hours.map((h) => (
            <span key={h} className={cn('absolute inset-y-0 w-px bg-chart-grid @max-xl:hidden!', hourClass(axis, h))} style={left(h * 60)} />
          ))
        : null}

      {variant === 'head' ? (
        <>
          <span
            className="absolute top-0 -translate-x-1/2 whitespace-nowrap text-[11px] font-medium leading-4 text-fg-3"
            style={left((MARKET.open + MARKET.close) / 2)}
          >
            Market hours
          </span>
          {axis.hours.map((h, i) => (
            <span
              key={h}
              className={cn(
                'absolute bottom-1.5 font-mono text-[11px] leading-4 text-fg-2',
                i === 0 ? 'translate-x-0' : i === axis.hours.length - 1 ? '-translate-x-full' : '-translate-x-1/2',
                hourClass(axis, h),
              )}
              style={left(h * 60)}
            >
              {String(h).padStart(2, '0')}
            </span>
          ))}
        </>
      ) : null}

      {/* Now: drawn under the job marks, so a mark is never cut by the line */}
      {nowIn && variant !== 'head' ? (
        <span className={cn('absolute w-0.5 -translate-x-1/2 rounded-full bg-accent', variant === 'foot' ? 'top-0 h-2' : 'inset-y-0 @max-xl:-inset-y-0.5')} style={left(now as number)} />
      ) : null}
      {/* The job itself */}
      {job && job.start !== null ? (
        job.end !== null ? (
          <span
            className={cn('absolute top-1/2 h-1.5 min-w-1.5 -translate-y-1/2 rounded-full @xl:h-2', job.feedsSite ? 'bg-accent' : 'bg-chart-muted', resting && 'opacity-40')}
            style={{ left: `${pos(axis, job.start)}%`, width: `${pos(axis, job.end) - pos(axis, job.start)}%` }}
          />
        ) : (
          <span
            className={cn(
              'absolute top-1/2 size-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full shadow-[0_0_0_2px_var(--surface-1)]',
              job.feedsSite ? 'bg-accent' : 'bg-chart-muted',
              resting && 'opacity-40',
            )}
            style={left(job.start)}
          />
        )
      ) : null}

      {nowIn && variant === 'foot' ? (
        <span
          className={cn(
            'absolute top-2 whitespace-nowrap rounded-xs bg-accent-soft px-1.5 font-mono text-[11px] font-medium leading-[18px] text-fg-1',
            pos(axis, now as number) < 10 ? 'translate-x-0' : pos(axis, now as number) > 90 ? '-translate-x-full' : '-translate-x-1/2',
          )}
          style={left(now as number)}
        >
          Now {hhmm(now as number)}
        </span>
      ) : null}
    </div>
  )
}

function Key({ children, mark }: { children: string; mark: 'dot' | 'bar' | 'accent' | 'band' | 'now' }) {
  return (
    <li className="flex items-center gap-1.5 whitespace-nowrap">
      {mark === 'dot' ? <span aria-hidden className="size-2 rounded-full bg-chart-muted" /> : null}
      {mark === 'bar' ? <span aria-hidden className="h-1.5 w-4 rounded-full bg-chart-muted" /> : null}
      {mark === 'accent' ? <span aria-hidden className="size-2 rounded-full bg-accent" /> : null}
      {mark === 'band' ? <span aria-hidden className="h-3 w-4 rounded-[2px] bg-neutral-soft shadow-[inset_0_0_0_1px_var(--line-subtle)]" /> : null}
      {mark === 'now' ? <span aria-hidden className="h-3 w-0.5 rounded-full bg-accent" /> : null}
      {children}
    </li>
  )
}

export interface ScheduleTimelineProps {
  jobs: Job[]
  axis: Axis
  clock: ScheduleNow
  now: Date
}

export function ScheduleTimeline({ jobs, axis, clock, now }: ScheduleTimelineProps) {
  const inAxis = clock.minute >= axis.start && clock.minute <= axis.end
  const minute = inAxis ? clock.minute : null
  const next = clock.next

  return (
    <Card padding="none" className="@container">
      {/* Where the clock is in the schedule */}
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-line-subtle px-4 py-3 text-small sm:px-5">
        <span className="inline-flex items-center gap-2 font-medium text-fg-1">
          <Clock {...ICON} className="text-accent-fg" />
          <span>
            Now <span className="tnum">{fmtTimeIST(now.toISOString())}</span> IST
          </span>
        </span>
        <span className="text-fg-2">
          {clock.active.length > 0 ? (
            <>
              In {clock.active.length === 1 ? 'its window' : 'their windows'}:{' '}
              <span className="font-mono text-[12.5px] text-fg-1">{listAnd(clock.active.map((j) => j.job))}</span>.{' '}
            </>
          ) : clock.weekend ? (
            'Weekend: market jobs rest. '
          ) : (
            'Nothing is scheduled at this minute. '
          )}
          {next ? (
            <>
              Next: <span className="font-mono text-[12.5px] text-fg-1">{next.job.job}</span> at{' '}
              <span className="tnum text-fg-1">{hhmm(next.job.start as number)}</span>
              {next.tomorrow ? ' tomorrow' : ''}, {fmtIn(next.inMinutes)}.
            </>
          ) : null}
        </span>
      </div>

      {/* Axis */}
      <div aria-hidden className={cn(ROW, 'items-end pt-3 text-[12px] leading-4 text-fg-3')}>
        <span className="hidden pb-1.5 [grid-area:time] @xl:block">Time</span>
        <span className="hidden pb-1.5 [grid-area:job] @xl:block">Job</span>
        <span className="hidden pb-1.5 [grid-area:what] @4xl:block">What it does</span>
        <Track axis={axis} now={minute} variant="head" />
      </div>

      <ul role="list" aria-label="Daily jobs, in IST">
        {jobs.map((j, i) => (
          <li
            key={`${j.job}-${i}`}
            className={cn(
              ROW,
              'border-t border-line-subtle py-3 transition-colors duration-[120ms] ease-standard hover:bg-surface-2/60 @xl:py-0 @4xl:items-center',
            )}
          >
            <span className="self-start font-mono text-[12.5px] leading-5 text-fg-2 [grid-area:time] @xl:pt-3 @4xl:self-center @4xl:pt-0">
              <span className="sr-only">{j.end !== null ? 'Window ' : 'Runs at '}</span>
              {j.time}
              <span className="sr-only"> IST: </span>
            </span>
            <span className="flex min-w-0 items-center gap-2 font-mono text-[13px] font-medium leading-5 text-fg-1 [grid-area:job] @xl:pt-3 @4xl:pt-0">
              <span className="truncate">{j.job}</span>
              {j.feedsSite ? (
                <span className="inline-flex shrink-0 items-center gap-1 whitespace-nowrap font-sans text-[11.5px] font-medium text-accent-fg @4xl:hidden">
                  <span aria-hidden className="size-1.5 rounded-full bg-accent" />
                  feeds this site
                </span>
              ) : null}
            </span>
            <span className="mt-0.5 min-w-0 text-small text-fg-2 [grid-area:what] @xl:mt-0 @xl:pb-3 @4xl:pb-0">
              <span className="sr-only">: </span>
              {j.what}
              {j.feedsSite ? <span className="hidden text-accent-fg @4xl:inline"> · feeds this site</span> : null}
              {!runsOn(j, clock.weekend) ? <span className="text-fg-3"> · rests today</span> : null}
            </span>
            {/* At the weekend the weekday jobs rest: their marks fade, the text stays. */}
            <Track axis={axis} job={j} now={minute} variant="row" resting={!runsOn(j, clock.weekend)} />
          </li>
        ))}
      </ul>

      {/* Now marker lane */}
      {minute !== null ? (
        <div aria-hidden className={cn(ROW, 'border-t border-line-subtle')}>
          <Track axis={axis} now={minute} variant="foot" />
        </div>
      ) : null}

      <div className="flex flex-col gap-2 border-t border-line-subtle px-4 py-3 text-[12.5px] leading-[18px] text-fg-3 sm:px-5">
        <ul className="flex flex-wrap items-center gap-x-4 gap-y-1.5 text-fg-2">
          <Key mark="dot">Runs once</Key>
          <Key mark="bar">Window: the job repeats or waits inside it</Key>
          <Key mark="accent">Feeds this site</Key>
          <Key mark="band">{`Market hours ${hhmm(MARKET.open)}–${hhmm(MARKET.close)}`}</Key>
          {minute !== null ? <Key mark="now">Now</Key> : null}
        </ul>
        <p>
          Times are IST on the server. Most jobs run Monday to Friday; web and backup run every day. The system collects, scores and
          reports; it never places orders.
        </p>
      </div>
    </Card>
  )
}
