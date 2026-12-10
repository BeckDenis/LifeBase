// Adds DOM matchers such as toBeInTheDocument() to expect().
import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterEach, beforeAll } from 'vitest'
import i18n, { initI18n } from '../i18n'

// jsdom lacks a few browser APIs that UI components (Radix menus) use.
Object.assign(Element.prototype, {
  hasPointerCapture: () => false,
  releasePointerCapture: () => {},
  scrollIntoView: () => {},
})
globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
}

// Tests run in English unless a test switches the language.
beforeAll(async () => {
  await initI18n(['en'])
})

afterEach(async () => {
  // Unmount rendered components so tests do not affect each other.
  cleanup()
  localStorage.clear()
  document.documentElement.className = ''
  await i18n.changeLanguage('en')
})
