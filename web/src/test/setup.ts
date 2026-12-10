// Adds DOM matchers such as toBeInTheDocument() to expect().
import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterEach, beforeAll } from 'vitest'
import i18n, { initI18n } from '../i18n'

// Tests run in English unless a test switches the language.
beforeAll(async () => {
  await initI18n(['en'])
})

afterEach(async () => {
  // Unmount rendered components so tests do not affect each other.
  cleanup()
  await i18n.changeLanguage('en')
})
