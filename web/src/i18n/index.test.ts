import { describe, expect, it } from 'vitest'
import i18n, { defaultLocale, initI18n } from '.'

describe('initI18n', () => {
  it('starts in the browser language and keeps <html lang> in step', async () => {
    await initI18n(['ru-RU'])
    expect(i18n.language).toBe('ru')
    expect(document.documentElement.lang).toBe('ru')

    await i18n.changeLanguage('en')
    expect(document.documentElement.lang).toBe('en')
  })

  it('uses the configured default for unsupported browser languages', async () => {
    await initI18n(['de-DE'])
    expect(i18n.language).toBe(defaultLocale)
  })
})
