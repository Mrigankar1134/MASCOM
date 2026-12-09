// The model's "drivers" in plain words. The producer writes the feature group and the sign of its
// contribution to the score ("momentum and trend (+)", "volatility and risk (−)"). The label says
// what the group did to the score (helps / hurts), never what its level is: a (+) on "volatility and
// risk" means the risk profile raised the score, not that the stock is volatile.

const DRIVER_RE = /^(.*?)\s*\(([+\-−])\)\s*$/

/** Subject and whether it takes a plural verb ("Recent moves help", "Trend helps"). */
const GROUPS: Record<string, { subject: string; plural?: boolean }> = {
  'momentum and trend': { subject: 'Trend' },
  'recent moves (reversal)': { subject: 'Recent moves', plural: true },
  'volatility and risk': { subject: 'Risk profile' },
  'liquidity and size': { subject: 'Liquidity' },
}

export interface DriverLabel {
  /** "Trend helps", "Risk profile hurts"; the bare subject when the producer gave no sign. */
  text: string
  /** The producer's feature group, as written ("momentum and trend"). */
  group: string
  /** true raised the score, false lowered it, null when there is no sign. */
  up: boolean | null
}

/** "today's bar" → "Today's Bar": the first letter of each word, nothing else touched. */
export function titleCase(s: string): string {
  return s.trim().replace(/(^|[\s/-])([a-z])/g, (_m, lead: string, ch: string) => lead + ch.toUpperCase())
}

export function driverLabel(driver: string): DriverLabel {
  const m = DRIVER_RE.exec(driver)
  const group = (m ? m[1] : driver).trim()
  const up = m ? m[2] === '+' : null
  const known = GROUPS[group.toLowerCase()]
  const subject = known?.subject ?? titleCase(group)
  if (up === null) return { text: subject, group, up }
  const verb = up ? 'help' : 'hurt'
  return { text: `${subject} ${known?.plural ? verb : `${verb}s`}`, group, up }
}

/** One sentence for tooltips and screen readers: what the group did, in the model's own terms. */
export function driverSentence(d: DriverLabel): string {
  if (d.up === null) return `Feature group: ${d.group}.`
  return `The "${d.group}" features ${d.up ? 'raised' : 'lowered'} this stock's score. That is their contribution, not their level.`
}
