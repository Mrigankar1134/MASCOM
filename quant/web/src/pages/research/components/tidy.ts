// `tidy` lives in @/lib/text (shared by every page that prints producer strings).
export { tidy } from '@/lib/text'

/** "+ size and beta removed (current)" → the text without the marker, and whether it was there. */
export function splitCurrent(s: string): { text: string; current: boolean } {
  const current = /\(current\)/i.test(s)
  return { text: current ? s.replace(/\s*\(current\)\s*/i, ' ').trim() : s, current }
}
