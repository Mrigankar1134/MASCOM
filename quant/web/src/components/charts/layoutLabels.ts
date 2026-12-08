// Vertical de-collision for end labels: labels keep their order, never sit closer than
// `gap`, stay inside [min, max], and each overlapping cluster is centred on its members'
// true positions (so leader lines stay short). Pure; shared by MiniLine and TimeSeriesChart.

export interface LabelIn { key: string; y: number }
export interface LabelOut { key: string; y: number; labelY: number }

export function layoutLabels(items: LabelIn[], gap: number, min: number, max: number): LabelOut[] {
  const sorted = [...items].filter((d) => Number.isFinite(d.y)).sort((a, b) => a.y - b.y)
  if (sorted.length === 0) return []
  // Each cluster: member indices [start, end], and the y of its first label.
  type Cluster = { start: number; end: number; top: number }
  const clusters: Cluster[] = []
  const place = (c: Cluster) => {
    const n = c.end - c.start + 1
    let mean = 0
    for (let i = c.start; i <= c.end; i++) mean += sorted[i].y
    mean /= n
    const span = (n - 1) * gap
    c.top = Math.max(min, Math.min(max - span, mean - span / 2))
  }
  for (let i = 0; i < sorted.length; i++) {
    const c: Cluster = { start: i, end: i, top: 0 }
    place(c)
    clusters.push(c)
    // Merge backwards while the new cluster collides with the previous one.
    while (clusters.length > 1) {
      const b = clusters[clusters.length - 1]
      const a = clusters[clusters.length - 2]
      const aBottom = a.top + (a.end - a.start) * gap
      if (b.top - aBottom >= gap) break
      a.end = b.end
      clusters.pop()
      place(a)
    }
  }
  const out: LabelOut[] = []
  for (const c of clusters) {
    for (let i = c.start; i <= c.end; i++) {
      out.push({ key: sorted[i].key, y: sorted[i].y, labelY: c.top + (i - c.start) * gap })
    }
  }
  return out
}

let ctx: CanvasRenderingContext2D | null | undefined

/** Text width in px for the UI font (canvas measure; falls back to an estimate). */
export function measureText(text: string, font = '500 12px "Inter Variable", system-ui, sans-serif'): number {
  if (typeof document === 'undefined') return text.length * 6.4
  if (ctx === undefined) ctx = document.createElement('canvas').getContext('2d')
  if (!ctx) return text.length * 6.4
  ctx.font = font
  return ctx.measureText(text).width
}
