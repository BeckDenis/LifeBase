import { useTranslation } from 'react-i18next'
import { Button } from '@/components/ui/button'
import { nativeLanguageName, SUPPORTED_LOCALES } from '@/i18n/locale'

/** Buttons with each language written in that language, e.g. "English". */
export function LanguageSwitcher() {
  const { t, i18n } = useTranslation()
  return (
    <div className="flex justify-center gap-1" aria-label={t('language.label')}>
      {SUPPORTED_LOCALES.map((locale) => (
        <Button
          key={locale}
          size="sm"
          variant={i18n.language === locale ? 'secondary' : 'ghost'}
          aria-pressed={i18n.language === locale}
          onClick={() => void i18n.changeLanguage(locale)}
        >
          {nativeLanguageName(t, locale)}
        </Button>
      ))}
    </div>
  )
}
