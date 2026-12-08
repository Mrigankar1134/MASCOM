import { Card, CardHeader, EmptyState } from '@/components/ui'

const EXPLAIN: [RegExp, string][] = [
  [/train/i, 'Fits the model on earlier sessions only.'],
  [/predict/i, 'Scores every stock and writes the prediction to a ledger before the outcome exists.'],
  [/compare/i, 'After the close, measures the predictions against what happened.'],
]

function parse(step: string): { time: string; text: string; note: string | null } {
  const m = /^(\S+)\s+(.*)$/.exec(step.trim())
  const time = (m ? m[1] : step).replace(/-/g, '–')
  const raw = m ? m[2] : ''
  const text = raw ? raw.charAt(0).toUpperCase() + raw.slice(1) : ''
  const note = EXPLAIN.find(([re]) => re.test(raw))?.[1] ?? null
  return { time, text, note }
}

/** The tracker's day, as the producer lists it: time in mono, then what happens. */
export function Schedule({ steps }: { steps: string[] }) {
  return (
    <Card className="flex h-full flex-col">
      <CardHeader title="Daily schedule" description="Times are IST on the server. The tracker predicts and records; it never places orders." />
      {steps.length === 0 ? (
        <EmptyState title="No schedule listed" body="tracker.json has no schedule yet." />
      ) : (
        <ol className="flex flex-col">
          {steps.map((s, i) => {
            const { time, text, note } = parse(s)
            const last = i === steps.length - 1
            return (
              <li key={s} className="relative flex gap-3.5 pb-5 last:pb-0">
                {!last ? <span aria-hidden className="absolute bottom-0 left-[11px] top-6 w-px bg-line" /> : null}
                <span
                  aria-hidden
                  className="tnum relative z-[1] flex size-[23px] shrink-0 items-center justify-center rounded-full border border-line bg-surface-2 text-[11.5px] font-semibold text-fg-2"
                >
                  {i + 1}
                </span>
                <div className="min-w-0 pt-px">
                  <p className="flex flex-wrap items-baseline gap-x-2.5 gap-y-0.5">
                    <span className="text-mono font-medium text-fg-1">{time}</span>
                    <span className="text-small font-medium text-fg-1">{text}</span>
                  </p>
                  {note ? <p className="mt-0.5 text-[12.5px] leading-[18px] text-fg-3">{note}</p> : null}
                </div>
              </li>
            )
          })}
        </ol>
      )}
    </Card>
  )
}
