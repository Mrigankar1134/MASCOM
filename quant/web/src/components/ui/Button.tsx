import { forwardRef, type ButtonHTMLAttributes, type ReactNode } from 'react'
import { cn } from '@/lib/cn'

type Variant = 'solid' | 'soft' | 'ghost'
type Size = 'sm' | 'md'

const BASE =
  'tap inline-flex shrink-0 select-none items-center justify-center gap-1.5 rounded-sm font-medium ' +
  'transition-[background-color,border-color,color,transform] duration-[120ms] ease-standard ' +
  'active:scale-[0.98] disabled:pointer-events-none disabled:text-fg-disabled disabled:opacity-60'

const VARIANT: Record<Variant, string> = {
  solid: 'bg-accent-solid text-on-accent hover:brightness-110',
  soft: 'border border-line bg-surface-2 text-fg-1 hover:border-line-strong hover:bg-surface-3',
  ghost: 'text-fg-2 hover:bg-neutral-soft hover:text-fg-1',
}

const SIZE: Record<Size, string> = {
  sm: 'h-8 px-2.5 text-[13px] leading-5',
  md: 'h-9 px-3.5 text-[13px] leading-5 max-lg:h-10',
}

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant
  size?: Size
  icon?: ReactNode
  iconRight?: ReactNode
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { variant = 'soft', size = 'md', icon, iconRight, className, children, type = 'button', ...rest },
  ref,
) {
  return (
    <button ref={ref} type={type} className={cn(BASE, VARIANT[variant], SIZE[size], className)} {...rest}>
      {icon}
      {children}
      {iconRight}
    </button>
  )
})

export interface IconButtonProps extends Omit<ButtonHTMLAttributes<HTMLButtonElement>, 'aria-label'> {
  ariaLabel: string
  icon: ReactNode
  variant?: Variant
  size?: Size
}

const ICON_SIZE: Record<Size, string> = { sm: 'size-8', md: 'size-9 max-lg:size-10' }

export const IconButton = forwardRef<HTMLButtonElement, IconButtonProps>(function IconButton(
  { ariaLabel, icon, variant = 'ghost', size = 'md', className, type = 'button', ...rest },
  ref,
) {
  return (
    <button
      ref={ref}
      type={type}
      aria-label={ariaLabel}
      className={cn(BASE, VARIANT[variant], ICON_SIZE[size], 'px-0', className)}
      {...rest}
    >
      {icon}
    </button>
  )
})
