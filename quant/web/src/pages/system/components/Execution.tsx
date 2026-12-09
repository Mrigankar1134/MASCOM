import type { Execution } from '@/data/types'
import { Card, CardHeader } from '@/components/ui'

const bps = (x: number | null | undefined) => (x == null ? '—' : `${x > 0 ? '+' : ''}${x.toFixed(1)} bps`)

/** Real fills against the plan's reference prices, and against the 0.20% a side the backtests assume. */
export function ExecutionCard({ ex }: { ex: Execution | undefined }) {
  if (!ex) return null
  const over = ex.total_bps != null && ex.total_bps > ex.model_bps
  return (
    <Card className="flex flex-col">
      <CardHeader
        as="h3"
        title="Live execution vs the model"
        description={`Your synced fills against the sheet's reference price. The backtests assume ${ex.model_bps.toFixed(0)} bps a side for charges and slippage together.`}
        className="mb-3"
      />
      {ex.n === 0 ? (
        <p className="text-small text-fg-2">No trades synced yet. Import a tradebook on Today and each fill is measured here.</p>
      ) : (
        <>
          <dl className="grid grid-cols-3 gap-3">
            <div><dt className="text-overline text-fg-3">Slippage</dt><dd className="tnum text-h3 text-fg-1">{bps(ex.slippage_bps)}</dd></div>
            <div><dt className="text-overline text-fg-3">Charges</dt><dd className="tnum text-h3 text-fg-1">{bps(ex.charges_bps)}</dd></div>
            <div>
              <dt className="text-overline text-fg-3">Total</dt>
              <dd className={`tnum text-h3 ${over ? 'text-neg' : 'text-fg-1'}`}>{bps(ex.total_bps)}</dd>
            </div>
          </dl>
          <p className="mt-2 text-small text-fg-2">
            {ex.n} fills synced; {ex.matched ?? 0} matched to a sheet.{' '}
            {ex.total_bps == null ? '' : over ? 'Above the model assumption: the backtests flatter you.' : 'Within the model assumption.'}
          </p>
        </>
      )}
    </Card>
  )
}
