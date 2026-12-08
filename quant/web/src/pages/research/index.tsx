import { PagePlaceholder } from '@/app/PagePlaceholder'
import { ICON, FlaskConical } from '@/components/ui/icons'

// Placeholder from Package A. The owning package replaces this file (default export, no props).
export default function ResearchPage() {
  return (
    <PagePlaceholder
      title="Research"
      description="What was tested, what was adopted, and what was rejected."
      icon={<FlaskConical {...ICON} size={20} />}
      files={['research']}
      sections={[
        'Every change tested, with its verdict: adopted, rejected or kept as a flag',
        'The variant ladder: raw edge against the size-neutral edge',
        'Robustness checks and the survivorship gap by year',
        'The event study and the effect of account size',
      ]}
    />
  )
}
