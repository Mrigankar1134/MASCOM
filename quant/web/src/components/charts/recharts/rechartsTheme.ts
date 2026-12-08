// Shared axis / grid / margin props so every Recharts chart reads as one system:
// hairline solid grid on y only, recessive axes, 12px mono ticks in fg-3, no animation.

export const AXIS_TICK = { fill: 'var(--fg-3)', fontSize: 12 } as const

export const GRID_PROPS = {
  vertical: false,
  stroke: 'var(--chart-grid)',
  strokeWidth: 1,
  strokeDasharray: undefined,
} as const

export const X_AXIS_PROPS = {
  axisLine: { stroke: 'var(--chart-axis)', strokeWidth: 1 },
  tickLine: false,
  tick: AXIS_TICK,
  tickMargin: 8,
  height: 28,
} as const

export const Y_AXIS_PROPS = {
  axisLine: false,
  tickLine: false,
  tick: AXIS_TICK,
  tickMargin: 8,
  width: 'auto',
} as const

export const CURSOR_LINE = { stroke: 'var(--chart-cursor)', strokeWidth: 1 } as const
export const CURSOR_BAND = { fill: 'var(--neutral-soft)' } as const

export const END_LABEL_MIN_MARGIN = 132

export function chartMargin(right: number = 12) {
  return { top: 8, right, bottom: 0, left: 0 }
}

/** No animation anywhere: charts never animate lines or bars. */
export const STATIC = { isAnimationActive: false } as const

/** Reference-line labels carry a surface halo so they stay legible where data crosses them. */
export const REF_LABEL = {
  fill: 'var(--fg-3)', fontSize: 11.5, stroke: 'var(--surface-1)', strokeWidth: 4, paintOrder: 'stroke', strokeLinejoin: 'round',
} as const
