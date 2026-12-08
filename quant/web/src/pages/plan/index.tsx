import { PagePlaceholder } from '@/app/PagePlaceholder'
import { ICON, ClipboardList } from '@/components/ui/icons'

// Placeholder from Package A. The owning package replaces this file (default export, no props).
export default function PlanPage() {
  return (
    <PagePlaceholder
      title="Rebalance sheet"
      description="Exactly what to buy and sell, at what limit, and why."
      icon={<ClipboardList {...ICON} size={20} />}
      files={['plan']}
      sections={[
        'The order blotter: action, quantity, limit band, weight, tier and the reasons behind each line',
        'Sector weights against the 35% limit',
        'Risk share beside money weight for every position',
        'The guardrail audit and optional tax ideas',
        'Flags on stocks outside the plan',
      ]}
    />
  )
}
