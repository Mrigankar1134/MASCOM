import type { ReactNode } from 'react'
import { Tooltip as RT } from 'radix-ui'
import { cn } from '@/lib/cn'

export function TooltipProvider({ children }: { children: ReactNode }) {
  return (
    <RT.Provider delayDuration={250} skipDelayDuration={300}>
      {children}
    </RT.Provider>
  )
}

export interface TooltipProps {
  content: ReactNode
  side?: 'top' | 'right' | 'bottom' | 'left'
  align?: 'start' | 'center' | 'end'
  /** Wrap a non-interactive child in a focusable span so keyboard users get the tooltip too. */
  focusable?: boolean
  className?: string
  children: ReactNode
}

/** Radix tooltip in our popover surface. Opens on hover and on keyboard focus. */
export function Tooltip({ content, side = 'top', align = 'center', focusable = false, className, children }: TooltipProps) {
  if (content === null || content === undefined || content === '') return <>{children}</>
  return (
    <RT.Root>
      <RT.Trigger asChild>
        {focusable ? (
          <span tabIndex={0} className={cn('inline-flex cursor-help rounded-xs', className)}>
            {children}
          </span>
        ) : (
          children
        )}
      </RT.Trigger>
      <RT.Portal>
        <RT.Content
          side={side}
          align={align}
          sideOffset={6}
          collisionPadding={12}
          className="qm-pop pop z-50 max-w-[300px] px-2.5 py-1.5 text-[12.5px] leading-[18px] text-fg-1"
        >
          {content}
        </RT.Content>
      </RT.Portal>
    </RT.Root>
  )
}
