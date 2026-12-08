import { Navigate, createHashRouter, type RouteObject } from 'react-router'
import { AppShell } from './AppShell'
import { RouteError } from './ErrorBoundary'
import { RouteFallback } from './RouteFallback'
import { NAV } from './routes'

const pages: RouteObject[] = NAV.map((item) => {
  const lazy = async () => ({ Component: (await item.load()).default })
  return item.path === '/' ? { index: true, lazy } : { path: item.path.slice(1), lazy }
})

// Living reference of every shared component. Development only: it is not in the production
// bundle unless a build opts in with VITE_KIT=1 (for QA screenshots from `vite preview`).
const dev: RouteObject[] = import.meta.env.DEV || import.meta.env.VITE_KIT === '1'
  ? [{ path: '_kit', lazy: async () => ({ Component: (await import('@/pages/overview/Kit')).default }) }]
  : []

export const router = createHashRouter([
  {
    path: '/',
    element: <AppShell />,
    children: [
      {
        errorElement: <RouteError />,
        hydrateFallbackElement: <RouteFallback />,
        children: [...pages, ...dev, { path: '*', element: <Navigate to="/" replace /> }],
      },
    ],
  },
])
