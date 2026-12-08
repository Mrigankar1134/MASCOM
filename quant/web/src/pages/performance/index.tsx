import { PagePlaceholder } from '@/app/PagePlaceholder'
import { ICON, ChartLine } from '@/components/ui/icons'

// Placeholder from Package A. The owning package replaces this file (default export, no props).
export default function PerformancePage() {
  return (
    <PagePlaceholder
      title="Performance"
      description="The out-of-sample backtest against index funds, after tax."
      icon={<ChartLine {...ICON} size={20} />}
      files={['performance']}
      sections={[
        'Growth of ₹1 on a log scale, with range and series controls',
        'Drawdowns, and the full summary table',
        'Year-by-year returns, with a view minus NIFTYBEES',
        'The record since a real Momentum 30 ETF has traded',
      ]}
    />
  )
}
