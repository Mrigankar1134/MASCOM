// The producer writes plain ASCII ("-37.1%", "46-200 trials", "2.4x"). These strings are shown
// as they are, with three typographic fixes so they match numbers formatted by lib/format:
// a true minus before a number, an en dash inside a numeric range, and "×" for multiples and products.
export function tidy(s: string): string {
  return s
    .replace(/(^|[\s(])-(?=\d)/g, '$1−')
    .replace(/(\d)-(?=\d)/g, '$1–')
    .replace(/(\d)x\b/g, '$1×')
    .replace(/ x /g, ' × ')
}

/** "+ size and beta removed (current)" → the text without the marker, and whether it was there. */
export function splitCurrent(s: string): { text: string; current: boolean } {
  const current = /\(current\)/i.test(s)
  return { text: current ? s.replace(/\s*\(current\)\s*/i, ' ').trim() : s, current }
}
