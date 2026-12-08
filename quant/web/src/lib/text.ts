// Text the producer writes, tidied for display. Nothing here changes a value.

/**
 * The producer writes plain ASCII ("-37.1%", "46-200 trials", "2.4x", "HARD_VETO"). These strings are
 * shown as they are, with typographic fixes so they match numbers formatted by lib/format:
 * a true minus before a number, an en dash inside a numeric range, "×" for multiples and products,
 * and the class constant spelled as words.
 */
export function tidy(s: string): string {
  return s
    .replace(/(^|[\s(])-(?=\d)/g, '$1−')
    .replace(/(\d)-(?=\d)/g, '$1–')
    .replace(/(\d)x\b/g, '$1×')
    .replace(/ x /g, ' × ')
    .replace(/\bHARD_VETO\b/g, 'Hard-veto')
}

/** NSE keeps one line of at most this many characters per filing (news.json). */
const SUMMARY_CAP = 240

/**
 * NSE summaries come in two shapes: "Subject: text…" and "text… |SUBJECT: Subject-XBRL".
 * The subject becomes a headline; the text stays as written. A summary cut at the cap gets an ellipsis.
 */
export function splitSummary(summary: string): { subject: string | null; body: string } {
  const raw = summary.trim()
  const cut = raw.length >= SUMMARY_CAP && !/[.!?]$/.test(raw)
  const finish = (s: string) => (cut ? `${s.replace(/[\s,;:(]+$/, '')}…` : s)

  const tail = /^(.*?)\s*\|\s*SUBJECT:\s*(.*)$/s.exec(raw)
  if (tail) {
    const body = tail[1].trim()
    // A subject cut off by the cap is not worth showing ("Ge").
    const subject = cut ? null : tail[2].replace(/-XBRL$/i, '').trim()
    return { subject: subject || null, body: cut ? `${body}…` : body }
  }
  const head = /^([A-Z][^:|]{2,64}):\s+(.+)$/s.exec(raw)
  if (head) return { subject: head[1].trim(), body: finish(head[2].trim()) }
  return { subject: null, body: finish(raw) }
}
