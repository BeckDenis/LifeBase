import { useTranslation } from 'react-i18next'

type TitleKey =
  'nav.profile' | 'sections.watchlist.title' | 'sections.workouts.title'

/** A page that is built in a later step. */
export function PlaceholderPage({ titleKey }: { titleKey: TitleKey }) {
  const { t } = useTranslation()
  return (
    <div className="space-y-2">
      <h1 className="text-2xl font-semibold">{t(titleKey)}</h1>
      <p className="text-muted-foreground">{t('common.comingSoon')}</p>
    </div>
  )
}
