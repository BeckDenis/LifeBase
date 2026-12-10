import { Locale } from '../api/generated'

/** Languages the portal supports; the same codes as `users.locale` in the API. */
export const SUPPORTED_LOCALES: readonly Locale[] = Object.values(Locale)

export function isSupportedLocale(value: string): value is Locale {
  return (SUPPORTED_LOCALES as readonly string[]).includes(value)
}

/**
 * The default language when the browser asks for none of ours. Set at build time with
 * VITE_DEFAULT_LOCALE (configuration, not code); English if unset or unsupported.
 */
export function configuredDefaultLocale(value: string | undefined): Locale {
  return value !== undefined && isSupportedLocale(value) ? value : Locale.en
}

/**
 * The language to show before sign-in: the first of the browser's preferred languages
 * that the portal supports ("ru-RU" counts as "ru"), otherwise the default.
 */
export function detectBrowserLocale(
  preferred: readonly string[],
  fallback: Locale,
): Locale {
  for (const tag of preferred) {
    const [base] = tag.toLowerCase().split('-')
    if (isSupportedLocale(base)) {
      return base
    }
  }
  return fallback
}

/** A language's name in that language ("English", the Russian name), for a switcher. */
export function nativeLanguageName(
  t: (key: 'language.native', options: { lng: Locale }) => string,
  locale: Locale,
): string {
  return t('language.native', { lng: locale })
}
