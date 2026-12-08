import { cn } from '@/lib/cn'

/** The quantmodel mark: a rising line on a quiet tile. Decorative. */
export function BrandMark({ size = 28, className }: { size?: number; className?: string }) {
  return (
    <svg aria-hidden width={size} height={size} viewBox="0 0 32 32" className={cn('shrink-0', className)}>
      <rect x="0.5" y="0.5" width="31" height="31" rx="8" fill="var(--surface-2)" stroke="var(--line)" />
      <path d="M8 24h16" stroke="var(--line-strong)" strokeWidth="1.5" strokeLinecap="round" />
      <path d="M8 20l5-5.2 3.8 3.2L24 10" fill="none" stroke="var(--accent)" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
      <circle cx="24" cy="10" r="2.4" fill="var(--accent)" />
    </svg>
  )
}
