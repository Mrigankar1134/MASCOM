/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Set to "1" to include the dev-only component kit (#/_kit) in a production build. */
  readonly VITE_KIT?: string
}
interface ImportMeta {
  readonly env: ImportMetaEnv
}
