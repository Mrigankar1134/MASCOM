import type { ReactNode } from 'react'
import { VisuallyHidden as RVisuallyHidden } from 'radix-ui'
import { cn } from '@/lib/cn'
import { ExternalLink, ICON_SM } from './icons'

export function VisuallyHidden({ children }: { children: ReactNode }) {
  return <RVisuallyHidden.Root>{children}</RVisuallyHidden.Root>
}

export function Kbd({ children }: { children: ReactNode }) {
  return (
    <kbd className="inline-flex h-5 min-w-5 items-center justify-center rounded-xs border border-line bg-surface-2 px-1 font-mono text-[11px] leading-none text-fg-2">
      {children}
    </kbd>
  )
}

export function Divider({ className, vertical = false }: { className?: string; vertical?: boolean }) {
  return (
    <div
      role="separator"
      aria-orientation={vertical ? 'vertical' : 'horizontal'}
      className={cn(vertical ? 'w-px self-stretch bg-line-subtle' : 'h-px w-full bg-line-subtle', className)}
    />
  )
}

/** External link: new tab, safe rel, icon and a screen-reader hint. */
export function ExternalLinkA({ href, children, className }: { href: string; children: ReactNode; className?: string }) {
  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      className={cn(
        'tap inline-flex items-center gap-1 rounded-xs text-accent-fg underline-offset-4 transition-colors duration-[120ms] hover:underline',
        className,
      )}
    >
      {children}
      <ExternalLink {...ICON_SM} size={13} className="shrink-0" />
      <RVisuallyHidden.Root> (opens in new tab)</RVisuallyHidden.Root>
    </a>
  )
}
