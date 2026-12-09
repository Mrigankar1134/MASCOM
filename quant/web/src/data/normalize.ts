// Light structural guards (no schema library): the producer is ours, so we only
// make sure the root is the right kind of object and that optional collections exist,
// so page code can iterate without null checks (G5, G6, G14).
import type {
  DataFile, DataFiles, Gate, Meta, News, Performance, PitBlock, Plan, PlanFile, Research, Tracker, TradesSync, Universe,
} from './types'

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

/** The upload block only counts when it names a path: without one there is nowhere to send a file. */
function normTradesSync(v: unknown): TradesSync | undefined {
  if (!isObj(v) || typeof v.upload_path !== 'string' || v.upload_path.trim() === '') return undefined
  const accepts = arr<unknown>(v.accepts).filter((x): x is string => typeof x === 'string').map((x) => x.toLowerCase().replace(/^\./, ''))
  return {
    recent: arr<TradesSync['recent'][number]>(v.recent).filter((x) => isObj(x) && typeof (x as Raw).file === 'string'),
    upload_path: v.upload_path,
    accepts: accepts.length > 0 ? accepts : ['csv', 'pdf'],
    max_bytes: typeof v.max_bytes === 'number' && v.max_bytes > 0 ? v.max_bytes : 2_000_000,
    applied: str(v.applied),
  }
}

function normMeta(r: Raw): Meta {
  return {
    ...(r as unknown as Meta),
    trades_sync: normTradesSync(r.trades_sync),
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
  const gate = isObj(r.gate) && typeof r.gate.engine_after_tax === 'number' && typeof r.gate.gate_after_tax === 'number'
    ? ({
        ...(r.gate as unknown as Gate),
        name: str(r.gate.name),
        passed: r.gate.passed === true,
        period: (Array.isArray(r.gate.period) && r.gate.period.length === 2 ? r.gate.period : ['', '']) as [string, string],
      })
    : undefined
  return {
    ...p,
    mode: typeof r.mode === 'string' ? r.mode : undefined,
    mode_reason: typeof r.mode_reason === 'string' ? r.mode_reason : undefined,
    default_allocation: typeof r.default_allocation === 'string' ? r.default_allocation : undefined,
    gate,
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

function normView(r: Raw): PitBlock {
  const block = <T extends object>(v: unknown): T => ({ dates: [], ...obj<T>(v) })
  return {
    period: (Array.isArray(r.period) && r.period.length === 2 ? r.period : ['', '']) as [string, string],
    labels: obj(r.labels),
    notes: arr<unknown>(r.notes).filter((n): n is string => typeof n === 'string'),
    summary: arr(r.summary),
    growth: block(r.growth),
    drawdown: block(r.drawdown),
    yearly: { years: [], ...obj<Partial<Performance['yearly']>>(r.yearly) },
  }
}

function normPerformance(r: Raw): Performance {
  const p = r as unknown as Performance
  // The point-in-time block counts only when it carries a summary: an empty object is "not run yet".
  const pit = isObj(r.pit) && arr(r.pit.summary).length > 0 ? normView(r.pit) : null
  return {
    ...p,
    ...normView(r),
    pit,
    since_etf: { dates: [], start: '', labels: {}, ...obj<Partial<Performance['since_etf']>>(r.since_etf) },
  }
}

function normResearch(r: Raw): Research {
  return {
    ...(r as unknown as Research),
    active_rules: arr<unknown>(r.active_rules).filter((x) => isObj(x) && typeof x.rule === 'string') as Research['active_rules'],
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
