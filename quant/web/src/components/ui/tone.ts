export type Tone = 'neutral' | 'accent' | 'pos' | 'neg' | 'warn'

/** Text ink for a tone (icons, deltas). Neutral reads as secondary text. */
export const TONE_TEXT: Record<Tone, string> = {
  neutral: 'text-fg-2',
  accent: 'text-accent-fg',
  pos: 'text-pos',
  neg: 'text-neg',
  warn: 'text-warn',
}

/** Soft background wash for a tone (badges, callouts). */
export const TONE_SOFT: Record<Tone, string> = {
  neutral: 'bg-neutral-soft',
  accent: 'bg-accent-soft',
  pos: 'bg-pos-soft',
  neg: 'bg-neg-soft',
  warn: 'bg-warn-soft',
}

/** Solid fill for a tone (bars, dots, meters). */
export const TONE_SOLID: Record<Tone, string> = {
  neutral: 'bg-fg-3',
  accent: 'bg-accent',
  pos: 'bg-pos',
  neg: 'bg-neg',
  warn: 'bg-warn',
}

/** CSS colour value for a tone (inline styles, SVG). */
export const TONE_VAR: Record<Tone, string> = {
  neutral: 'var(--fg-3)',
  accent: 'var(--accent)',
  pos: 'var(--pos)',
  neg: 'var(--neg)',
  warn: 'var(--warn)',
}
