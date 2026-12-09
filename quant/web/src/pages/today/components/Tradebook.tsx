// Tradebook import: the drop zone in the "no holdings yet" note, the "Import tradebook" button and
// the sheet both open. This is the only place on the site that writes anything: one PUT of the file
// the person chose, to the upload folder the server names in meta.json, on this origin.
import { useEffect, useId, useMemo, useRef, useState, type DragEvent, type ReactNode } from 'react'
import { cn } from '@/lib/cn'
import { fmtStampShortIST } from '@/lib/dates'
import { fmtINR, fmtInt } from '@/lib/format'
import {
  FIELD_WORDS, TRADE_FIELDS, checkFile, extensionOf, fmtBytes, previewCsv, safeUploadName, uploadUrl, type CsvPreview,
} from '@/lib/tradebook'
import { getEntry, refresh } from '@/data/loaders'
import type { Plan, TradeImport, TradesSync } from '@/data/types'
import { Badge, Button, Sheet } from '@/components/ui'
import { Check, CircleX, FileText, FileUp, ICON, ICON_SM, Upload } from '@/components/ui/icons'

const acceptAttr = (sync: TradesSync) => sync.accepts.map((a) => `.${a}`).join(',')
const acceptWords = (sync: TradesSync) => sync.accepts.map((a) => `.${a}`).join(' or ')

// ---------------------------------------------------------------- after a successful import
/** The server applies an import within minutes and rewrites the daily files: re-read them until it shows. */
const WATCH_EVERY_MS = 60_000
const WATCH_TIMES = 12
let watchTimer: number | null = null

function watchForImport(name: string): void {
  if (watchTimer !== null) window.clearInterval(watchTimer)
  let left = WATCH_TIMES
  watchTimer = window.setInterval(() => {
    left -= 1
    void Promise.all([refresh('meta'), refresh('plan')]).then(() => {
      const meta = getEntry('meta')
      const seen = meta.status === 'ready' && (meta.data.trades_sync?.recent ?? []).some((r) => r.file === name)
      if ((seen || left <= 0) && watchTimer !== null) {
        window.clearInterval(watchTimer)
        watchTimer = null
      }
    })
  }, WATCH_EVERY_MS)
}

// ---------------------------------------------------------------- recent imports
function sourceWord(source: string): string {
  const s = source.trim().toLowerCase()
  return s === 'website' ? 'Website' : s === 's3' ? 'S3 folder' : source
}

/** The last few tradebooks the server picked up: received, or failed with its reason. */
export function RecentImports({ recent, className, max = 5 }: { recent: TradeImport[]; className?: string; max?: number }) {
  if (recent.length === 0) {
    return <p className={cn('text-small text-fg-2', className)}>No tradebook has been imported yet.</p>
  }
  return (
    <ul aria-label="Recent imports" className={cn('flex flex-col', className)}>
      {recent.slice(0, max).map((r, i) => (
        <li key={`${r.at}-${r.file}-${i}`} className="flex gap-2.5 border-b border-line-subtle py-2.5 first:pt-0 last:border-b-0 last:pb-0">
          <span className={cn('mt-px flex size-[18px] shrink-0 items-center justify-center rounded-full', r.ok ? 'bg-pos-soft text-pos' : 'bg-neg-soft text-neg')}>
            {r.ok ? <Check {...ICON_SM} size={11} strokeWidth={2.5} /> : <CircleX {...ICON_SM} size={12} />}
          </span>
          <div className="min-w-0 flex-1">
            <p className="flex flex-wrap items-baseline gap-x-2 gap-y-0.5">
              <span className="min-w-0 break-all font-mono text-[12.5px] font-medium leading-[18px] text-fg-1">{r.file}</span>
              <span className="text-[12px] leading-[18px] text-fg-3">
                {r.ok ? 'Applied' : 'Failed'} · {sourceWord(String(r.source ?? ''))} · <span className="tnum">{fmtStampShortIST(r.at)}</span>
              </span>
            </p>
            {r.message ? <p className={cn('mt-0.5 text-[12.5px] leading-[18px]', r.ok ? 'text-fg-2' : 'text-fg-1')}>{r.message}</p> : null}
          </div>
        </li>
      ))}
    </ul>
  )
}

