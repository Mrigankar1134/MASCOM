/** Strips the Yahoo-style exchange suffix: "ADANIGREEN.NS" → "ADANIGREEN" (G3). */
export function bare(t: string): string {
  return t.replace(/\.(NS|BO)$/i, '')
}

export interface FlagInfo {
  /** Event class, or null when the text carries none we know. */
  cls: string | null
  /** The flag without its class prefix. */
  text: string
  /** The untouched producer string (trimmed). */
  raw: string
}

/** The producer cuts filing summaries at this many characters (`summary[:90]` in quantmodel/news.py). */
const SUMMARY_CUT = 90

const CLASSED = /^(HARD_VETO|CATALYST_NEG|CATALYST_POS|EARNINGS|MATERIAL):\s*/
const VETO = /^HARD_VETO\b[^:]*:\s*/
const NEGATIVE = /^Negative filing\b[^:]*:\s*/i

/**
 * Splits a plan flag into its class and remaining text (G13). The producer writes three shapes:
 *   "MATERIAL: text…"                              (any class, news.py)
 *   "HARD_VETO, review before holding: text…"      (comma, not colon)
 *   "Negative filing (flag only): text…"           (a CATALYST_NEG)
 * and the sheet may append a block-deal note ending "(flag only)", "5% price band" or a
 * surveillance note. Anything without a known prefix stays neutral (`cls: null`).
 * A summary cut at exactly the producer's limit gets an ellipsis.
 */
export function parseFlag(flag: string | null | undefined): FlagInfo {
  const s = (flag ?? '').trim()
  if (!s) return { cls: null, text: '', raw: '' }
  let cls: string | null = null
  let text = s
  const classed = CLASSED.exec(s)
  const veto = classed ? null : VETO.exec(s)
  const negative = classed || veto ? null : NEGATIVE.exec(s)
  if (classed) {
    cls = classed[1]
    text = s.slice(classed[0].length)
  } else if (veto) {
    cls = 'HARD_VETO'
    text = s.slice(veto[0].length)
  } else if (negative) {
    cls = 'CATALYST_NEG'
    text = s.slice(negative[0].length)
  }
  // Measured on the untrimmed string: the cut can end on a space.
  const body = (flag ?? '').trimStart().slice(s.length - text.length)
  if (body.length === SUMMARY_CUT && !/[.!?…]$/.test(text.trimEnd())) text = `${text.trimEnd()}…`
  return { cls, text, raw: s }
}

/** `parseFlag`, or null when there is no flag. */
export function readFlag(flag: string | null | undefined): FlagInfo | null {
  return flag && flag.trim() ? parseFlag(flag) : null
}


const TOPICS: [RegExp, string][] = [
  [/merger|amalgamation|demerger|scheme of arrangement/i, 'Merger filing'],
  [/acqui/i, 'Acquisition filing'],
  [/result/i, 'Results'],
  [/\border\b|contract|letter of (award|intent)/i, 'Order filing'],
  [/rating/i, 'Rating change'],
  [/strike|lock-?out/i, 'Strike notice'],
  [/auditor/i, 'Auditor change'],
  [/sebi|penalty|show cause/i, 'Regulator action'],
  [/fund ?rais|qip|preferential|allotment/i, 'Fund raising'],
  [/block deal|bulk deal|overhang|stake sale/i, 'Block sale'],
  [/price band/i, 'Price band'],
  [/asm|gsm|surveillance/i, 'Surveillance'],
]

/** A two- or three-word topic for a flag, readable next to the ticker without opening the row. */
export function flagTopic(info: FlagInfo | null): string {
  if (!info) return ''
  const t = `${info.text} ${info.raw}`
  for (const [re, label] of TOPICS) if (re.test(t)) return label
  if (info.cls === 'HARD_VETO') return 'Veto filing'
  if (info.cls === 'EARNINGS') return 'Results'
  if (info.cls === 'CATALYST_POS' || info.cls === 'CATALYST_NEG') return 'Catalyst filing'
  return 'Filing'
}
