import { describe, expect, it } from 'vitest'
import {
  configuredDefaultLocale,
  detectBrowserLocale,
  isSupportedLocale,
  nativeLanguageName,
  SUPPORTED_LOCALES,
} from './locale'

describe('detectBrowserLocale', () => {
  it('takes the first supported language, ignoring the region', () => {
    expect(detectBrowserLocale(['ru-RU', 'en-US'], 'en')).toBe('ru')
    expect(detectBrowserLocale(['de-DE', 'EN-GB', 'ru'], 'ru')).toBe('en')
  })

  it('falls back to the default when no language is supported', () => {
    expect(detectBrowserLocale(['de', 'fr-FR'], 'ru')).toBe('ru')
    expect(detectBrowserLocale([], 'en')).toBe('en')
  })
})

describe('configuredDefaultLocale', () => {
  it('accepts a supported language and otherwise uses English', () => {
    expect(configuredDefaultLocale('ru')).toBe('ru')
    expect(configuredDefaultLocale('de')).toBe('en')
    expect(configuredDefaultLocale(undefined)).toBe('en')
  })
})

describe('supported languages', () => {
  it('are the profile languages of the API', () => {
    expect(SUPPORTED_LOCALES).toEqual(['en', 'ru'])
    expect(isSupportedLocale('ru')).toBe(true)
    expect(isSupportedLocale('ru-RU')).toBe(false)
  })
})

describe('nativeLanguageName', () => {
  it('names each language in that language', async () => {
    const { default: i18n, resources } = await import('.')
    expect(nativeLanguageName(i18n.t, 'en')).toBe('English')
    expect(nativeLanguageName(i18n.t, 'ru')).toBe(
      resources.ru.translation.language.native,
    )
  })
})
