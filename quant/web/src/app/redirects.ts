// The site had eight pages; it has five. Old links keep working: each old hash lands on the page
// that took its content, with the right tab (or section) open.

/** Old route → where its content lives now ("/#orders" is the orders section of Today). */
export const LEGACY_ROUTES: Record<string, string> = {
  '/plan': '/#orders',
  '/performance': '/evidence/performance',
  '/research': '/evidence/research',
  '/intraday': '/signals/intraday',
  '/news': '/signals/news',
}

/** The new location for an old path, or null when the path was never a page of the old site. */
export function legacyRedirect(pathname: string): string | null {
  const p = `/${pathname.replace(/^\/+|\/+$/g, '')}`.toLowerCase()
  return LEGACY_ROUTES[p] ?? null
}
