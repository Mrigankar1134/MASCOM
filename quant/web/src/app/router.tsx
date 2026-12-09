import { Navigate, createHashRouter, type RouteObject } from 'react-router'
import { AppShell } from './AppShell'
import { RouteError } from './ErrorBoundary'
import { LEGACY_ROUTES } from './redirects'
import { RouteFallback } from './RouteFallback'
import { NAV } from './routes'

const pages: RouteObject[] = NAV.map((item) => {
  const lazy = async () => ({ Component: (await item.load()).default })
  if (item.path === '/') return { index: true, lazy }
  // A tabbed page owns one optional segment: /evidence and /evidence/research are the same route.
  return { path: `${item.path.slice(1)}${item.tabs ? '/:tab?' : ''}`, lazy }
})

// Hashes of the eight-page site (#/plan, #/news, …) land on the page and tab that took their content.
const legacy: RouteObject[] = Object.entries(LEGACY_ROUTES).map(([from, to]) => ({
  path: from.slice(1),
  element: <Navigate to={to} replace />,
}))

// Living reference of every shared component. Development only: it is not in the production
// bundle unless a build opts in with VITE_KIT=1 (for QA screenshots from `vite preview`).
const dev: RouteObject[] = import.meta.env.DEV || import.meta.env.VITE_KIT === '1'
  ? [{ path: '_kit', lazy: async () => ({ Component: (await import('@/pages/kit/Kit')).default }) }]
  : []

export const router = createHashRouter([
  {
    path: '/',
    element: <AppShell />,
    children: [
      {
        errorElement: <RouteError />,
        hydrateFallbackElement: <RouteFallback />,
        children: [...pages, ...legacy, ...dev, { path: '*', element: <Navigate to="/" replace /> }],
      },
    ],
  },
])
