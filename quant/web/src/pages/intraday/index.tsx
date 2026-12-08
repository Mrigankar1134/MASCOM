import { PagePlaceholder } from '@/app/PagePlaceholder'
import { ICON, Activity } from '@/components/ui/icons'

// Placeholder from Package A. The owning package replaces this file (default export, no props).
export default function IntradayPage() {
  return (
    <PagePlaceholder
      title="Intraday tracker"
      description="A real signal that is smaller than trading costs: tracked, not traded."
      icon={<Activity {...ICON} size={20} />}
      files={['tracker']}
      sections={[
        'The cumulative spread against the cost floor',
        'Daily rank correlation with its 20-day average',
        'Signal strength by snapshot time, and the variants compared',
        'The daily schedule and live days recorded',
      ]}
    />
  )
}
