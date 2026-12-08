// Default font entries (not latin.css): ₹ (U+20B9) lives in the latin-ext subset.
import '@fontsource-variable/inter'
import '@fontsource-variable/jetbrains-mono'
import './styles/index.css'

import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { App } from './app/App'
import { preload } from './data/loaders'

// The shell shows plan status and data freshness on every page: start those requests now.
preload('meta', 'plan')

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
