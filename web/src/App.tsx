import { useTranslation } from 'react-i18next'
import { LocaleSync } from './i18n/LocaleSync'

/** Placeholder page until the layout and sign-in pages exist (steps 4.6-4.10). */
export default function App() {
  const { t } = useTranslation()
  return (
    <main style={{ padding: '2rem' }}>
      <LocaleSync />
      <h1>LifeBase</h1>
      <p>{t('app.tagline')}</p>
    </main>
  )
}
