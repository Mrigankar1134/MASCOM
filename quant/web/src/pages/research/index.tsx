import { useData } from '@/data/useData'
import type { Research } from '@/data/types'
import { HONESTY_COPY } from '@/components/domain'
import { DataBoundary, Reveal, Section, Skeleton } from '@/components/ui'
import { ICON_SM, Scale } from '@/components/ui/icons'
import { AccountSize } from './components/AccountSize'
import { EventStudy } from './components/EventStudy'
import { RobustnessChecks } from './components/RobustnessChecks'
import { SurvivorshipGap } from './components/SurvivorshipGap'
import { VariantLadder } from './components/VariantLadder'
import { ActiveRules, AdoptedVerdicts, RejectedVerdicts } from './components/VerdictBoard'

function ResearchSkeleton() {
  return (
    <div className="flex flex-col gap-6 lg:gap-8">
      <div className="grid gap-3 sm:grid-cols-2 lg:gap-4 xl:grid-cols-4">
        {[0, 1, 2, 3].map((i) => (
          <Skeleton key={i} variant="block" height={132} />
        ))}
      </div>
      <Skeleton variant="table" rows={5} />
      <Skeleton variant="chart" height={420} />
    </div>
  )
}

function ResearchBody({ r }: { r: Research }) {
  return (
    <>
      <ActiveRules rules={r.active_rules ?? []} />
      <AdoptedVerdicts verdicts={r.verdicts} />
      <RejectedVerdicts verdicts={r.verdicts} />

      <p className="flex max-w-[120ch] items-start gap-1.5 text-small text-fg-2">
        <Scale {...ICON_SM} className="mt-[3px] shrink-0 text-fg-3" />
        <span>
          Two caveats apply to everything below. {HONESTY_COPY.momentum} {HONESTY_COPY.survivorship}
          {r.notes ? <span className="text-fg-3"> {r.notes}</span> : null}
        </span>
      </p>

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

/** Evidence → Research: what is running, what was adopted, what was rejected, and how robust the result is. */
export default function ResearchTab() {
  const research = useData('research')
  return (
    <DataBoundary state={research} file="research" skeleton={<ResearchSkeleton />}>
      {(r) => <ResearchBody r={r} />}
    </DataBoundary>
  )
}
