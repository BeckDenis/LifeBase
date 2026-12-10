import {
  useCallback,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react'
import {
  applyTheme,
  isDark,
  onSystemThemeChange,
  readStoredMode,
  storeMode,
  systemPrefersDark,
  type ThemeMode,
} from './theme'
import { ThemeContext } from './context'

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [mode, setModeState] = useState<ThemeMode>(() =>
    readStoredMode(globalThis.localStorage),
  )

  useEffect(() => {
    const update = () => {
      applyTheme(document.documentElement, isDark(mode, systemPrefersDark()))
    }
    update()
    return mode === 'system' ? onSystemThemeChange(update) : undefined
  }, [mode])

  const setMode = useCallback((next: ThemeMode) => {
    storeMode(globalThis.localStorage, next)
    setModeState(next)
  }, [])

  const value = useMemo(() => ({ mode, setMode }), [mode, setMode])
  return <ThemeContext value={value}>{children}</ThemeContext>
}
