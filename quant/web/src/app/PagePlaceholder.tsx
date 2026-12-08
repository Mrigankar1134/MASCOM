import type { ReactNode } from 'react'
import { fmtAge, fmtStampIST } from '@/lib/dates'
import { useData } from '@/data/useData'
import type { DataFile } from '@/data/types'
import { Badge, Card, Page, Reveal } from '@/components/ui'
import { Check, Database, Hammer, ICON, ICON_SM } from '@/components/ui/icons'

export interface PagePlaceholderProps {
  title: string
  description: string
  /** What the finished page will show. */
  sections: string[]
  /** Data files that already feed it. */
  files: DataFile[]
  icon?: ReactNode
}

function FileRow({ name }: { name: DataFile }) {
  const state = useData(name)
  return (
    <li className="flex items-center justify-between gap-4 py-2.5">
      <span className="flex min-w-0 items-center gap-2.5">
        <Database {...ICON_SM} className="shrink-0 text-fg-3" />
        <span className="font-mono text-[13px] text-fg-1">{name}.json</span>
      </span>
      {state.status === 'ready' ? (
        <span className="flex min-w-0 items-center gap-2.5">
          <span className="truncate text-[12.5px] text-fg-3 max-sm:hidden">
            Built <span className="tnum">{fmtStampIST(state.data.generated_at)}</span>
          </span>
          <Badge tone="pos" icon={<Check {...ICON_SM} size={12} strokeWidth={2.25} />}>
            Ready · {fmtAge(state.data.generated_at)}
          </Badge>
        </span>
      ) : state.status === 'error' ? (
        <Badge tone="warn">Not loaded</Badge>
      ) : (
        <span aria-hidden className="qm-skeleton h-4 w-28" />
      )}
    </li>
  )
}

/**
 * Stand-in for a page that another package is building. It is honest about that,
 * and shows that the page's data is already flowing.
 */
export function PagePlaceholder({ title, description, sections, files, icon }: PagePlaceholderProps) {
  return (
    <Page title={title} description={description}>
      <Reveal>
        <Card padding="none" className="overflow-hidden">
          <div className="grid lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
            <div className="flex flex-col gap-4 border-b border-line-subtle p-5 sm:p-7 lg:border-b-0 lg:border-r">
              <div aria-hidden className="flex size-11 items-center justify-center rounded-md border border-line-subtle bg-surface-2 text-accent-fg">
                {icon ?? <Hammer {...ICON} size={20} />}
              </div>
              <div>
                <p className="text-overline text-fg-3">Under construction</p>
                <h2 className="mt-1.5 text-h2 text-fg-1">This page is coming together</h2>
                <p className="mt-2 max-w-[46ch] text-body text-fg-2">
                  The data below is real and already loading. The views that read it are being built now.
                </p>
              </div>
              <ul aria-label="Data files for this page" className="mt-auto divide-y divide-line-subtle border-t border-line-subtle">
                {files.map((f) => (
                  <FileRow key={f} name={f} />
                ))}
              </ul>
            </div>
            <div className="p-5 sm:p-7">
              <p className="text-overline text-fg-3">What will be here</p>
              <ol className="mt-3 flex flex-col">
                {sections.map((s, i) => (
                  <li key={i} className="flex items-start gap-3.5 border-b border-line-subtle py-3 last:border-b-0">
                    <span className="mt-px font-mono text-[12px] leading-5 text-fg-3">{String(i + 1).padStart(2, '0')}</span>
                    <span className="text-body text-fg-1">{s}</span>
                  </li>
                ))}
              </ol>
            </div>
          </div>
        </Card>
      </Reveal>
    </Page>
  )
}
