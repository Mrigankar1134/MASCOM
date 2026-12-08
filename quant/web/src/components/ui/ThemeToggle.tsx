import { useTheme } from '@/app/ThemeProvider'
import { cn } from '@/lib/cn'
import { IconButton } from './Button'
import { ICON_NAV, Moon, Sun } from './icons'

/** Sun / Moon switch. The label names the theme you will get. */
export function ThemeToggle({ className }: { className?: string }) {
  const { theme, toggle } = useTheme()
  const next = theme === 'dark' ? 'light' : 'dark'
  return (
    <IconButton
      ariaLabel={`Switch to ${next} theme`}
      title={`Switch to ${next} theme`}
      onClick={toggle}
      className={cn('relative', className)}
      icon={
        <span className="relative block size-[18px]">
          <Sun
            {...ICON_NAV}
            className={cn(
              'absolute inset-0 transition-[opacity,transform] duration-[180ms] ease-standard',
              theme === 'dark' ? 'rotate-0 opacity-100' : '-rotate-45 opacity-0',
            )}
          />
          <Moon
            {...ICON_NAV}
            className={cn(
              'absolute inset-0 transition-[opacity,transform] duration-[180ms] ease-standard',
              theme === 'light' ? 'rotate-0 opacity-100' : 'rotate-45 opacity-0',
            )}
          />
        </span>
      }
    />
  )
}
