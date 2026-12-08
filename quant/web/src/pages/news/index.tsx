import { PagePlaceholder } from '@/app/PagePlaceholder'
import { ICON, Newspaper } from '@/components/ui/icons'

// Placeholder from Package A. The owning package replaces this file (default export, no props).
export default function NewsPage() {
  return (
    <PagePlaceholder
      title="News and filings"
      description="NSE corporate announcements, classified by transparent rules."
      icon={<Newspaper {...ICON} size={20} />}
      files={['news', 'plan']}
      sections={[
        'The last 21 days of material filings, grouped by day and filterable by class',
        'What each class does to the plan',
        'Filings per month: routine volume, and the rare risk-relevant ones',
      ]}
    />
  )
}
