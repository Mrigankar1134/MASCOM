import { Outlet } from 'react-router'
import { Footer } from './Footer'
import { MobileNav } from './MobileNav'
import { Sidebar } from './Sidebar'
import { TopBar } from './TopBar'

/** Frame for every page: skip link, sidebar (desktop), top bar, content, footer, bottom tabs (mobile). */
export function AppShell() {
  return (
    <div className="min-h-dvh lg:pl-[232px]">
      <a
        href="#content"
        onClick={(e) => {
          // Hash routes own the URL fragment, so move focus by hand instead of navigating.
          e.preventDefault()
          document.getElementById('content')?.focus()
        }}
        className="pop sr-only z-50 px-3 py-2 text-[13px] font-medium text-fg-1 focus:not-sr-only focus:fixed focus:left-3 focus:top-3"
      >
        Skip to content
      </a>
      <Sidebar />
      <TopBar />
      <main
        id="content"
        tabIndex={-1}
        className="mx-auto w-full max-w-[1320px] px-4 pb-[calc(88px+env(safe-area-inset-bottom,0px))] pt-5 lg:px-8 lg:pb-10 lg:pt-8"
      >
        <Outlet />
        <Footer />
      </main>
      <MobileNav />
    </div>
  )
}
