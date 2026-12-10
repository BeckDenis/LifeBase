import { useEffect } from 'react'
import type { Theme } from '@/api/generated'
import { useTheme } from './useTheme'

/** After sign-in, uses the theme saved in the profile (the same on every device). */
export function ThemeSync({ theme }: { theme: Theme }) {
  const { setMode } = useTheme()
  useEffect(() => {
    setMode(theme)
  }, [theme, setMode])
  return null
}
