import { useEffect, useId, useRef, type ReactNode } from 'react'
import { useLocation } from 'react-router'
import { cn } from '@/lib/cn'

const SITE = 'quantmodel'

// Route-change focus: the first page of a visit keeps the browser's own focus; every later
// page (lazy routes mount late) moves focus to its <h1> and scrolls to the top. A tab of the same
// page (/evidence → /evidence/research) is not a new page: focus stays on the tab that was pressed.
let lastPage: string | null = null

export interface PageProps {
  title: string
  /** Browser-tab title when it should say more than the heading ("Research · Evidence"). */
  docTitle?: string
  description?: ReactNode
  actions?: ReactNode
  /** Small line above the title (e.g. the navigation group). */
  eyebrow?: string
  children: ReactNode
}

/** Page frame: the single <h1> (route-change focus target), description, actions; sets document.title. */
export function Page({ title, docTitle, description, actions, eyebrow, children }: PageProps) {
  const h1 = useRef<HTMLHeadingElement>(null)
  const { pathname } = useLocation()
  const page = pathname.split('/').filter(Boolean)[0] ?? ''

  useEffect(() => {
    document.title = `${docTitle ?? title} · ${SITE}`
  }, [title, docTitle])

  useEffect(() => {
    if (lastPage !== null && lastPage !== page) {
      window.scrollTo(0, 0)
      h1.current?.focus({ preventScroll: true })
    }
    lastPage = page
  }, [page])

  return (
    <div className="flex flex-col gap-6 lg:gap-8">
      <header className="flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
        <div className="min-w-0">
          {eyebrow ? <p className="mb-1 text-overline text-fg-3">{eyebrow}</p> : null}
          <h1 ref={h1} tabIndex={-1} className="text-h1 text-fg-1">
            {title}
          </h1>
          {description ? <p className="mt-1 max-w-[72ch] text-body text-fg-2">{description}</p> : null}
        </div>
        {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
      </header>
      {children}
    </div>
  )
}

export interface SectionProps {
  title: string
  description?: ReactNode
  actions?: ReactNode
  id?: string
  className?: string
  children: ReactNode
}

/** A titled region: <section aria-labelledby> with an h2. */
export function Section({ title, description, actions, id, className, children }: SectionProps) {
  const auto = useId()
  const headingId = `${id ?? auto}-title`
  return (
    <section id={id} aria-labelledby={headingId} className={cn('min-w-0 scroll-mt-20', className)}>
      <div className="mb-3 flex flex-wrap items-end justify-between gap-x-4 gap-y-2 lg:mb-4">
        <div className="min-w-0">
          <h2 id={headingId} className="text-h2 text-fg-1">
            {title}
          </h2>
          {description ? <p className="mt-0.5 max-w-[72ch] text-small text-fg-3">{description}</p> : null}
        </div>
        {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
      </div>
      {children}
    </section>
  )
}
