import { PagePlaceholder } from '@/app/PagePlaceholder'
import { ICON, Table2 } from '@/components/ui/icons'

// Placeholder from Package A. The owning package replaces this file (default export, no props).
export default function UniversePage() {
  return (
    <PagePlaceholder
      title="Universe"
      description="Where every stock ranks today under the 3-month model."
      icon={<Table2 {...ICON} size={20} />}
      files={['universe', 'plan']}
      sections={[
        'All tracked stocks in one sortable table: tier, z-score, returns, volatility, liquidity',
        'Filters for eligibility, top tiers, sector and stocks in the plan',
        'Top tiers by sector',
      ]}
    />
  )
}
