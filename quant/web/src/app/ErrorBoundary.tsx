import { Component, type ErrorInfo, type ReactNode } from 'react'
import { isRouteErrorResponse, useRouteError } from 'react-router'
import { Button } from '@/components/ui/Button'
import { ICON, RefreshCw, TriangleAlert } from '@/components/ui/icons'

function ErrorPanel({ title, detail, onRetry, retryLabel = 'Reload' }: { title: string; detail: string; onRetry: () => void; retryLabel?: string }) {
  return (
    <div role="alert" className="card mx-auto my-10 flex max-w-[560px] flex-col items-start gap-4 p-6">
      <div aria-hidden className="flex size-10 items-center justify-center rounded-md bg-warn-soft text-warn">
        <TriangleAlert {...ICON} size={18} />
      </div>
      <div>
        <h1 className="text-h2 text-fg-1">{title}</h1>
        <p className="mt-1 text-small text-fg-2">
          The rest of the site still works. If this keeps happening after a reload, the page has a bug.
        </p>
        <p className="mt-2 break-words font-mono text-[12px] leading-5 text-fg-3">{detail}</p>
      </div>
      <Button onClick={onRetry} icon={<RefreshCw {...ICON} size={14} />}>
        {retryLabel}
      </Button>
    </div>
  )
}

interface Props { children: ReactNode; /** Compact inline fallback for a single section. */ fallback?: (error: Error, reset: () => void) => ReactNode }
interface State { error: Error | null }

/** Render-error boundary for a page or a section: one broken card never blanks the app. */
export class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null }

  static getDerivedStateFromError(error: Error): State {
    return { error }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('[quantmodel] render error', error, info.componentStack)
  }

  reset = () => this.setState({ error: null })

  render() {
    const { error } = this.state
    if (!error) return this.props.children
    if (this.props.fallback) return this.props.fallback(error, this.reset)
    return <ErrorPanel title="This section could not be shown" detail={error.message} onRetry={this.reset} retryLabel="Try again" />
  }
}

/** Route-level error element: failed lazy chunks (after a deploy) and render errors inside a page. */
export function RouteError() {
  const error = useRouteError()
  const detail = isRouteErrorResponse(error)
    ? `${error.status} ${error.statusText}`
    : error instanceof Error
      ? error.message
      : String(error)
  const chunk = /dynamically imported module|Failed to fetch|Importing a module script failed/i.test(detail)
  return (
    <ErrorPanel
      title={chunk ? 'This page could not be loaded' : 'This page hit an error'}
      detail={detail}
      onRetry={() => window.location.reload()}
    />
  )
}
