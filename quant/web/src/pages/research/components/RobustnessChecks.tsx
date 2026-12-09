import type { RobustnessCheck } from '@/data/types'
import { Card, CardHeader, EmptyState } from '@/components/ui'
import { ICON_SM, Scale } from '@/components/ui/icons'
import { tidy } from './tidy'

/**
 * Factor attribution, overfitting and survivorship tests. Neutral throughout: the verdict is
 * the producer's sentence, and no tone is inferred from it.
 */
export function RobustnessChecks({ checks }: { checks: RobustnessCheck[] }) {
  return (
    <Card className="flex h-full flex-col">
      <CardHeader
        title="Does it survive scrutiny?"
        description="Factor attribution, overfitting and survivorship tests."
        className="mb-2"
      />
      {checks.length === 0 ? (
        <EmptyState title="No robustness checks yet" body="research.json has no robustness rows." />
      ) : (
        <ul className="flex flex-1 flex-col justify-between">
          {checks.map((c) => (
            <li key={c.check} className="border-t border-line-subtle py-2.5 first:border-t-0 last:pb-0">
              {/* The value is the producer's own string and can be a whole clause: it wraps, and drops under the check when it must. */}
              <div className="flex flex-wrap items-baseline justify-between gap-x-5 gap-y-0.5">
                <p className="min-w-0 flex-1 basis-56 text-small text-fg-1">{tidy(c.check)}</p>
                <p className="tnum min-w-0 max-w-full font-mono text-[13.5px] font-semibold leading-5 text-fg-1 [overflow-wrap:anywhere] sm:max-w-[24rem] sm:text-right">{tidy(c.value)}</p>
              </div>
              <p className="mt-0.5 flex items-start gap-1.5 text-small text-fg-2">
                <Scale {...ICON_SM} className="mt-[3px] shrink-0 text-fg-3" />
                <span>{tidy(c.verdict)}</span>
              </p>
            </li>
          ))}
        </ul>
      )}
    </Card>
  )
}
