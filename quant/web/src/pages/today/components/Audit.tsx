import { cn } from '@/lib/cn'
import { DASH, fmtINR } from '@/lib/format'
import { useElementSize } from '@/lib/useElementSize'
import { tidy } from '@/lib/text'
import { bare } from '@/lib/ticker'
import type { Plan } from '@/data/types'
import { Badge, Card, CardHeader, EmptyState } from '@/components/ui'
import { Check, ICON, ICON_SM, Scale, ShieldCheck, TriangleAlert } from '@/components/ui/icons'
import { renderBold } from '../lib'

// ---------------------------------------------------------------- Guardrail audit
function PassBadge({ pass }: { pass: boolean }) {
  return pass ? (
    <Badge tone="pos" icon={<Check {...ICON_SM} size={12} strokeWidth={2.25} />}>Pass</Badge>
  ) : (
    <Badge tone="warn" icon={<TriangleAlert {...ICON_SM} size={12} />}>Check</Badge>
  )
}

/** The sheet's own audit. Values and limits are the producer's strings, shown as written (G12). */
export function GuardrailAudit({ plan }: { plan: Plan }) {
  const g = plan.guardrails
  const passed = g.filter((x) => x.pass).length
  const allPass = passed === g.length
  const [ref, { width }] = useElementSize<HTMLDivElement>()
  // Below this card width four columns no longer fit: each check becomes a two-line list item.
  const stacked = width > 0 && width < 620
  const th = 'h-9 whitespace-nowrap border-b border-line bg-surface-2 px-3 text-[12px] font-medium tracking-[0.01em] text-fg-2'
  const td = 'border-b border-line-subtle px-3 py-2.5 align-middle group-last/row:border-b-0'
  return (
    <Card padding="none" className="flex h-full flex-col overflow-hidden">
      <CardHeader
        className="mb-0 px-4 pb-4 pt-4 sm:px-5 sm:pt-5"
        as="h2"
        title="Guardrail audit"
        description="Hard limits the optimiser must respect, re-checked on the finished plan."
        actions={
          g.length > 0 ? (
            <Badge
              tone={allPass ? 'pos' : 'warn'}
              size="md"
              icon={allPass ? <ShieldCheck {...ICON_SM} /> : <TriangleAlert {...ICON_SM} />}
            >
              {passed} of {g.length} pass
            </Badge>
          ) : null
        }
      />
      <div ref={ref} className="flex-1 border-t border-line-subtle">
        {g.length > 0 && stacked ? (
          <ul aria-label="Guardrail audit">
            {g.map((x) => (
              <li key={x.metric} className="border-b border-line-subtle px-4 py-3 last:border-b-0 sm:px-5">
                <div className="flex items-start justify-between gap-3">
                  <span className="min-w-0 text-small text-fg-1">{x.metric}</span>
                  <PassBadge pass={x.pass} />
                </div>
                <p className="tnum mt-1 text-small">
                  <span className="font-medium text-fg-1">{x.value ? tidy(x.value) : DASH}</span>
                  <span className="text-fg-3"> · {x.limit ? <>limit <span className="text-fg-2">{tidy(x.limit)}</span></> : 'no limit, for information'}</span>
                </p>
              </li>
            ))}
          </ul>
        ) : g.length > 0 ? (
          <table className="w-full text-[13px] leading-5 text-fg-1">
            <caption className="sr-only">Guardrail audit: each check, the plan's value, the limit and whether it passes</caption>
            <thead>
              <tr>
                <th scope="col" className={cn(th, 'pl-4 text-left sm:pl-5')}>Check</th>
                <th scope="col" className={cn(th, 'text-right')}>Plan</th>
                <th scope="col" className={cn(th, 'text-left')}>Limit</th>
                <th scope="col" className={cn(th, 'pr-4 text-right sm:pr-5')}>Status</th>
              </tr>
            </thead>
            <tbody>
              {g.map((x) => (
                <tr key={x.metric} className="group/row transition-colors duration-[120ms] ease-standard hover:bg-surface-2">
                  <th scope="row" className={cn(td, 'pl-4 text-left font-normal sm:pl-5')}>
                    {x.metric}
                  </th>
                  <td className={cn(td, 'tnum whitespace-nowrap text-right font-medium text-fg-1')}>{x.value ? tidy(x.value) : DASH}</td>
                  <td className={cn(td, 'tnum text-fg-2')}>{x.limit ? tidy(x.limit) : <span className="text-fg-3">{DASH}</span>}</td>
                  <td className={cn(td, 'pr-4 text-right sm:pr-5')}>
                    <PassBadge pass={x.pass} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <EmptyState icon={<ShieldCheck {...ICON} size={18} />} title="No audit in this sheet" body="The guardrail table appears once the sheet has target weights." />
        )}
      </div>
      <p className="border-t border-line-subtle px-4 py-3 text-[12.5px] leading-[18px] text-fg-3 sm:px-5">
        Limits are checked on the plan after whole-share rounding.
      </p>
    </Card>
  )
}

// ---------------------------------------------------------------- Tax ideas
export function TaxIdeas({ plan }: { plan: Plan }) {
  const ideas = plan.tax_ideas
  const { stcg, ltcg } = plan.realized_this_fy
  const hasRealized = typeof stcg === 'number' || typeof ltcg === 'number'
  return (
    <Card className="flex h-full flex-col">
      <CardHeader
        as="h2"
        title="Tax ideas"
        description="Optional. India has no wash-sale rule, but check with your tax adviser."
        actions={ideas.length > 0 ? <Badge tone="neutral" size="md">{ideas.length}</Badge> : null}
      />
      {ideas.length > 0 ? (
        <ul className="flex flex-col">
          {ideas.map((idea, i) => {
            const m = /^([A-Z0-9&\-]+):\s*(.*)$/s.exec(idea)
            return (
              <li key={i} className="flex gap-3 border-b border-line-subtle py-2.5 first:pt-0 last:border-b-0">
                <Scale {...ICON} className="mt-0.5 shrink-0 text-fg-3" />
                <p className="min-w-0 text-small text-fg-2">
                  {m ? <span className="mr-1.5 font-mono text-[13px] font-medium text-fg-1">{bare(m[1])}</span> : null}
                  {renderBold(m ? m[2] : idea)}
                </p>
              </li>
            )
          })}
        </ul>
      ) : (
        <div className="flex flex-1 items-center rounded-md border border-dashed border-line px-4 py-5">
          <EmptyState
            align="start"
            className="py-0"
            icon={<Scale {...ICON} size={18} />}
            title="No tax ideas on this sheet"
            body={
              plan.holdings_file
                ? 'No lot is worth selling and buying back for tax on this sheet.'
                : 'Ideas need tax lots. They appear once a tradebook has been imported, so the sheet knows what was bought and when.'
            }
          />
        </div>
      )}
      <div className="mt-4 border-t border-line-subtle pt-3.5">
        <p className="text-overline text-fg-3">Realised this financial year</p>
        {hasRealized ? (
          <dl className="mt-2 grid grid-cols-2 gap-3">
            <div>
              <dt className="text-[12.5px] text-fg-3">Short-term gains</dt>
              <dd className="tnum mt-0.5 text-h3 text-fg-1">{fmtINR(stcg)}</dd>
            </div>
            <div>
              <dt className="text-[12.5px] text-fg-3">Long-term gains</dt>
              <dd className="tnum mt-0.5 text-h3 text-fg-1">{fmtINR(ltcg)}</dd>
            </div>
          </dl>
        ) : (
          <p className="mt-1.5 text-small text-fg-2">Nothing recorded yet. Sales in an imported tradebook are totalled here.</p>
        )}
      </div>
    </Card>
  )
}
