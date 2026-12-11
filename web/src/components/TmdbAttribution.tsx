import { useTranslation } from 'react-i18next'
import tmdbLogo from '@/assets/tmdb-logo.svg'

/**
 * The attribution the TMDB API terms require: TMDB's logo (less prominent than our own
 * branding) and the notice that the portal is not endorsed by TMDB.
 */
export function TmdbAttribution() {
  const { t } = useTranslation()
  return (
    <div className="space-y-2">
      <a
        href="https://www.themoviedb.org/"
        target="_blank"
        rel="noreferrer"
        className="inline-block"
      >
        <img src={tmdbLogo} alt="TMDB" className="h-3 w-auto" />
      </a>
      <p className="text-sm text-muted-foreground">{t('tmdb.notice')}</p>
    </div>
  )
}
