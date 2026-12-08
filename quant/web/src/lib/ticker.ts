/** Strips the Yahoo-style exchange suffix: "ADANIGREEN.NS" → "ADANIGREEN" (G3). */
export function bare(t: string): string {
  return t.replace(/\.(NS|BO)$/i, '')
}

const FLAG_RE = /^(HARD_VETO|CATALYST_NEG|CATALYST_POS|EARNINGS|MATERIAL):\s*/

/** Splits a plan flag "CLASS: text…" into its class and remaining text (G13). */
export function parseFlag(flag: string | null | undefined): { cls: string | null; text: string } {
  if (!flag) return { cls: null, text: '' }
  const m = FLAG_RE.exec(flag)
  return m ? { cls: m[1], text: flag.slice(m[0].length) } : { cls: null, text: flag }
}
