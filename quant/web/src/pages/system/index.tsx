import { PagePlaceholder } from '@/app/PagePlaceholder'
import { ICON, Server } from '@/components/ui/icons'

// Placeholder from Package A. The owning package replaces this file (default export, no props).
export default function SystemPage() {
  return (
    <PagePlaceholder
      title="System"
      description="Server jobs, data freshness, and which horizons are live."
      icon={<Server {...ICON} size={20} />}
      files={['meta']}
      sections={[
        'The daily schedule in IST, with market hours and the current time',
        'Every horizon and its status',
        'Freshness of each data file',
        'How to read tiers and z-scores',
      ]}
    />
  )
}
