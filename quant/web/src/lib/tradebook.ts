// Tradebook import: everything the drop zone decides before a byte leaves the browser.
// Pure functions (no DOM): the file name the server will see, the size and type check, and a
// CSV reading that finds the five columns a tradebook needs.

// ---------------------------------------------------------------- file name
const pad = (n: number) => String(n).padStart(2, '0')

/** "20261209-141805" in IST wall-clock time, whatever the browser's zone. */
export function stampIST(now: Date = new Date()): string {
  const d = new Date(now.getTime() + 330 * 60_000)
  return (
    `${d.getUTCFullYear()}${pad(d.getUTCMonth() + 1)}${pad(d.getUTCDate())}-` +
    `${pad(d.getUTCHours())}${pad(d.getUTCMinutes())}${pad(d.getUTCSeconds())}`
  )
}

export const MAX_NAME = 80

/** The extension of a file name, lower-case, without the dot ("" when there is none). */
export function extensionOf(name: string): string {
  const m = /\.([A-Za-z0-9]{1,8})$/.exec(name.trim())
  return m ? m[1].toLowerCase() : ''
}

/**
 * The name the file is uploaded under: `web-YYYYMMDD-HHMMSS-<original name>`, with the original
 * reduced to [A-Za-z0-9._-], at most 80 characters in all, the extension kept. No path separators,
 * no leading dot and no ".." can survive, so the name is always one plain file in the upload folder.
 */
export function safeUploadName(original: string, now: Date = new Date()): string {
  const base = original.split(/[\\/]/).pop() ?? ''
  const ext = extensionOf(base)
  const stemRaw = ext ? base.slice(0, base.length - ext.length - 1) : base
  const stem = stemRaw
    .normalize('NFKD')
    .replace(/[^A-Za-z0-9._-]+/g, '-')
    .replace(/\.{2,}/g, '.')
    .replace(/-{2,}/g, '-')
    .replace(/^[.-]+|[.-]+$/g, '')
  const prefix = `web-${stampIST(now)}-`
  const suffix = ext ? `.${ext}` : ''
  const room = Math.max(1, MAX_NAME - prefix.length - suffix.length)
  const cut = (stem || 'tradebook').slice(0, room).replace(/[.-]+$/g, '') || 'tradebook'
  return `${prefix}${cut}${suffix}`
}

// ---------------------------------------------------------------- size and type
export interface UploadRules { accepts: string[]; max_bytes: number }

