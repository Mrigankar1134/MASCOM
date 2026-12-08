import type { ElementType, HTMLAttributes, ReactNode } from 'react'
import { cn } from '@/lib/cn'

export interface CardProps extends HTMLAttributes<HTMLElement> {
  as?: ElementType
  padding?: 'none' | 'sm' | 'md'
  interactive?: boolean
  className?: string
  children?: ReactNode
}

const PAD = { none: '', sm: 'p-4', md: 'p-4 sm:p-5' } as const

/** The base surface: surface-1, hairline border, 10px radius. Borders, not shadows. */
export function Card({ as, padding = 'md', interactive = false, className, children, ...rest }: CardProps) {
  const Tag: ElementType = as ?? 'div'
  return (
    <Tag
      className={cn(
        'card min-w-0',
        PAD[padding],
        interactive && 'transition-colors duration-[120ms] ease-standard hover:border-line',
        className,
      )}
      {...rest}
    >
      {children}
    </Tag>
  )
}

export interface CardHeaderProps {
  title: ReactNode
  description?: ReactNode
  actions?: ReactNode
  badge?: ReactNode
  as?: 'h2' | 'h3'
  id?: string
  className?: string
}

/** Standard card heading row: title (+ badge), optional description and right-aligned actions. */
export function CardHeader({ title, description, actions, badge, as: Tag = 'h3', id, className }: CardHeaderProps) {
  return (
    <div className={cn('mb-4 flex items-start justify-between gap-3', className)}>
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-2">
          <Tag id={id} className="text-h3 text-fg-1">{title}</Tag>
          {badge}
        </div>
        {description ? <p className="mt-0.5 text-small text-fg-3">{description}</p> : null}
      </div>
      {actions ? <div className="flex shrink-0 items-center gap-2">{actions}</div> : null}
    </div>
  )
}
