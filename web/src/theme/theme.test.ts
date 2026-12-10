import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  applyTheme,
  isDark,
  onSystemThemeChange,
  readStoredMode,
  storeMode,
  systemPrefersDark,
  THEME_STORAGE_KEY,
} from './theme'

function fakeMatchMedia(matches: boolean) {
  const query = {
    matches,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }
  vi.stubGlobal(
    'matchMedia',
    vi.fn(() => query),
  )
  return query
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('stored theme mode', () => {
  it('defaults to system and ignores unknown values', () => {
    expect(readStoredMode(localStorage)).toBe('system')
    localStorage.setItem(THEME_STORAGE_KEY, 'purple')
    expect(readStoredMode(localStorage)).toBe('system')
    expect(readStoredMode(undefined)).toBe('system')
  })

  it('remembers the choice', () => {
    storeMode(localStorage, 'dark')
    expect(readStoredMode(localStorage)).toBe('dark')
  })
})

describe('isDark', () => {
  it('follows the system only in system mode', () => {
    expect(isDark('dark', false)).toBe(true)
    expect(isDark('light', true)).toBe(false)
    expect(isDark('system', true)).toBe(true)
    expect(isDark('system', false)).toBe(false)
  })
})

describe('applyTheme', () => {
  it('switches the dark class and the browser color scheme', () => {
    const root = document.createElement('html')
    applyTheme(root, true)
    expect(root).toHaveClass('dark')
    expect(root.style.colorScheme).toBe('dark')
    applyTheme(root, false)
    expect(root).not.toHaveClass('dark')
    expect(root.style.colorScheme).toBe('light')
  })
})

describe('system theme', () => {
  it('reads the system preference', () => {
    fakeMatchMedia(true)
    expect(systemPrefersDark()).toBe(true)
  })

  it('is light when the browser cannot tell', () => {
    vi.stubGlobal('matchMedia', undefined)
    expect(systemPrefersDark()).toBe(false)
    expect(() => onSystemThemeChange(() => {})()).not.toThrow()
  })

  it('reports changes until stopped', () => {
    const query = fakeMatchMedia(false)
    const callback = vi.fn()
    const stop = onSystemThemeChange(callback)
    expect(query.addEventListener).toHaveBeenCalledWith('change', callback)
    stop()
    expect(query.removeEventListener).toHaveBeenCalledWith('change', callback)
  })
})
