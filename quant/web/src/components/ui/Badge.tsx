import type { ReactNode } from 'react'
import { cn } from '@/lib/cn'
import { TONE_SOFT, TONE_SOLID, TONE_TEXT, type Tone } from './tone'

export interface BadgeProps {
  tone?: Tone
  icon?: ReactNode
  size?: 'sm' | 'md'
  variant?: 'soft' | 'outline'
  /** Show a small coloured dot when no icon is given (default true for non-neutral tones). */
  dot?: boolean
  className?: string
  title?: string
  children: ReactNode
}

/** Soft background, primary-ink text, coloured icon or dot. Never colour alone. */
export function Badge({ tone = 'neutral', icon, size = 'sm', variant = 'soft', dot, className, title, children }: BadgeProps) {
  const showDot = !icon && (dot ?? tone !== 'neutral')
  return (
    <span
      title={title}
      className={cn(
        'inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-sm text-caption text-fg-1',
        size === 'sm' ? 'h-5 px-1.5' : 'h-6 px-2',
        variant === 'soft' ? TONE_SOFT[tone] : 'border border-line bg-transparent',
        className,
      )}
    >
      {icon ? <span className={cn('inline-flex shrink-0', TONE_TEXT[tone])}>{icon}</span> : null}
      {showDot ? <span aria-hidden className={cn('size-1.5 shrink-0 rounded-full', TONE_SOLID[tone])} /> : null}
      {children}
    </span>
  )
}
