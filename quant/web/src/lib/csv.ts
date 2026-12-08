export interface CsvColumn<T> { header: string; value: (row: T) => string | number | null | undefined }

function cell(v: string | number | null | undefined, sep: string): string {
  if (v === null || v === undefined) return ''
  const s = String(v)
  return s.includes(sep) || s.includes('"') || s.includes('\n') ? `"${s.replace(/"/g, '""')}"` : s
}

export function toCSV<T>(rows: readonly T[], columns: CsvColumn<T>[], sep = ','): string {
  const head = columns.map((c) => cell(c.header, sep)).join(sep)
  const body = rows.map((r) => columns.map((c) => cell(c.value(r), sep)).join(sep))
  return [head, ...body].join('\n')
}

export function downloadText(name: string, text: string, mime = 'text/csv;charset=utf-8'): void {
  const url = URL.createObjectURL(new Blob(['﻿', text], { type: mime }))
  const a = document.createElement('a')
  a.href = url
  a.download = name
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

export async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text)
    return true
  } catch {
    try {
      const ta = document.createElement('textarea')
      ta.value = text
      ta.setAttribute('readonly', '')
      ta.style.position = 'fixed'
      ta.style.opacity = '0'
      document.body.appendChild(ta)
      ta.select()
      const ok = document.execCommand('copy')
      ta.remove()
      return ok
    } catch {
      return false
    }
  }
}
