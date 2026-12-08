import { RouterProvider } from 'react-router'
import { MotionRoot } from '@/components/ui/Motion'
import { TooltipProvider } from '@/components/ui/Tooltip'
import { router } from './router'
import { ThemeProvider } from './ThemeProvider'

export function App() {
  return (
    <ThemeProvider>
      <MotionRoot>
        <TooltipProvider>
          <RouterProvider router={router} />
        </TooltipProvider>
      </MotionRoot>
    </ThemeProvider>
  )
}
