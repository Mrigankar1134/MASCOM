import type { ReactNode } from 'react'
import { cn } from '@/lib/cn'
import type { DataState } from '@/data/useData'
import { Button } from './Button'
import { CircleAlert, ICON, Info, RefreshCw, TriangleAlert } from './icons'

// ---------------------------------------------------------------- Skeleton
export interface SkeletonProps {
  variant: 'text' | 'kpi' | 'chart' | 'table' | 'block'
  rows?: number
  height?: number
  className?: string
}

const Bar = ({ className, style }: { className?: string; style?: React.CSSProperties }) => (
  <div className={cn('qm-skeleton', className)} style={style} />
)

/** Loading placeholder shaped like the content it stands in for. Shimmer stops under reduced motion. */
export function Skeleton({ variant, rows = 3, height, className }: SkeletonProps) {
  if (variant === 'text') {
    return (
      <div aria-hidden className={cn('flex flex-col gap-2.5', className)}>
        {Array.from({ length: rows }, (_, i) => (
          <Bar key={i} className="h-3" style={{ width: `${[92, 78, 85, 64, 88][i % 5]}%` }} />
        ))}
      </div>
    )
  }
  if (variant === 'kpi') {
    return (
      <div aria-hidden className={cn('card p-4 sm:p-5', className)} style={{ minHeight: height ?? 132 }}>
        <Bar className="h-2.5 w-20" />
        <Bar className="mt-4 h-8 w-32" />
        <Bar className="mt-4 h-3 w-40 max-w-full" />
      </div>
    )
  }
  if (variant === 'chart') {
    return (
      <div aria-hidden className={cn('card p-4 sm:p-5', className)}>
        <Bar className="h-3.5 w-44" />
        <Bar className="mt-2.5 h-3 w-72 max-w-full" />
        <Bar className="mt-5 w-full rounded-md" style={{ height: height ?? 280 }} />
      </div>
    )
  }
  if (variant === 'table') {
    return (
      <div aria-hidden className={cn('card overflow-hidden', className)}>
        <div className="border-b border-line-subtle bg-surface-2 px-4 py-3">
          <Bar className="h-2.5 w-1/3" />
        </div>
        {Array.from({ length: rows }, (_, i) => (
          <div key={i} className="flex items-center gap-4 border-b border-line-subtle px-4 py-3.5 last:border-b-0">
            <Bar className="h-3 w-16" />
            <Bar className="h-3 flex-1" style={{ maxWidth: `${[58, 44, 66, 50][i % 4]}%` }} />
            <Bar className="ml-auto h-3 w-14" />
          </div>
        ))}
      </div>
    )
  }
  return <Bar className={cn('w-full rounded-md', className)} style={{ height: height ?? 160 }} />
}

// ---------------------------------------------------------------- EmptyState
export interface EmptyStateProps {
  icon?: ReactNode
  title: string
  body?: ReactNode
  action?: ReactNode
  /** `inline` sits inside a card; `card` draws its own dashed surface. */
  variant?: 'inline' | 'card'
  align?: 'center' | 'start'
  className?: string
}

/** A designed "nothing here yet": icon tile, one clear sentence, optional body and action. */
export function EmptyState({ icon, title, body, action, variant = 'inline', align = 'center', className }: EmptyStateProps) {
  return (
    <div
      className={cn(
        'flex flex-col gap-3',
        align === 'center' ? 'items-center px-4 py-8 text-center' : 'items-start py-2',
        variant === 'card' && 'rounded-md border border-dashed border-line bg-surface-1/60 px-6 py-10',
        className,
      )}
    >
      {icon ? (
        <div aria-hidden className="flex size-10 items-center justify-center rounded-md border border-line-subtle bg-surface-2 text-fg-3">
          {icon}
        </div>
      ) : null}
      <div className={cn('flex flex-col gap-1', align === 'center' && 'items-center')}>
        <p className="text-h3 text-fg-1">{title}</p>
        {body ? <div className="max-w-[52ch] text-small text-fg-2">{body}</div> : null}
      </div>
      {action}
    </div>
  )
}

// ---------------------------------------------------------------- ErrorState
export interface ErrorStateProps {
  title?: string
  error: Error
  onRetry?: () => void
  file?: string
  className?: string
}

export function ErrorState({ title, error, onRetry, file, className }: ErrorStateProps) {
  const name = file ? (file.endsWith('.json') ? file : `${file}.json`) : null
  return (
    <div role="alert" className={cn('card flex flex-col items-start gap-3 p-4 sm:flex-row sm:items-center sm:p-5', className)}>
      <div aria-hidden className="flex size-10 shrink-0 items-center justify-center rounded-md bg-warn-soft text-warn">
        <TriangleAlert {...ICON} size={18} />
      </div>
      <div className="min-w-0 flex-1">
        <p className="text-h3 text-fg-1">{title ?? (name ? `Could not load ${name}` : 'Something went wrong')}</p>
        <p className="mt-0.5 text-small text-fg-2">
          {name ? 'The data files are rebuilt at 20:40 IST. ' : null}
          <span className="font-mono text-[12px] text-fg-3">{error.message}</span>
        </p>
      </div>
      {onRetry ? (
        <Button variant="soft" size="sm" onClick={onRetry} icon={<RefreshCw {...ICON} size={14} />}>
          Retry
        </Button>
      ) : null}
    </div>
  )
}

// ---------------------------------------------------------------- DataBoundary
export interface DataBoundaryProps<T> {
  state: DataState<T>
  skeleton: ReactNode
  children: (data: T) => ReactNode
  file: string
}

/** The standard loading / error / ready switch every data section uses. */
export function DataBoundary<T>({ state, skeleton, children, file }: DataBoundaryProps<T>) {
  if (state.status === 'loading') {
    return (
      <div data-loading aria-busy="true" role="status" aria-label={`Loading ${file}`}>
        {skeleton}
      </div>
    )
  }
  if (state.status === 'error') return <ErrorState error={state.error} onRetry={state.retry} file={file} />
  return <>{children(state.data)}</>
}

// ---------------------------------------------------------------- Callout
export interface CalloutProps {
  tone: 'info' | 'warn' | 'neutral'
  title?: string
  icon?: ReactNode
  className?: string
  children: ReactNode
}

const CALLOUT = {
  info: { bar: 'bg-accent', ink: 'text-accent-fg', icon: <Info {...ICON} /> },
  warn: { bar: 'bg-warn', ink: 'text-warn', icon: <TriangleAlert {...ICON} /> },
  neutral: { bar: 'bg-line-strong', ink: 'text-fg-3', icon: <CircleAlert {...ICON} /> },
} as const

/** The honesty-layer container: a quiet note with a tone bar, never an alarm. */
export function Callout({ tone, title, icon, className, children }: CalloutProps) {
  const t = CALLOUT[tone]
  return (
    <div role="note" className={cn('card relative flex gap-3 overflow-hidden py-3 pl-5 pr-4', className)}>
      <span aria-hidden className={cn('absolute inset-y-0 left-0 w-[3px]', t.bar)} />
      <span className={cn('mt-[3px] shrink-0', t.ink)}>{icon ?? t.icon}</span>
      <div className="min-w-0 text-small text-fg-2">
        {title ? <p className="mb-0.5 text-h3 text-fg-1">{title}</p> : null}
        {children}
      </div>
    </div>
  )
}
