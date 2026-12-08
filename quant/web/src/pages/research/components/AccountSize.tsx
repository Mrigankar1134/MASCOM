import { fmtPct, fmtPts } from '@/lib/format'
import type { AccountRow } from '@/data/types'
import { ChartCard, HBarList } from '@/components/charts'
import { EmptyState } from '@/components/ui'

/** After-tax return by account size: whole shares cost a small account about a point a year. */
export function AccountSize({ accounts }: { accounts: AccountRow[] }) {
  if (accounts.length === 0) {
    return <EmptyState variant="card" title="No account-size test yet" body="research.json has no account rows." />
  }
  const unlimited = accounts.find((a) => /unlimited/i.test(a.account)) ?? null
  const sized = accounts.filter((a) => a !== unlimited)
  const worst = sized.reduce<AccountRow | null>((m, a) => (m === null || a.after_tax < m.after_tax ? a : m), null)
  const signed = (v: number) => fmtPct(v, { signed: true })

  return (
    <ChartCard
      className="h-full"
      title="Does account size matter?"
      subtitle="After-tax return a year with whole shares."
      honesty="backtest"
      summary={
        unlimited && worst
          ? `After tax the plan made ${signed(unlimited.after_tax)} a year with unlimited money and ${signed(worst.after_tax)} with ${worst.account}.`
          : `After-tax return a year for ${accounts.length} account sizes.`
      }
      caption={
        <>
          Small accounts lose about a point to whole-share rounding.
          {unlimited && sized.length > 0 ? (
            <>
              {' '}Against unlimited money:{' '}
              {sized.map((a, i) => (
                <span key={a.account} className="whitespace-nowrap">
                  {a.account} <span className="tnum text-fg-2">{fmtPts(a.after_tax - unlimited.after_tax)}</span>
                  {i < sized.length - 1 ? ', ' : '.'}
                </span>
              ))}
            </>
          ) : null}
        </>
      }
      table={{
        columns: [
          { key: 'account', label: 'Account' },
          { key: 'after_tax', label: 'After tax, a year', format: (v) => signed(v as number) },
          { key: 'gap', label: 'Against unlimited', format: (v) => fmtPts(v as number) },
        ],
        rows: accounts.map((a) => ({ account: a.account, after_tax: a.after_tax, gap: unlimited && a !== unlimited ? a.after_tax - unlimited.after_tax : null })),
      }}
    >
      <HBarList
        ariaLabel="After-tax return a year by account size"
        max={Math.max(0.25, ...accounts.map((a) => a.after_tax))}
        rows={accounts.map((a) => ({ key: a.account, label: a.account, value: a.after_tax, valueLabel: signed(a.after_tax) }))}
      />
    </ChartCard>
  )
}
