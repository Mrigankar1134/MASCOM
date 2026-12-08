import type { ReactNode } from 'react'
import { Dialog, Popover as RP } from 'radix-ui'
import { cn } from '@/lib/cn'
import { useIsLg } from '@/lib/useMediaQuery'
import { IconButton } from './Button'
import { ICON, X } from './icons'

export interface PopoverProps {
  trigger: ReactNode
  title: string
  align?: 'start' | 'center' | 'end'
  className?: string
  children: ReactNode
}

/** Radix popover on the surface-3 plane; the title is its accessible name. */
export function Popover({ trigger, title, align = 'start', className, children }: PopoverProps) {
  return (
    <RP.Root>
      <RP.Trigger asChild>{trigger}</RP.Trigger>
      <RP.Portal>
        <RP.Content
          align={align}
          sideOffset={6}
          collisionPadding={12}
          aria-label={title}
          className={cn('qm-pop pop z-50 w-[280px] max-w-[calc(100vw-24px)] p-3', className)}
        >
          <p className="mb-2 text-overline text-fg-3">{title}</p>
          {children}
        </RP.Content>
      </RP.Portal>
    </RP.Root>
  )
}

export interface SheetProps {
  /** Element that opens the sheet. Omit when controlling `open` yourself. */
  trigger?: ReactNode
  title: string
  description?: string
  open?: boolean
  onOpenChange?: (open: boolean) => void
  /** Footer pinned under the scrolling body. */
  footer?: ReactNode
  children: ReactNode
}

/** Radix dialog: a bottom sheet below 1024px, a 420px right drawer above. Esc and scrim close it. */
export function Sheet({ trigger, title, description, open, onOpenChange, footer, children }: SheetProps) {
  const desktop = useIsLg()
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      {trigger ? <Dialog.Trigger asChild>{trigger}</Dialog.Trigger> : null}
      <Dialog.Portal>
        <Dialog.Overlay className="qm-scrim fixed inset-0 z-40 bg-scrim" />
        <Dialog.Content
          {...(description ? {} : { 'aria-describedby': undefined })}
          className={cn(
            'fixed z-50 flex flex-col border-line bg-surface-3 shadow-pop outline-none',
            desktop
              ? 'qm-sheet-right inset-y-0 right-0 w-[420px] max-w-full border-l'
              : 'qm-sheet-bottom inset-x-0 bottom-0 max-h-[86dvh] rounded-t-lg border-t safe-bottom',
          )}
        >
          {desktop ? null : <div aria-hidden className="mx-auto mt-2 h-1 w-9 shrink-0 rounded-full bg-line-strong" />}
          <div className="flex shrink-0 items-start justify-between gap-3 px-5 pb-3 pt-4">
            <div className="min-w-0">
              <Dialog.Title className="text-h2 text-fg-1">{title}</Dialog.Title>
              {description ? <Dialog.Description className="mt-0.5 text-small text-fg-3">{description}</Dialog.Description> : null}
            </div>
            <Dialog.Close asChild>
              <IconButton ariaLabel="Close" icon={<X {...ICON} />} size="sm" className="-mr-1.5 -mt-0.5" />
            </Dialog.Close>
          </div>
          {/* Focusable so the body can be scrolled from the keyboard even when it holds plain text. */}
          <div tabIndex={0} className="min-h-0 flex-1 overflow-y-auto px-5 pb-5 focus-visible:outline-offset-[-2px]">{children}</div>
          {footer ? <div className="shrink-0 border-t border-line px-5 py-3">{footer}</div> : null}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  )
}

export const SheetClose = Dialog.Close