// ---------------------------------------------------------------- file picker
function usePicker(onFile: (file: File) => void) {
  const input = useRef<HTMLInputElement>(null)
  const [over, setOver] = useState(false)
  const hasFiles = (e: DragEvent) => Array.from(e.dataTransfer?.types ?? []).includes('Files')
  const drop = {
    onDragEnter: (e: DragEvent) => { if (hasFiles(e)) { e.preventDefault(); setOver(true) } },
    onDragOver: (e: DragEvent) => { if (hasFiles(e)) { e.preventDefault(); e.dataTransfer.dropEffect = 'copy' } },
    onDragLeave: (e: DragEvent) => { if (!e.currentTarget.contains(e.relatedTarget as Node | null)) setOver(false) },
    onDrop: (e: DragEvent) => {
      if (!hasFiles(e)) return
      e.preventDefault()
      setOver(false)
      const f = e.dataTransfer.files?.[0]
      if (f) onFile(f)
    },
  }
  const choose = () => input.current?.click()
  const onChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0]
    e.target.value = '' // choosing the same file again must fire again
    if (f) onFile(f)
  }
  return { input, over, drop, choose, onChange }
}

// ---------------------------------------------------------------- the note at the top of Today
export interface HoldingsNoteProps {
  plan: Plan
  /** Absent when the server does not offer the upload: the note is then only a note. */
  sync: TradesSync | undefined
  onFile: (file: File) => void
}

/** Shown while the sheet has no holdings to work against. It is also where a tradebook is dropped. */
export function HoldingsNote({ plan, sync, onFile }: HoldingsNoteProps) {
  const inputId = useId()
  const { input, over, drop, choose, onChange } = usePicker(onFile)
  if (plan.holdings_file) return null
  const assumed = (
    <>
      <span className="font-medium text-fg-1">No holdings yet.</span> An empty account of{' '}
      <span className="tnum text-fg-1">{fmtINR(plan.nav)}</span> is assumed, so every order is a first build from cash.
    </>
  )
  if (!sync) {
    return (
      <div role="note" className="card flex items-start gap-3 px-4 py-3 text-small text-fg-2 sm:px-5">
        <FileText {...ICON} className="mt-0.5 shrink-0 text-fg-3" />
        <p className="min-w-0">{assumed} Once your trades are on the server, the sheet switches to adds, trims and tax notes.</p>
      </div>
    )
  }
  return (
    <div
      role="group"
      aria-label="Import a tradebook"
      data-dropzone
      {...drop}
      className={cn(
        'flex flex-col gap-x-5 gap-y-3 rounded-md border border-dashed px-4 py-3 transition-colors duration-[120ms] ease-standard sm:px-5 md:flex-row md:items-center',
        over ? 'border-accent bg-accent-soft' : 'border-line-strong bg-surface-1',
      )}
    >
      <div className="flex min-w-0 flex-1 items-start gap-3">
        <span aria-hidden className={cn('mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-md border border-line-subtle bg-surface-2', over ? 'text-accent-fg' : 'text-fg-3')}>
          <FileUp {...ICON} />
        </span>
        <p className="min-w-0 text-small text-fg-2">
          {assumed}{' '}
          <span className="text-fg-1">Drop your broker's tradebook here</span> ({acceptWords(sync)}, up to {fmtBytes(sync.max_bytes)}) and the
          sheet works from your real positions.
        </p>
      </div>
      <input ref={input} id={inputId} type="file" accept={acceptAttr(sync)} onChange={onChange} className="sr-only" tabIndex={-1} aria-label="Tradebook file" />
      <Button variant="soft" onClick={choose} icon={<Upload {...ICON} />} className="shrink-0 self-start md:self-center">
        Choose a file
      </Button>
    </div>
  )
}

/** The smaller way in, for when the note is not on screen. */
export function ImportButton({ onOpen }: { onOpen: () => void }) {
  return (
    <Button variant="soft" onClick={onOpen} icon={<Upload {...ICON} />} title="Send a broker tradebook (.csv or .pdf) so the sheet works from your real positions">
      Import tradebook
    </Button>
  )
}

// ---------------------------------------------------------------- the sheet
type Picked =
  | { kind: 'refused'; file: File; problem: string }
  | { kind: 'reading'; file: File }
  | { kind: 'csv'; file: File; preview: CsvPreview }
  | { kind: 'pdf'; file: File }
type Send =
  | { state: 'idle' }
  | { state: 'sending' }
  | { state: 'done'; name: string }
  | { state: 'failed'; message: string }

const STATUS_WORDS: Record<number, string> = {
  401: 'not signed in', 403: 'not allowed', 404: 'the upload folder was not found', 405: 'uploads are not switched on',
  413: 'the file is too large for the server', 415: 'the server does not take this kind of file', 507: 'the server is out of space',
}

function Line({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex items-baseline justify-between gap-4 border-b border-line-subtle py-2 last:border-b-0 last:pb-0">
      <dt className="text-small text-fg-2">{label}</dt>
      <dd className="min-w-0 break-all text-right font-mono text-[12.5px] leading-5 text-fg-1">{children}</dd>
    </div>
  )
}

export interface ImportSheetProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  sync: TradesSync
  /** A file dropped or chosen before the sheet opened. */
  file: File | null
  onFile: (file: File | null) => void
}

