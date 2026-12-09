import { useEffect, useRef, useState } from 'react'
import { copyText, downloadText, toCSV, type CsvColumn } from '@/lib/csv'
import type { Plan } from '@/data/types'
import { Button } from '@/components/ui'
import { Check, Copy, Download, ICON, TriangleAlert } from '@/components/ui/icons'
import { plainNote, type BlotterRow } from '../lib'

// Machine-readable output (clipboard, CSV): plain decimals, no digit grouping, ASCII minus.
const r2 = (v: number) => v.toFixed(2)

/** One line per order to place: action, ticker, signed quantity, limit low, limit high (tab-separated, no header). */
export function ordersTSV(rows: BlotterRow[]): string {
  return rows
    .filter((r) => r.order.qty !== 0)
    .map((r) => [r.order.action, r.ticker, r.order.qty, r2(r.order.limit_low), r2(r.order.limit_high)].join('\t'))
    .join('\n')
}

const CSV_COLUMNS: CsvColumn<BlotterRow>[] = [
  { header: 'action', value: (r) => r.order.action },
  { header: 'ticker', value: (r) => r.ticker },
  { header: 'sector', value: (r) => r.order.sector },
  { header: 'qty', value: (r) => r.order.qty },
  { header: 'target_qty', value: (r) => r.order.target_qty },
  { header: 'ref_price', value: (r) => r2(r.order.price) },
  { header: 'limit_low', value: (r) => r2(r.order.limit_low) },
  { header: 'limit_high', value: (r) => r2(r.order.limit_high) },
  { header: 'target_weight', value: (r) => r.order.target_weight },
  { header: 'tier', value: (r) => r.order.tier },
  { header: 'z', value: (r) => r.order.z },
  { header: 'drivers', value: (r) => r.drivers.join('; ') },
  { header: 'risk_share', value: (r) => r.risk },
  { header: 'note', value: (r) => plainNote(r.order.note) },
  { header: 'flag', value: (r) => r.flag?.raw ?? '' },
  { header: 'est_cost', value: (r) => r2(r.order.est_cost) },
  { header: 'timing', value: (r) => r.order.timing?.advice ?? '' },
  { header: 'timing_source', value: (r) => r.order.timing?.source ?? '' },
  { header: 'timing_at', value: (r) => r.order.timing?.at ?? '' },
]

type CopyState = 'idle' | 'copied' | 'failed'

/** Sheet exports: copy the order lines as tab-separated text, or download the whole sheet as CSV. */
export function OrderActions({ plan, rows }: { plan: Plan; rows: BlotterRow[] }) {
  const [state, setState] = useState<CopyState>('idle')
  const timer = useRef<number | null>(null)
  const live = rows.filter((r) => r.order.qty !== 0).length

  useEffect(() => () => {
    if (timer.current !== null) window.clearTimeout(timer.current)
  }, [])

  const onCopy = async () => {
    const ok = await copyText(ordersTSV(rows))
    setState(ok ? 'copied' : 'failed')
    if (timer.current !== null) window.clearTimeout(timer.current)
    timer.current = window.setTimeout(() => setState('idle'), 2000)
  }
  const onCsv = () => downloadText(`quantmodel-orders-${plan.date}.csv`, toCSV(rows, CSV_COLUMNS))

  return (
    <>
      <Button
        variant="soft"
        size="sm"
        onClick={onCopy}
        disabled={live === 0}
        title={live === 0 ? 'No orders to copy on this sheet' : `Copy ${live} orders as tab-separated lines: action, ticker, quantity, limit low, limit high`}
        icon={
          state === 'copied' ? (
            <Check {...ICON} className="text-pos" />
          ) : state === 'failed' ? (
            <TriangleAlert {...ICON} className="text-warn" />
          ) : (
            <Copy {...ICON} />
          )
        }
        className="min-w-[7.75rem]"
      >
        <span aria-live="polite">{state === 'copied' ? 'Copied' : state === 'failed' ? 'Copy failed' : 'Copy orders'}</span>
      </Button>
      <Button variant="soft" size="sm" onClick={onCsv} disabled={rows.length === 0} icon={<Download {...ICON} />} title="Download every line of the sheet as a CSV file">
        CSV
      </Button>
    </>
  )
}
