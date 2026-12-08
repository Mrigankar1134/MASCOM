// Light structural guards (no schema library): the producer is ours, so we only
// make sure the root is the right kind of object and that optional collections exist,
// so page code can iterate without null checks (G5, G6, G14).
import type { DataFile, DataFiles, News, Performance, Plan, PlanFile, Research, Tracker, Universe, Meta } from './types'

type Raw = Record<string, unknown>

function isObj(v: unknown): v is Raw {
  return typeof v === 'object' && v !== null && !Array.isArray(v)
}
function arr<T>(v: unknown): T[] {
  return Array.isArray(v) ? (v as T[]) : []
}
function obj<T extends object>(v: unknown): T {
  return (isObj(v) ? v : {}) as T
}
function str(v: unknown, fallback = ''): string {
  return typeof v === 'string' ? v : fallback
}
function requireRoot(name: string, v: unknown): Raw {
  if (!isObj(v)) throw new Error(`${name}.json is not a JSON object`)
  if (typeof v.generated_at !== 'string') throw new Error(`${name}.json has no generated_at stamp`)
  return v
}

function normMeta(r: Raw): Meta {
  return {
    ...(r as unknown as Meta),
    name: str(r.name, 'quantmodel'),
    market: str(r.market, 'NSE India'),
    disclaimer: str(r.disclaimer, 'Research output, not investment advice. The system never places orders.'),
    schedule: arr(r.schedule),
    horizons: arr(r.horizons),
  }
}

function normPlan(r: Raw): PlanFile {
  const sector_weights = obj<Record<string, number>>(r.sector_weights)
  if (typeof r.status !== 'string') {
    // The sheet never ran (G14): only {generated_at, sector_weights, source}.
    return { generated_at: r.generated_at as string, sector_weights, source: str(r.source) }
  }
  const p = r as unknown as Plan
  const checks = obj<Plan['checks']>(r.checks)
  const coefficients = obj<Plan['coefficients']>(r.coefficients)
  return {
    ...p,
    reasons: arr(r.reasons),
    tax_ideas: arr(r.tax_ideas),
    realized_this_fy: obj(r.realized_this_fy),
    last_rebalance: (r.last_rebalance as string | null) ?? null,
    next_rebalance: (r.next_rebalance as string | null) ?? null,
    regime: obj(r.regime),
    checks: {
      ...checks,
      missing: arr(checks.missing),
      mismatch: arr(checks.mismatch),
      nse_checked: Boolean(checks.nse_checked),
      max_diff: checks.max_diff ?? null,
      bands: obj(checks.bands),
      surveillance: isObj(checks.surveillance) ? (checks.surveillance as Record<string, string>) : null,
    },
    coefficients: {
      flips: coefficients.flips ?? null,
      norm_ratio: coefficients.norm_ratio ?? null,
      alert: Boolean(coefficients.alert),
    },
    orders: arr(r.orders),
    guardrails: arr(r.guardrails),
    drivers: obj(r.drivers),
    risk_contribution: obj(r.risk_contribution),
    flags: obj(r.flags),
    sector_weights,
    source: str(r.source),
  }
}

function normUniverse(r: Raw): Universe {
  return { ...(r as unknown as Universe), stocks: arr(r.stocks), model: str(r.model), as_of: str(r.as_of) }
}

function normPerformance(r: Raw): Performance {
  const p = r as unknown as Performance
  const block = <T extends object>(v: unknown): T => ({ dates: [], ...obj<T>(v) })
  return {
    ...p,
    period: (Array.isArray(r.period) && r.period.length === 2 ? r.period : ['', '']) as [string, string],
    labels: obj(r.labels),
    notes: arr(r.notes),
    summary: arr(r.summary),
    growth: block(r.growth),
    drawdown: block(r.drawdown),
    yearly: { years: [], ...obj<Partial<Performance['yearly']>>(r.yearly) },
    since_etf: { dates: [], start: '', labels: {}, ...obj<Partial<Performance['since_etf']>>(r.since_etf) },
  }
}

function normResearch(r: Raw): Research {
  return {
    ...(r as unknown as Research),
    ladder: arr(r.ladder),
    verdicts: arr(r.verdicts),
    robustness: arr(r.robustness),
    survivorship: arr(r.survivorship),
    events: arr(r.events),
    accounts: arr(r.accounts),
    notes: str(r.notes),
  }
}

function normTracker(r: Raw): Tracker {
  return {
    ...(r as unknown as Tracker),
    comparison: arr(r.comparison),
    current: obj(r.current),
    live_days: arr(r.live_days),
    cost_floor: typeof r.cost_floor === 'number' ? r.cost_floor : 0,
    schedule: arr(r.schedule),
  }
}

function normNews(r: Raw): News {
  return { ...(r as unknown as News), recent: arr(r.recent), monthly: arr(r.monthly) }
}

const NORMALIZERS: { [K in DataFile]: (r: Raw) => DataFiles[K] } = {
  meta: normMeta,
  plan: normPlan,
  universe: normUniverse,
  performance: normPerformance,
  research: normResearch,
  tracker: normTracker,
  news: normNews,
}

export function normalize<K extends DataFile>(name: K, raw: unknown): DataFiles[K] {
  return NORMALIZERS[name](requireRoot(name, raw))
}
