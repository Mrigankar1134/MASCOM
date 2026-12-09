// Types derived from the real files in public/data/*.json (producer: quantmodel/webexport.py).

export type ISODate = string;     // "2026-12-08"
export type Stamp = string;       // "2026-12-09 02:28:38+05:30"
type Open<T extends string> = T | (string & {});

// ---- meta.json
export interface ScheduleJob { time: string; job: string; what: string }   // time: "09:05" or "08:00-15:00"
export type HorizonStatus = Open<'live' | 'tracking' | 'avoid only' | 'no calls' | 'gated'>;
export interface Horizon { horizon: string; status: HorizonStatus; note: string }
export interface Meta {
  generated_at: Stamp; name: string; market: string; disclaimer: string;
  schedule: ScheduleJob[]; horizons: Horizon[];
}

// ---- plan.json
export type PlanStatus = 'ACTIVE' | 'HALF-SIZE' | 'PAUSED';
export type OrderAction = 'BUY' | 'ADD' | 'TRIM' | 'SELL' | 'HOLD';
export interface Order {
  action: OrderAction; ticker: string;            // "ADANIGREEN.NS"
  sector: string; qty: number;                    // signed share delta; 0 for HOLD
  target_qty: number; price: number;
  limit_low: number; limit_high: number;          // price × (1 ∓ 0.003)
  target_weight: number;                          // fraction of NAV
  tier: number | null; z: number | null;
  note: string;                                   // tax/lot notes; may contain **markdown bold**; "" today
  est_cost: number; flag: string;                 // "" or "MATERIAL: …"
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
  generated_at: Stamp; date: ISODate; status: PlanStatus; reasons: string[];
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
export interface Performance {
  generated_at: Stamp; period: [ISODate, ISODate];
  labels: Partial<Record<StrategyKey, string>>; notes: string[];
  summary: StrategySummary[];
  growth: SeriesBlock<StrategyKey>;       // weekly, growth of 1
  drawdown: SeriesBlock<StrategyKey>;     // weekly, ≤ 0
  yearly: { years: number[] } & Partial<Record<StrategyKey, number[]>>;
  since_etf: SeriesBlock<SinceKey> & { start: ISODate; labels: Partial<Record<SinceKey, string>> };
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
export interface Research {
  generated_at: Stamp; ladder: LadderRow[]; verdicts: Verdict[]; robustness: RobustnessCheck[];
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
export interface Filing { time: string; ticker: string; class: Open<EventClass>; summary: string; link: string }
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
