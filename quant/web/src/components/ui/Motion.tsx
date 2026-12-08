import { Children, createContext, isValidElement, useContext, type CSSProperties, type ReactNode } from 'react'

// Motion tokens (plan 2.5): 240ms on the standard curve, opacity 0→1 and y 6→0, 30ms stagger
// for the first eight children. Page builders use only Reveal and StaggerGroup.
//
// Implemented as CSS keyframes (see `.qm-reveal` in styles/base.css) rather than a JS animation
// library: the entrance is identical, it costs nothing in the entry bundle, it cannot leave
// content invisible if a script fails, and `prefers-reduced-motion` switches it to opacity only.
const STAGGER = 0.03
const MAX_STAGGERED = 8

/** Base delay (seconds) of the surrounding StaggerGroup, or null outside one. */
const GroupDelay = createContext<number | null>(null)

/** App-level motion provider. A pass-through today; kept so the provider tree has one home for motion policy. */
export function MotionRoot({ children }: { children: ReactNode }) {
  return <>{children}</>
}

export interface RevealProps {
  /** Seconds. */
  delay?: number
  className?: string
  children: ReactNode
  /** Set by StaggerGroup; do not pass by hand. */
  index?: number
}

/** Section entrance: opacity 0→1, y 6→0, 240ms. Inside a StaggerGroup it joins the stagger. */
export function Reveal({ delay = 0, className, children, index }: RevealProps) {
  const groupDelay = useContext(GroupDelay)
  const total = (groupDelay ?? 0) + delay + (groupDelay !== null ? Math.min(index ?? 0, MAX_STAGGERED) * STAGGER : 0)
  const style = total > 0 ? ({ '--reveal-delay': `${Math.round(total * 1000)}ms` } as CSSProperties) : undefined
  return (
    <div className={className ? `qm-reveal ${className}` : 'qm-reveal'} style={style}>
      {children}
    </div>
  )
}

export interface StaggerGroupProps {
  /** Seconds before the first child starts. */
  delay?: number
  className?: string
  /** Class for the wrapper added around children that are not already a Reveal. */
  itemClassName?: string
  children: ReactNode
}

/** Staggers its direct children by 30ms (first eight; the rest arrive together). */
export function StaggerGroup({ delay = 0, className, itemClassName, children }: StaggerGroupProps) {
  let i = 0
  return (
    <GroupDelay.Provider value={delay}>
      <div className={className}>
        {Children.map(children, (child) => {
          if (child === null || child === undefined || typeof child === 'boolean') return child
          const index = i++
          if (isValidElement<RevealProps>(child) && child.type === Reveal) {
            return <Reveal {...child.props} index={index} />
          }
          return (
            <Reveal className={itemClassName ?? 'min-w-0'} index={index}>
              {child}
            </Reveal>
          )
        })}
      </div>
    </GroupDelay.Provider>
  )
}
