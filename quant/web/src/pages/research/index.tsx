import { readyOr, useData } from '@/data/useData'
import type { Research } from '@/data/types'
import { HONESTY_COPY } from '@/components/domain'
import { Callout, DataBoundary, Page, Reveal, Section, Skeleton } from '@/components/ui'
import { ICON, Scale } from '@/components/ui/icons'
import { AccountSize } from './components/AccountSize'
import { EventStudy } from './components/EventStudy'
import { RobustnessChecks } from './components/RobustnessChecks'
import { SurvivorshipGap } from './components/SurvivorshipGap'
import { VariantLadder } from './components/VariantLadder'
import { VerdictBoard } from './components/VerdictBoard'

function ResearchSkeleton() {
  return (
    <div className="flex flex-col gap-6 lg:gap-8">
      <div className="grid gap-3 md:grid-cols-2 lg:gap-4 xl:grid-cols-4">
        {[0, 1, 2, 3].map((i) => (
          <Skeleton key={i} variant="block" height={300} />
        ))}
      </div>
      <Skeleton variant="chart" height={520} />
      <div className="grid gap-3 lg:grid-cols-2 lg:gap-4">
        <Skeleton variant="table" rows={6} />
        <Skeleton variant="chart" height={280} />
      </div>
      <Skeleton variant="table" rows={5} />
    </div>
  )
}

function ResearchBody({ r }: { r: Research }) {
  return (
    <>
      <VerdictBoard verdicts={r.verdicts} />

      <Section
        id="ladder"
        title="The model ladder"
        description="Each variant changes one thing. Judge it by the size-neutral edge, not the raw one."
      >
        <Reveal>
          <VariantLadder ladder={r.ladder} />
        </Reveal>
      </Section>

      <Section id="robustness" title="Robustness" description="How much of the result is skill, how much is momentum, and how much is the stock list.">
        <div className="grid gap-3 lg:grid-cols-2 lg:gap-4">
          <Reveal>
            <RobustnessChecks checks={r.robustness} />
          </Reveal>
          <Reveal delay={0.03}>
            <SurvivorshipGap years={r.survivorship} />
          </Reveal>
        </div>
      </Section>

      <Section id="events" title="Events and account size" description="Whether filings can be traded on, and what whole shares cost a small account.">
        <div className="grid gap-3 min-[1360px]:grid-cols-12 lg:gap-4">
          <Reveal className="min-w-0 min-[1360px]:col-span-8">
            <EventStudy events={r.events} />
          </Reveal>
          <Reveal className="min-w-0 min-[1360px]:col-span-4" delay={0.03}>
            <AccountSize accounts={r.accounts} />
          </Reveal>
        </div>
      </Section>
    </>
  )
}

/** Research: what was tested, what was adopted, what was rejected, and how robust the result is. */
export default function ResearchPage() {
  const research = useData('research')
  const notes = readyOr(research)?.notes

  return (
    <Page title="Research" description="What was tested, what was adopted, what was rejected.">
      <Callout tone="neutral" title="Two caveats apply to everything on this page" icon={<Scale {...ICON} />}>
        <ul className="mt-1 flex max-w-[92ch] flex-col gap-1.5">
          <li>{HONESTY_COPY.momentum}</li>
          <li>{HONESTY_COPY.survivorship}</li>
        </ul>
        {notes ? <p className="mt-2 text-[12.5px] leading-[18px] text-fg-3">{notes}</p> : null}
      </Callout>

      <DataBoundary state={research} file="research" skeleton={<ResearchSkeleton />}>
        {(r) => <ResearchBody r={r} />}
      </DataBoundary>
    </Page>
  )
}
