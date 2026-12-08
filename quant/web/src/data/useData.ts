import { useMemo, useSyncExternalStore } from 'react'
import { ensure, getEntry, getVersion, retry, subscribe } from './loaders'
import type { DataFile, DataFiles } from './types'

export type DataState<T> =
  | { status: 'loading' }
  | { status: 'error'; error: Error; retry: () => void }
  | { status: 'ready'; data: T }

const LOADING = { status: 'loading' } as const

export function useData<K extends DataFile>(name: K): DataState<DataFiles[K]> {
  ensure(name)
  const entry = useSyncExternalStore(subscribe, () => getEntry(name))
  return useMemo<DataState<DataFiles[K]>>(() => {
    if (entry.status === 'ready') return entry
    if (entry.status === 'error') return { status: 'error', error: entry.error, retry: () => retry(name) }
    return LOADING
  }, [entry, name])
}

/** All-or-nothing variant: ready only when every file is ready; the first error wins. */
export function useDataAll<K extends DataFile[]>(...names: K): DataState<{ [P in K[number]]: DataFiles[P] }> {
  names.forEach(ensure)
  const version = useSyncExternalStore(subscribe, getVersion)
  const key = names.join('|')
  return useMemo(() => {
    const list = key.split('|') as DataFile[]
    const out: Partial<Record<DataFile, unknown>> = {}
    let loading = false
    for (const n of list) {
      const e = getEntry(n)
      if (e.status === 'error') {
        return {
          status: 'error' as const,
          error: e.error,
          retry: () => list.filter((m) => getEntry(m).status === 'error').forEach(retry),
        }
      }
      if (e.status === 'loading') loading = true
      else out[n] = e.data
    }
    if (loading) return LOADING
    return { status: 'ready' as const, data: out as { [P in K[number]]: DataFiles[P] } }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, version])
}

/** Helper for optional joins: the data when ready, otherwise undefined. */
export function readyOr<T>(state: DataState<T>): T | undefined {
  return state.status === 'ready' ? state.data : undefined
}
