import { useEffect } from 'react'
import { useTranslation } from 'react-i18next'
import { useGetCurrentUser } from '../api/generated'

/**
 * After sign-in, switches the interface to the language saved in the profile.
 * Before sign-in the request fails with 401 and the browser's language stays. During
 * onboarding the language chosen on the welcome screen stays until the user saves one.
 */
export function LocaleSync() {
  const { i18n } = useTranslation()
  const { data: user } = useGetCurrentUser({ query: { retry: false } })
  const locale = user?.onboarding_completed_at ? user.locale : undefined

  useEffect(() => {
    if (locale && i18n.language !== locale) {
      void i18n.changeLanguage(locale)
    }
  }, [locale, i18n])

  return null
}
