import { ArrowLeft } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { formatLongDate } from '@/auth/session'
import { TmdbAttribution } from '@/components/TmdbAttribution'
import { Button } from '@/components/ui/button'

const SECTIONS = [
  'operator',
  'collected',
  'purposes',
  'visible',
  'sharing',
  'storage',
  'cookies',
  'retention',
  'deletion',
  'rights',
  'children',
  'changes',
] as const

/** When the policy text last changed; update it with every change of the text. */
export const POLICY_UPDATED = '2026-12-12'

/** The privacy policy, public. The operator's email comes from the build. */
export function PrivacyPage() {
  const { t, i18n } = useTranslation()
  const contact = import.meta.env.VITE_PRIVACY_CONTACT_EMAIL
  return (
    <div className="min-h-svh bg-background text-foreground">
      <article className="mx-auto max-w-2xl space-y-6 px-4 py-8 break-words hyphens-auto">
        <Button asChild variant="ghost" size="sm">
          <Link to="/">
            <ArrowLeft />
            {t('common.back')}
          </Link>
        </Button>
        <h1 className="text-2xl font-semibold sm:text-3xl">
          {t('privacy.title')}
        </h1>
        <p className="text-sm text-muted-foreground">
          {t('privacy.updated', {
            date: formatLongDate(i18n.language, `${POLICY_UPDATED}T12:00:00`),
          })}
        </p>
        <p className="leading-relaxed">{t('privacy.intro')}</p>
        {SECTIONS.map((section) => (
          <section key={section} className="space-y-2">
            <h2 className="text-lg font-semibold">
              {t(`privacy.${section}.title`)}
            </h2>
            {/* A blank line in the translation starts a new paragraph. */}
            {t(`privacy.${section}.text`)
              .split('\n\n')
              .map((paragraph) => (
                <p key={paragraph} className="leading-relaxed">
                  {paragraph}
                </p>
              ))}
          </section>
        ))}
        <section className="space-y-2">
          <h2 className="text-lg font-semibold">{t('tmdb.title')}</h2>
          <TmdbAttribution />
        </section>
        <section className="space-y-2">
          <h2 className="text-lg font-semibold">
            {t('privacy.contact.title')}
          </h2>
          <p>
            {contact ? (
              <>
                {t('privacy.contact.text')}{' '}
                <a href={`mailto:${contact}`} className="underline">
                  {contact}
                </a>
              </>
            ) : (
              t('privacy.contact.notSet')
            )}
          </p>
        </section>
      </article>
    </div>
  )
}
