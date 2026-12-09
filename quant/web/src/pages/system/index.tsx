import { useMemo } from 'react'
import { useNow } from '@/lib/useNow'
import { hasPlan } from '@/data/types'
import { readyOr, useData } from '@/data/useData'
import { DataBoundary, EmptyState, Page, Reveal, Section, Skeleton } from '@/components/ui'
import { CalendarClock, ICON } from '@/components/ui/icons'
import { About, ReadingScores } from './components/About'
import { DataFilesTable, DataStatusBanner } from './components/DataFiles'
import { ExecutionCard } from './components/Execution'
import { HorizonsTable } from './components/Horizons'
import { Pipeline } from './components/Pipeline'
import { ScheduleTimeline } from './components/ScheduleTimeline'
import { FILES, axisFor, fileRows, parseJobs, scheduleNow, summarise, type FileStates } from './lib'

/**
 * System: did the server jobs run, how fresh is each file, what each horizon may do.
 * Seven separate useData calls, so one missing file costs one table row, never the page.
 */
export default function SystemPage() {
  const meta = useData('meta')
  const plan = useData('plan')
  const universe = useData('universe')
  const performance = useData('performance')
  const research = useData('research')
  const tracker = useData('tracker')
  const news = useData('news')
  const now = useNow()

  const states: FileStates = useMemo(
    () => ({ meta, plan, universe, performance, research, tracker, news }),
    [meta, plan, universe, performance, research, tracker, news],
  )
  const rows = useMemo(() => fileRows(states, now), [states, now])
  const summary = useMemo(() => summarise(rows), [rows])

  const metaData = readyOr(meta)
  const planData = readyOr(plan)
  const jobs = useMemo(() => parseJobs(metaData?.schedule ?? []), [metaData])
  const axis = useMemo(() => axisFor(jobs), [jobs])
  const clock = useMemo(() => (metaData ? scheduleNow(jobs, now) : null), [metaData, jobs, now])
  const webJob = jobs.find((j) => j.job === 'web') ?? null
  const ready = rows.filter((r) => r.stamp !== null).length

  return (
    <Page title="System" description="Server jobs, data freshness and what each horizon is allowed to do.">
      <Reveal>
        <DataStatusBanner summary={summary} now={now} webJob={webJob} clock={clock} />
      </Reveal>

      <Section title="Data files" description="Every page reads from these seven files. Each says when it was built and what date it describes.">
        <Reveal delay={0.04}>
          <DataFilesTable
            rows={rows}
            now={now}
            source={planData && hasPlan(planData) && planData.source ? planData.source : null}
            webTime={webJob && webJob.start !== null ? webJob.time : null}
          />
        </Reveal>
      </Section>

      <Section title="Daily schedule" description="What the server does through the day, in IST.">
        <DataBoundary state={meta} file="meta" skeleton={<Skeleton variant="table" rows={8} />}>
          {() =>
            jobs.length > 0 && clock ? (
              <Reveal>
                <ScheduleTimeline jobs={jobs} axis={axis} clock={clock} now={now} />
              </Reveal>
            ) : (
              <EmptyState
                variant="card"
                icon={<CalendarClock {...ICON} size={18} />}
                title="No schedule listed"
                body="meta.json has no schedule block yet. The jobs still run on the server; they are just not described here."
              />
            )
          }
        </DataBoundary>
      </Section>

      <Section title="How it flows" description="From market data to this page. Each step names the jobs that do it.">
        <Reveal>
          <Pipeline jobs={jobs} model={readyOr(universe)?.model || null} filesReady={ready} filesTotal={FILES.length} />
        </Reveal>
      </Section>

      <div className="grid gap-6 lg:gap-8 xl:grid-cols-12 xl:gap-4">
        <Section title="Horizons" description="What the system forecasts, and what it is allowed to act on." className="flex flex-col xl:col-span-7">
          <div className="flex flex-1 flex-col gap-3 lg:gap-4">
            <DataBoundary state={meta} file="meta" skeleton={<Skeleton variant="table" rows={6} />}>
              {(m) => (
                <>
                  <Reveal>
                    <HorizonsTable horizons={m.horizons} />
                  </Reveal>
                  <Reveal>
                    <ExecutionCard ex={m.execution} />
                  </Reveal>
                </>
              )}
            </DataBoundary>
            <Reveal delay={0.04}>
              <ReadingScores universe={readyOr(universe)} />
            </Reveal>
          </div>
        </Section>
        <Section title="About" description="What this is, and what it is not." className="flex flex-col xl:col-span-5">
          <Reveal className="flex flex-1 flex-col">
            <About meta={metaData} className="flex-1" />
          </Reveal>
        </Section>
      </div>
    </Page>
  )
}
