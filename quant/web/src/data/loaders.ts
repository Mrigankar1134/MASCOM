// Module-level cache for the seven static JSON files. `cache: 'no-cache'` revalidates,
// so the evening refresh shows up without a rebuild.
import { normalize } from './normalize'
import type { DataFile, DataFiles } from './types'

export type Entry<T> =
  | { status: 'loading' }
  | { status: 'error'; error: Error }
  | { status: 'ready'; data: T }

const LOADING = { status: 'loading' } as const
const cache = new Map<DataFile, Entry<unknown>>()
const inflight = new Map<DataFile, Promise<void>>()
const listeners = new Set<() => void>()
let version = 0

function emit() {
  version += 1
  for (const l of listeners) l()
}

export function dataUrl(name: DataFile): string {
  return `${import.meta.env.BASE_URL}data/${name}.json`
}

export async function fetchData<K extends DataFile>(name: K): Promise<DataFiles[K]> {
  const res = await fetch(dataUrl(name), { cache: 'no-cache' })
  if (!res.ok) throw new Error(`${name}.json: HTTP ${res.status}`)
  let raw: unknown
  try {
    raw = await res.json()
  } catch {
    throw new Error(`${name}.json is not valid JSON`)
  }
  return normalize(name, raw)
}

/** Starts the request once; safe to call during render (it never notifies synchronously). */
export function ensure(name: DataFile): void {
  if (cache.has(name) || inflight.has(name)) return
  const p = fetchData(name)
    .then((data) => {
      cache.set(name, { status: 'ready', data })
    })
    .catch((e: unknown) => {
      cache.set(name, { status: 'error', error: e instanceof Error ? e : new Error(String(e)) })
    })
    .finally(() => {
      inflight.delete(name)
      emit()
    })
  inflight.set(name, p)
}

export function getEntry<K extends DataFile>(name: K): Entry<DataFiles[K]> {
  return (cache.get(name) as Entry<DataFiles[K]> | undefined) ?? LOADING
}

export function retry(name: DataFile): void {
  cache.delete(name)
  ensure(name)
  emit()
}

export function subscribe(listener: () => void): () => void {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

export function getVersion(): number {
  return version
}

/** Warm the cache for files the shell needs on every page. */
export function preload(...names: DataFile[]): void {
  names.forEach(ensure)
}

/**
 * Re-reads a file that is already on screen, quietly: the page keeps showing what it has until the
 * new copy arrives, and a failed re-read changes nothing. Used after a tradebook import, when the
 * server rewrites the daily files within minutes.
 */
export async function refresh(name: DataFile): Promise<boolean> {
  try {
    const data = await fetchData(name)
    cache.set(name, { status: 'ready', data })
    emit()
    return true
  } catch {
    return false
  }
}