/** Preview, confirm, send, result. Nothing is sent until "Send to the server" is pressed. */
export function ImportSheet({ open, onOpenChange, sync, file, onFile }: ImportSheetProps) {
  const inputId = useId()
  const [picked, setPicked] = useState<Picked | null>(null)
  const [send, setSend] = useState<Send>({ state: 'idle' })
  const { input, over, drop, choose, onChange } = usePicker(onFile)

  // The rules as plain values: meta.json is re-read after an import, and a new object with the same
  // rules must not start the flow again (it would wipe the "Received" message).
  const accepts = sync.accepts.join(',')
  const maxBytes = sync.max_bytes
  // The name is fixed when the file is chosen, so the name shown is the name sent.
  const name = useMemo(() => (file ? safeUploadName(file.name) : null), [file])

  // Read the chosen file: the type and size first, then (for a CSV) its columns.
  useEffect(() => {
    setSend({ state: 'idle' })
    if (!file) { setPicked(null); return }
    const problem = checkFile(file, { accepts: accepts.split(','), max_bytes: maxBytes })
    if (problem) { setPicked({ kind: 'refused', file, problem }); return }
    if (extensionOf(file.name) !== 'csv') { setPicked({ kind: 'pdf', file }); return }
    let stale = false
    setPicked({ kind: 'reading', file })
    file.text().then(
      (text) => { if (!stale) setPicked({ kind: 'csv', file, preview: previewCsv(text) }) },
      () => { if (!stale) setPicked({ kind: 'refused', file, problem: 'This file could not be read. Try exporting it again from your broker.' }) },
    )
    return () => { stale = true }
  }, [file, accepts, maxBytes])

  const sendable = picked !== null && (picked.kind === 'pdf' || (picked.kind === 'csv' && picked.preview.ok))

  const onSend = async () => {
    if (!file || !sendable || !name) return
    const saveAs = name
    const url = uploadUrl(sync.upload_path, saveAs, document.baseURI)
    if (!url) { setSend({ state: 'failed', message: 'The upload folder in meta.json is not on this site, so nothing was sent.' }); return }
    setSend({ state: 'sending' })
    try {
      const res = await fetch(url, { method: 'PUT', body: file })
      if (res.ok) {
        setSend({ state: 'done', name: saveAs })
        watchForImport(saveAs)
      } else {
        const why = STATUS_WORDS[res.status]
        setSend({ state: 'failed', message: `The server did not take the file: HTTP ${res.status}${why ? ` (${why})` : res.statusText ? ` (${res.statusText})` : ''}.` })
      }
    } catch (e) {
      setSend({ state: 'failed', message: `The server could not be reached, so nothing was sent${e instanceof Error && e.message ? ` (${e.message})` : ''}.` })
    }
  }

  const footer =
    send.state === 'done' ? (
      <div className="flex justify-end">
        <Button variant="soft" onClick={() => onOpenChange(false)}>Done</Button>
      </div>
    ) : picked ? (
      <div className="flex items-center justify-end gap-2">
        <Button variant="ghost" onClick={() => onFile(null)} disabled={send.state === 'sending'}>Choose another file</Button>
        <Button variant="solid" onClick={onSend} disabled={!sendable || send.state === 'sending'} icon={<Upload {...ICON} />}>
          {send.state === 'sending' ? 'Sending…' : send.state === 'failed' ? 'Try again' : 'Send to the server'}
        </Button>
      </div>
    ) : undefined

  return (
    <Sheet
      open={open}
      onOpenChange={onOpenChange}
      title="Import tradebook"
      description="Your broker's tradebook tells the sheet what you really hold."
      footer={footer}
    >
      <div className="flex flex-col gap-5">
        <input ref={input} id={inputId} type="file" accept={acceptAttr(sync)} onChange={onChange} className="sr-only" tabIndex={-1} aria-label="Tradebook file" />

        {send.state === 'done' ? (
          <div role="status" className="flex items-start gap-3 rounded-md border border-line-subtle bg-pos-soft px-3.5 py-3">
            <span className="mt-0.5 flex size-5 shrink-0 items-center justify-center rounded-full bg-surface-1 text-pos"><Check {...ICON_SM} size={12} strokeWidth={2.5} /></span>
            <div className="min-w-0 text-small text-fg-1">
              <p className="font-medium">Received.</p>
              <p className="mt-0.5 text-fg-2">It is applied to your holdings within 10 minutes and this page refreshes after it.</p>
              <p className="mt-1.5 break-all font-mono text-[12px] leading-[18px] text-fg-2">{send.name}</p>
            </div>
          </div>
        ) : picked ? (
          <section aria-label="The file you chose" className="flex flex-col gap-3">
            <div className="flex items-start gap-3">
              <span aria-hidden className="flex size-9 shrink-0 items-center justify-center rounded-md border border-line-subtle bg-surface-2 text-fg-3"><FileText {...ICON} size={18} /></span>
              <div className="min-w-0">
                <p className="break-all text-h3 text-fg-1">{picked.file.name}</p>
                <p className="text-[12.5px] leading-[18px] text-fg-3">{fmtBytes(picked.file.size)}</p>
              </div>
            </div>

            {picked.kind === 'refused' ? (
              <p role="alert" className="rounded-md border border-line-subtle bg-neg-soft px-3.5 py-2.5 text-small text-fg-1">{picked.problem}</p>
            ) : picked.kind === 'reading' ? (
              <p className="text-small text-fg-2" role="status">Reading the file…</p>
            ) : picked.kind === 'pdf' ? (
              <p className="rounded-md border border-line-subtle bg-surface-2 px-3.5 py-2.5 text-small text-fg-2">
                A PDF contract note is read on the server, so there is nothing to preview here. If the server finds no trades in it, the
                import shows as failed under Recent imports.
              </p>
            ) : picked.preview.ok ? (
              <>
                <p className="text-small text-fg-1" role="status">
                  <span className="tnum font-semibold">{fmtInt(picked.preview.rows)}</span> {picked.preview.rows === 1 ? 'trade' : 'trades'} found. These
                  columns will be read:
                </p>
                <dl className="rounded-md border border-line-subtle bg-surface-2 px-3.5 py-1.5">
                  {TRADE_FIELDS.map((f) => (
                    <Line key={f} label={FIELD_WORDS[f].charAt(0).toUpperCase() + FIELD_WORDS[f].slice(1)}>{picked.preview.columns[f]}</Line>
                  ))}
                </dl>
              </>
            ) : (
              <>
                <p role="alert" className="rounded-md border border-line-subtle bg-neg-soft px-3.5 py-2.5 text-small text-fg-1">{picked.preview.problem}</p>
                {picked.preview.headers.length > 0 && picked.preview.missing.length < TRADE_FIELDS.length ? (
                  <dl className="rounded-md border border-line-subtle bg-surface-2 px-3.5 py-1.5">
                    {TRADE_FIELDS.map((f) => (
                      <Line key={f} label={FIELD_WORDS[f].charAt(0).toUpperCase() + FIELD_WORDS[f].slice(1)}>
                        {picked.preview.columns[f] ?? <span className="font-sans text-neg">Not found</span>}
                      </Line>
                    ))}
                  </dl>
                ) : null}
              </>
            )}

            {sendable && name ? (
              <p className="text-[12.5px] leading-[18px] text-fg-3">
                It is sent to this site's server as <span className="break-all font-mono text-fg-2">{name}</span>. Nothing leaves the browser until you press send.
              </p>
            ) : null}
            {send.state === 'failed' ? (
              <p role="alert" className="rounded-md border border-line-subtle bg-neg-soft px-3.5 py-2.5 text-small text-fg-1">{send.message}</p>
            ) : null}
          </section>
        ) : (
          <div
            data-dropzone
            {...drop}
            className={cn(
              'flex flex-col items-center gap-3 rounded-md border border-dashed px-5 py-8 text-center transition-colors duration-[120ms] ease-standard',
              over ? 'border-accent bg-accent-soft' : 'border-line-strong bg-surface-2/60',
            )}
          >
            <span aria-hidden className="flex size-10 items-center justify-center rounded-md border border-line-subtle bg-surface-1 text-fg-3"><FileUp {...ICON} size={18} /></span>
            <div>
              <p className="text-h3 text-fg-1">Drop a tradebook here</p>
              <p className="mt-0.5 text-small text-fg-2">{acceptWords(sync)}, up to {fmtBytes(sync.max_bytes)}</p>
            </div>
            <Button variant="soft" onClick={choose} icon={<Upload {...ICON} />}>Choose a file</Button>
          </div>
        )}

        <section aria-labelledby={`${inputId}-recent`} className="border-t border-line-subtle pt-4">
          <h3 id={`${inputId}-recent`} className="mb-2.5 text-overline text-fg-2">Recent imports</h3>
          <RecentImports recent={sync.recent} />
        </section>

        <p className="text-[12.5px] leading-[18px] text-fg-3">
          A CSV needs one column each for the trade date, stock symbol, buy or sell, quantity and price. It is checked here before it is
          sent; the server reads it again and {sync.applied ? `applies it ${sync.applied.split(';')[0].trim()}` : 'applies it within minutes'}.
        </p>
      </div>
    </Sheet>
  )
}

/** A badge for the import card: how many of the recent imports failed. */
export function ImportsBadge({ recent }: { recent: TradeImport[] }) {
  const failed = recent.filter((r) => !r.ok).length
  if (recent.length === 0) return null
  return failed > 0 ? <Badge tone="warn">{failed} failed</Badge> : <Badge tone="pos">All applied</Badge>
}
