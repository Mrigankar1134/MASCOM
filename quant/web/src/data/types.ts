// Types derived from the real files in public/data/*.json (producer: quantmodel/webexport.py).

export type ISODate = string;     // "2026-12-08"
export type Stamp = string;       // "2026-12-09 02:28:38+05:30"
type Open<T extends string> = T | (string & {});

// ---- meta.json
export interface ScheduleJob { time: string; job: string; what: string }   // time: "09:05" or "08:00-15:00"
export type HorizonStatus = Open<'live' | 'research' | 'tracking' | 'avoid only' | 'no calls' | 'gated'>;
export interface Horizon { horizon: string; status: HorizonStatus; note: string }
/** One tradebook the server picked up (from the website's drop zone or from S3). */
export interface TradeImport { at: string; file: string; source: Open<'website' | 's3'>; ok: boolean; message?: string }
/** Where the site may PUT a tradebook, and what happened to the last few. Absent on servers without the feature. */
export interface TradesSync {
  recent: TradeImport[];
  upload_path: string;            // "upload/trades/" (relative to the site, same origin)
  accepts: string[];              // ["csv", "pdf"]
  max_bytes: number;              // 2000000
  applied: string;                // "within 10 minutes; the site's data refreshes after it"
}
export interface Meta {
  generated_at: Stamp; name: string; market: string; disclaimer: string;
  schedule: ScheduleJob[]; horizons: Horizon[];
  trades_sync?: TradesSync;
  execution?: Execution;
}
/** Real fills (from synced tradebooks) against the plan's reference price; bps, positive = cost. */
export interface ExecutionRow {
  date: ISODate; ticker: string; side: string; qty: number; fill: number; reference: number | null;
  plan_date: ISODate | null; slippage_bps: number | null; charges_bps: number | null;
}
export interface Execution {
  model_bps: number; n: number; matched?: number; slippage_bps?: number | null; charges_bps?: number | null;
  total_bps?: number | null; recent: ExecutionRow[];
}

// ---- plan.json
export type PlanStatus = 'ACTIVE' | 'HALF-SIZE' | 'PAUSED';
export type OrderAction = 'BUY' | 'ADD' | 'TRIM' | 'SELL' | 'HOLD';
/** `research`: the orders are paper-tracked. `live`: the engine passed its gate. Anything else reads as research. */
export type PlanMode = Open<'research' | 'live'>;
/** The test the engine must pass before its orders are more than paper. */
export interface Gate { name: string; passed: boolean; engine_after_tax: number; gate_after_tax: number; period: [ISODate, ISODate] }
/** When to place an order: the default (at the open) or the intraday tracker's revision of it. */
export interface OrderTiming { advice: string; at: string | null; source: Open<'intraday tracker' | 'default'> }
export interface Order {
  action: OrderAction; ticker: string;            // "ADANIGREEN.NS"
  sector: string; qty: number;                    // signed share delta; 0 for HOLD
  target_qty: number; price: number;
  limit_low: number; limit_high: number;          // price × (1 ∓ 0.003)
  target_weight: number;                          // fraction of NAV
  tier: number | null; z: number | null;
  note: string;                                   // tax/lot notes; may contain **markdown bold**; "" today
  est_cost: number; flag: string;                 // "" or "MATERIAL: …"
  timing?: OrderTiming | null;                    // absent on old sheets and on HOLD lines
}
export interface Regime {
  nifty_vs_200d: number; vol_20d: number; vol_pctile_3y: number; breadth_50d: number; crash_state: boolean;
}
export interface Checks {
  missing: string[]; nse_checked: boolean; max_diff: number | null; mismatch: string[];
  bands: Record<string, number>;                  // ticker → band %
  surveillance: Record<string, string> | null;    // null = lists not reachable
}
export interface Coefficients { flips: number | null; norm_ratio: number | null; alert: boolean }
export interface Guardrail { metric: string; value: string; limit: string; pass: boolean }
export interface Plan {
  generated_at: Stamp; date: ISODate;
  status: PlanStatus;                             // the sheet's data / regime status, not whether to trade
  reasons: string[];
  mode?: PlanMode; mode_reason?: string; default_allocation?: string; gate?: Gate;
  rebalance_due: boolean; crash_trim: boolean; tax_ideas: string[];
  realized_this_fy: { stcg?: number; ltcg?: number };
  last_rebalance: ISODate | null; next_rebalance: ISODate | null;
  nav: number; cash: number; holdings_file: boolean;
  regime: Regime; checks: Checks; coefficients: Coefficients;
  orders: Order[]; guardrails: Guardrail[];
  drivers: Record<string, string[]>;              // ticker.NS → ["momentum and trend (+)", "volatility and risk (−)"]
  risk_contribution: Record<string, number>;      // ticker.NS → share of portfolio risk (sums to 1)
  flags: Record<string, string>;                  // ticker.NS → "CLASS: summary…" (also non-plan tickers)
  sector_weights: Record<string, number>;         // sector → weight of NAV, sorted desc
  brief?: string;                                 // optional language-model summary (only numbers from the sheet)
  source: string;
}
export type PlanFile = Plan | { generated_at: Stamp; sector_weights: Record<string, number>; source: string };
export const hasPlan = (p: PlanFile): p is Plan => typeof (p as Plan).status === 'string';

