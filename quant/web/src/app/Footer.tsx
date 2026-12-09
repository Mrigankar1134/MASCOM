import { fmtStampIST } from '@/lib/dates'
import { useData } from '@/data/useData'
import { HONESTY_COPY } from '@/components/domain'

/** Global footer: the honesty layer, on every page. */
export function Footer() {
  const meta = useData('meta')
  const disclaimer = meta.status === 'ready' ? meta.data.disclaimer : HONESTY_COPY['not-advice']
  return (
    <footer className="mt-12 border-t border-line-subtle pt-5 text-[12.5px] leading-5 text-fg-3 lg:mt-16">
      <div className="flex flex-col gap-x-8 gap-y-2 lg:flex-row lg:items-start lg:justify-between">
        <div className="max-w-[78ch]">
          <p className="text-fg-2">{disclaimer}</p>
          <p className="mt-1">Backtests on today's stock list are flattered by survivorship: about 9% a year, measured on NSE's point-in-time universe (delisted companies included).</p>
        </div>
        <p className="shrink-0 whitespace-nowrap lg:text-right">
          {meta.status === 'ready' ? (
            <>
              Data built <span className="tnum text-fg-2">{fmtStampIST(meta.data.generated_at)}</span>
            </>
          ) : meta.status === 'error' ? (
            'Build time unavailable'
          ) : (
            'Loading data…'
          )}
        </p>
      </div>
    </footer>
  )
}
