import { describe, expect, it } from 'vitest'
import { LEGACY_ROUTES, legacyRedirect } from './redirects'
import { NAV, navItemFor, tabFor, tabPath } from './routes'

describe('legacyRedirect', () => {
  it('sends each old page to the page and tab that took its content', () => {
    expect(legacyRedirect('/plan')).toBe('/#orders')
    expect(legacyRedirect('/performance')).toBe('/evidence/performance')
    expect(legacyRedirect('/research')).toBe('/evidence/research')
    expect(legacyRedirect('/intraday')).toBe('/signals/intraday')
    expect(legacyRedirect('/news')).toBe('/signals/news')
  })

  it('tolerates a trailing slash, a missing leading slash and capitals', () => {
    expect(legacyRedirect('/news/')).toBe('/signals/news')
    expect(legacyRedirect('research')).toBe('/evidence/research')
    expect(legacyRedirect('/Plan')).toBe('/#orders')
  })

  it('leaves current and unknown paths alone', () => {
    for (const p of ['/', '/universe', '/evidence', '/signals/news', '/system', '/no-such-page']) expect(legacyRedirect(p)).toBeNull()
  })

  it('points only at pages and tabs that exist', () => {
    for (const target of Object.values(LEGACY_ROUTES)) {
      const path = target.split('#')[0]
      const item = navItemFor(path)
      expect(item, target).toBeDefined()
      const tab = path.split('/')[2]
      if (tab) expect(item!.tabs?.map((t) => t.id), target).toContain(tab)
    }
  })
})

describe('navigation', () => {
  it('has five destinations', () => {
    expect(NAV.map((n) => n.path)).toEqual(['/', '/universe', '/evidence', '/signals', '/system'])
  })

  it('finds the page for a path, tabs included', () => {
    expect(navItemFor('/')?.label).toBe('Today')
    expect(navItemFor('/evidence/research')?.label).toBe('Evidence')
    expect(navItemFor('/signals/news/')?.label).toBe('Live signals')
    expect(navItemFor('/nope')).toBeUndefined()
  })

  it('opens the first tab unless the path names another', () => {
    const evidence = navItemFor('/evidence')!
    expect(tabFor(evidence, '/evidence')?.id).toBe('performance')
    expect(tabFor(evidence, '/evidence/research')?.id).toBe('research')
    expect(tabFor(evidence, '/evidence/unknown')?.id).toBe('performance')
    expect(tabPath(evidence, 'research')).toBe('/evidence/research')
    expect(tabFor(navItemFor('/system')!, '/system')).toBeUndefined()
  })
})
