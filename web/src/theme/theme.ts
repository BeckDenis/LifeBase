/**
 * Light, dark or system theme. Colors come only from theme variables (src/index.css);
 * the "dark" class on <html> switches them. Until the profile stores the choice
 * (stage 4, step 7), it is kept in the browser.
 */
export const THEME_MODES = ['system', 'light', 'dark'] as const
export type ThemeMode = (typeof THEME_MODES)[number]

export const THEME_STORAGE_KEY = 'lifebase-theme'
const DARK_QUERY = '(prefers-color-scheme: dark)'

function isThemeMode(value: string | null): value is ThemeMode {
  return (THEME_MODES as readonly (string | null)[]).includes(value)
}

export function readStoredMode(storage: Storage | undefined): ThemeMode {
  const value = storage?.getItem(THEME_STORAGE_KEY) ?? null
  return isThemeMode(value) ? value : 'system'
}

export function storeMode(storage: Storage | undefined, mode: ThemeMode): void {
  storage?.setItem(THEME_STORAGE_KEY, mode)
}

/** Whether the operating system asks for dark colors (false where unknown). */
export function systemPrefersDark(): boolean {
  return globalThis.matchMedia?.(DARK_QUERY).matches ?? false
}

export function isDark(mode: ThemeMode, prefersDark: boolean): boolean {
  return mode === 'dark' || (mode === 'system' && prefersDark)
}

export function applyTheme(root: HTMLElement, dark: boolean): void {
  root.classList.toggle('dark', dark)
  root.style.colorScheme = dark ? 'dark' : 'light'
}

/** Calls back when the system theme changes; returns a function that stops it. */
export function onSystemThemeChange(callback: () => void): () => void {
  const query = globalThis.matchMedia?.(DARK_QUERY)
  if (!query) {
    return () => {}
  }
  query.addEventListener('change', callback)
  return () => {
    query.removeEventListener('change', callback)
  }
}
