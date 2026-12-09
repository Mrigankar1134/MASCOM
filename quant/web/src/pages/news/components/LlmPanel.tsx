import { fmtDate } from '@/lib/dates'
import { fmtInt } from '@/lib/format'
import type { LlmReadings } from '@/data/types'
import { EventClassBadge } from '@/components/domain'
import { Card, CardHeader } from '@/components/ui'

/**
 * The language model's second reading of filings the rules could not classify. A HARD_VETO here
 * blocks adding to the stock, like a rule-based veto; everything else is a flag.
 */
export function LlmPanel({ llm }: { llm: LlmReadings | undefined }) {
  if (!llm) return null
  const routine = llm.counts.ROUTINE ?? 0
  const total = Object.values(llm.counts).reduce((a, b) => a + b, 0)
  return (
    <Card className="flex flex-col">
      <CardHeader
        as="h2"
        title="Language-model reading"
        description={`Filings the rules left ambiguous, read by ${llm.model ?? 'a language model'}. Its HARD_VETO blocks adding, like the rules'; the rest are flags. If it fails, the rules stand.`}
        className="mb-3"
      />
      {total === 0 ? (
        <p className="text-small text-fg-2">No readings yet. They are written at 20:05 IST each evening.</p>
      ) : (
        <>
          <p className="mb-2 text-small text-fg-2">
            <span className="tnum text-fg-1">{fmtInt(total)}</span> filings read in the last three weeks;{' '}
            <span className="tnum text-fg-1">{fmtInt(routine)}</span> judged routine.
          </p>
          {llm.items.length === 0 ? (
            <p className="text-small text-fg-2">Nothing above routine.</p>
          ) : (
            <ul className="flex flex-col">
              {llm.items.slice(0, 8).map((r, i) => (
                <li key={`${r.ticker}-${r.session}-${i}`} className="border-t border-line-subtle py-2.5 first:border-t-0 first:pt-0">
                  <span className="flex flex-wrap items-center gap-x-2 gap-y-1">
                    <span className="font-mono text-[13px] font-medium leading-5 text-fg-1">{r.ticker}</span>
                    <EventClassBadge cls={r.llm_class} />
                    <span className="text-caption text-fg-3">
                      rules: {r.rule_class} · {fmtDate(r.session)}
                    </span>
                  </span>
                  <span className="mt-1 block text-small text-fg-2">
                    {r.link ? (
                      <a href={r.link} target="_blank" rel="noreferrer" className="hover:text-fg-1 hover:underline">
                        {r.reason}
                      </a>
                    ) : (
                      r.reason
                    )}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </Card>
  )
}