// ---- universe.json
export interface Stock {
  ticker: string; sector: string; price: number;
  ret_1m: number | null; ret_3m: number | null; ret_1y: number | null;
  vol: number | null;                              // 63-day annualised
  liquidity_rank: number | null;                   // 1 = most traded
  eligible: boolean;                               // in the 100 most traded
  score_pct: number | null; tier: number | null; z: number | null;   // null when not eligible
}
export interface Universe { generated_at: Stamp; as_of: ISODate; model: string; stocks: Stock[] }

// ---- performance.json
export type StrategyKey = 'plan' | 'optimiser' | 'old_plan' | 'ew100' | 'momentum30' | 'niftybees';
export type SinceKey = 'plan' | 'ew100' | 'momentum_etf' | 'niftybees';
export interface StrategySummary {
  key: StrategyKey; label: string; cagr_pre_tax: number; cagr_after_tax: number;
  sharpe: number | null; max_drawdown: number | null; volatility: number | null; turnover: number | null;
}
export type SeriesBlock<K extends string> = { dates: ISODate[] } & Partial<Record<K, number[]>>;
/** The backtest blocks every view of the Performance tab reads. */
export interface PerformanceView {
  period: [ISODate, ISODate];
  labels: Partial<Record<StrategyKey, string>>; notes: string[];
  summary: StrategySummary[];
  growth: SeriesBlock<StrategyKey>;       // weekly, growth of 1
  drawdown: SeriesBlock<StrategyKey>;     // weekly, ≤ 0
  yearly: { years: number[] } & Partial<Record<StrategyKey, number[]>>;
}
/** Point-in-time universe (delisted companies included): plan, ew100, momentum30, niftybees. */
export type PitKey = 'plan' | 'ew100' | 'momentum30' | 'niftybees';
export type PitBlock = PerformanceView;
/** Top-level fields are the legacy "survivor" view (today's stock list); `pit` is the honest one. */
export interface Performance extends PerformanceView {
  generated_at: Stamp;
  since_etf: SeriesBlock<SinceKey> & { start: ISODate; labels: Partial<Record<SinceKey, string>> };
  pit?: PitBlock | null;                  // null / absent in files written before the point-in-time run
}

// ---- research.json
export interface LadderRow {
  horizon: '3m' | '1m'; variant: string; description: string;
  ic: number; ic_t: number; top_vs_avg: number; top_t: number;
  size_exposure: number; size_neutral: number; size_neutral_t: number;
}
export type VerdictStatus = Open<'adopted' | 'rejected' | 'flag only' | 'flag + no adding'>;
export interface Verdict { area: Open<'Model' | 'Portfolio' | 'Events' | 'Intraday'>; change: string; result: string; status: VerdictStatus }
export interface RobustnessCheck { check: string; value: string; verdict: string }
export interface SurvivorshipYear { year: number; top100_ever: number; missing: number; share_missing: number; examples: string }
export interface EventStudyRow {
  class: string; events: number; already_gone: number; after_5d: number; t: number;
  tail: number; tail_control: number; rule: string;
}
export interface AccountRow { account: string; after_tax: number }
/** What is actually running today, in one line each. */
export interface ActiveRule { rule: string; detail: string; kind: Open<'allocation' | 'research' | 'gate' | 'tracking'> }
export interface Research {
  generated_at: Stamp; active_rules?: ActiveRule[]; ladder: LadderRow[]; verdicts: Verdict[]; robustness: RobustnessCheck[];
  survivorship: SurvivorshipYear[]; events: EventStudyRow[]; accounts: AccountRow[]; notes: string;
}

// ---- tracker.json
export interface TrackerVariant {
  key: Open<'base' | 'long' | 'nomarket' | 'sector_long'>; label: string;
  ic: number; ic_t: number; tmb: number; tmb_t: number; days: number; ic_pos_share: number;
}
export interface TrackerCurrent {
  dates?: ISODate[]; ic?: number[]; ic_roll20?: (number | null)[]; tmb_cum?: number[];
  by_snapshot?: { snapshot: string; ic: number }[];      // "09:45" … "14:45"
}
export interface Tracker {
  generated_at: Stamp; comparison: TrackerVariant[]; current: TrackerCurrent;
  live_days: { date: string; rows: number }[]; cost_floor: number; schedule: string[];
}

// ---- news.json
export type EventClass = 'HARD_VETO' | 'CATALYST_NEG' | 'CATALYST_POS' | 'EARNINGS' | 'MATERIAL';
export interface Filing {
  time: string; ticker: string; class: Open<EventClass>; summary: string; link: string;
  /** Rows with the same group are one disclosure filed more than once; `primary` marks the row to show. */
  group?: number; primary?: boolean;
  related?: number;                       // how many other rows share the group
}
export type MonthlyCounts = { month: string } & Partial<Record<EventClass, number>>;   // month "2023-01"
export interface News {
  generated_at: Stamp; recent: Filing[]; monthly: MonthlyCounts[];
  classes?: EventClass[]; total_filings?: number; material?: number;
  llm?: LlmReadings;
}
/** The language model's reading of filings the rules left ambiguous (HARD_VETO here blocks adding). */
export interface LlmReading {
  session: ISODate; ticker: string; rule_class: string; llm_class: Open<EventClass> | 'ROUTINE';
  reason: string; link: string;
}
export interface LlmReadings { model?: string | null; counts: Record<string, number>; items: LlmReading[] }

export interface DataFiles { meta: Meta; plan: PlanFile; universe: Universe; performance: Performance; research: Research; tracker: Tracker; news: News }
export type DataFile = keyof DataFiles;