export function fmtBytes(n: number): string {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1).replace(/\.0$/, '')} MB`
  if (n >= 1_000) return `${Math.round(n / 1_000)} KB`
  return `${n} bytes`
}

/** Null when the file may be sent; otherwise the reason, in plain words. */
export function checkFile(file: { name: string; size: number }, rules: UploadRules): string | null {
  const ext = extensionOf(file.name)
  const list = rules.accepts.map((a) => `.${a}`).join(' or ')
  if (!ext || !rules.accepts.includes(ext)) {
    return `This is ${ext ? `a .${ext} file` : 'a file with no extension'}. Only ${list} tradebooks can be imported.`
  }
  if (file.size === 0) return 'This file is empty.'
  if (file.size > rules.max_bytes) {
    return `This file is ${fmtBytes(file.size)}. The limit is ${fmtBytes(rules.max_bytes)}; export a shorter date range and try again.`
  }
  return null
}

// ---------------------------------------------------------------- CSV
/** Splits CSV text into rows of cells. Quotes, doubled quotes and line breaks inside quotes are handled. */
export function parseCsv(text: string, delimiter = ','): string[][] {
  const rows: string[][] = []
  let row: string[] = []
  let cell = ''
  let quoted = false
  const src = text.replace(/^﻿/, '')
  for (let i = 0; i < src.length; i++) {
    const ch = src[i]
    if (quoted) {
      if (ch === '"') {
        if (src[i + 1] === '"') { cell += '"'; i++ } else quoted = false
      } else cell += ch
    } else if (ch === '"') quoted = true
    else if (ch === delimiter) { row.push(cell); cell = '' }
    else if (ch === '\n' || ch === '\r') {
      if (ch === '\r' && src[i + 1] === '\n') i++
      row.push(cell); cell = ''
      rows.push(row); row = []
    } else cell += ch
  }
  if (cell !== '' || row.length > 0) { row.push(cell); rows.push(row) }
  return rows.filter((r) => r.some((c) => c.trim() !== ''))
}

/** Comma, semicolon or tab: whichever splits the first line into the most cells. */
export function detectDelimiter(text: string): string {
  const first = text.replace(/^﻿/, '').split(/\r?\n/).find((l) => l.trim() !== '') ?? ''
  let best = ','
  let most = 0
  for (const d of [',', ';', '\t']) {
    const n = parseCsv(first, d)[0]?.length ?? 0
    if (n > most) { most = n; best = d }
  }
  return best
}

export type TradeField = 'date' | 'symbol' | 'side' | 'qty' | 'price'
export const TRADE_FIELDS: TradeField[] = ['date', 'symbol', 'side', 'qty', 'price']
/** How each field is named to a person. */
export const FIELD_WORDS: Record<TradeField, string> = {
  date: 'trade date', symbol: 'stock symbol', side: 'buy or sell', qty: 'quantity', price: 'price',
}

const norm = (h: string) => h.toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim()

/** Header names brokers use (Zerodha, Groww, Upstox, Fyers, ICICI Direct exports), normalised. */
const EXACT: Record<TradeField, string[]> = {
  date: ['date', 'trade date', 'trade time', 'order execution time', 'execution time', 'date time', 'datetime', 'time', 'executed at', 'trade date time', 'transaction date'],
  symbol: ['symbol', 'tradingsymbol', 'trading symbol', 'scrip', 'scrip name', 'stock', 'stock name', 'stock symbol', 'instrument', 'security', 'security name', 'ticker', 'scrip symbol'],
  side: ['side', 'trade type', 'type', 'buy sell', 'b s', 'transaction type', 'action', 'buy or sell', 'trade side', 'order side'],
  qty: ['qty', 'quantity', 'traded qty', 'traded quantity', 'trade qty', 'filled qty', 'filled quantity', 'shares', 'trade quantity'],
  price: ['price', 'trade price', 'traded price', 'avg price', 'average price', 'rate', 'fill price', 'execution price', 'avg trade price'],
}
/** Looser fallbacks, tried only when no header matches exactly. */
const LOOSE: Record<TradeField, RegExp> = {
  date: /\b(date|time)\b/,
  symbol: /\b(symbol|scrip|ticker|instrument)\b/,
  side: /\b(buy sell|trade type|transaction type|side)\b/,
  qty: /\b(qty|quantity)\b/,
  price: /\b(price|rate)\b/,
}

export interface CsvPreview {
  ok: boolean
  /** Data rows (the header is not counted). */
  rows: number
  headers: string[]
  /** The header found for each field, as written in the file. */
  columns: Partial<Record<TradeField, string>>
  missing: TradeField[]
  /** What is wrong, in plain words; null when the file can be sent. */
  problem: string | null
}

/** Finds the header for each of the five fields; a header is used for one field only. */
export function detectColumns(headers: string[]): { columns: Partial<Record<TradeField, string>>; missing: TradeField[] } {
  const normed = headers.map(norm)
  const taken = new Set<number>()
  const columns: Partial<Record<TradeField, string>> = {}
  const claim = (f: TradeField, test: (h: string) => boolean) => {
    if (columns[f] !== undefined) return
    const i = normed.findIndex((h, idx) => !taken.has(idx) && h !== '' && test(h))
    if (i >= 0) { columns[f] = headers[i].trim(); taken.add(i) }
  }
  for (const f of TRADE_FIELDS) claim(f, (h) => EXACT[f].includes(h))
  for (const f of TRADE_FIELDS) claim(f, (h) => LOOSE[f].test(h))
  return { columns, missing: TRADE_FIELDS.filter((f) => columns[f] === undefined) }
}

function listWords(words: string[]): string {
  if (words.length <= 1) return words.join('')
  return `${words.slice(0, -1).join(', ')} and ${words[words.length - 1]}`
}

/** Reads a tradebook CSV far enough to say whether it can be imported, and why not when it cannot. */
export function previewCsv(text: string): CsvPreview {
  const table = parseCsv(text, detectDelimiter(text))
  const empty = { rows: 0, headers: [], columns: {}, missing: [...TRADE_FIELDS] }
  if (table.length === 0) return { ok: false, ...empty, problem: 'This file is empty: there is no header line and no trades.' }
  const headers = table[0].map((h) => h.trim())
  const rows = table.length - 1
  const { columns, missing } = detectColumns(headers)
  const shown = headers.filter(Boolean).slice(0, 12).join(', ')
  if (missing.length > 0) {
    const found = TRADE_FIELDS.length - missing.length
    const problem = found === 0
      ? `This does not look like a tradebook: none of the columns it needs were found (${listWords(TRADE_FIELDS.map((f) => FIELD_WORDS[f]))}). ` +
        `The first line of the file reads: ${shown || 'nothing'}.`
      : `This file has no column for the ${listWords(missing.map((f) => FIELD_WORDS[f]))}. ` +
        `A tradebook needs one column each for the ${listWords(TRADE_FIELDS.map((f) => FIELD_WORDS[f]))}. ` +
        `The columns in this file are: ${shown}.`
    return { ok: false, rows, headers, columns, missing, problem }
  }
  if (rows === 0) {
    return { ok: false, rows, headers, columns, missing, problem: 'This file has the right columns but no trades under them.' }
  }
  return { ok: true, rows, headers, columns, missing, problem: null }
}

// ---------------------------------------------------------------- where it goes
/**
 * The URL a file is sent to: the server's upload folder (relative to the site) plus the safe name.
 * Null when the folder would leave this site: an upload never goes to another origin.
 */
export function uploadUrl(uploadPath: string, name: string, base: string): string | null {
  try {
    const folder = uploadPath.endsWith('/') ? uploadPath : `${uploadPath}/`
    const baseUrl = new URL(base)
    const url = new URL(folder + encodeURIComponent(name), baseUrl)
    return url.origin === baseUrl.origin ? url.href : null
  } catch {
    return null
  }
}
