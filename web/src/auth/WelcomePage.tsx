import { Clapperboard, Dumbbell } from 'lucide-react'
import { Trans, useTranslation } from 'react-i18next'
import { Link, Navigate, useLocation, useSearchParams } from 'react-router'
import { ErrorCode } from '@/api/generated'
import { Button } from '@/components/ui/button'
import { FullScreen } from './FullScreen'
import { LanguageSwitcher } from './LanguageSwitcher'
import {
  formatLongDate,
  GOOGLE_SIGN_IN_URL,
  SIGN_IN_ERROR_PARAM,
  useCurrentUserQuery,
  type WelcomeState,
} from './session'

function isErrorCode(value: string): value is ErrorCode {
  return (Object.values(ErrorCode) as string[]).includes(value)
}

/**
 * The first screen for visitors and the portal's public homepage: what it is, Google
 * sign-in and the privacy policy (Google's brand check looks for both).
 */
export function WelcomePage() {
  const { t, i18n } = useTranslation()
  const [params] = useSearchParams()
  // oxlint-disable-next-line typescript/no-unsafe-type-assertion -- router state is set only by useLeavePortal
  const state = useLocation().state as WelcomeState | null
  const { data: user } = useCurrentUserQuery()
  if (user) {
    return <Navigate to="/" replace />
  }
  // After a failed sign-in Google's callback sends the browser back with a code.
  const code = params.get(SIGN_IN_ERROR_PARAM)
  const problem =
    code === null
      ? null
      : t(`errors.${isErrorCode(code) ? code : 'sign_in_failed'}`)

  return (
    <FullScreen>
      <div className="space-y-8 text-center">
        <div className="space-y-3">
          <img src="/favicon.svg" alt="" className="mx-auto size-16" />
          <h1 className="text-3xl font-semibold">LifeBase</h1>
          <p className="text-muted-foreground">{t('welcome.about')}</p>
        </div>
        <ul className="space-y-2 text-left text-sm">
          <li className="flex gap-3 rounded-lg border px-4 py-3">
            <Clapperboard className="mt-0.5 size-4 shrink-0 text-muted-foreground" />
            {t('welcome.watchlists')}
          </li>
          <li className="flex gap-3 rounded-lg border px-4 py-3">
            <Dumbbell className="mt-0.5 size-4 shrink-0 text-muted-foreground" />
            {t('welcome.workouts')}
          </li>
        </ul>
        {state?.deletionScheduledAt ? (
          <p role="status" className="rounded-lg border px-4 py-3 text-sm">
            {t('deletion.scheduled', {
              date: formatLongDate(i18n.language, state.deletionScheduledAt),
            })}
          </p>
        ) : null}
        {problem ? (
          <p
            role="alert"
            className="rounded-lg border border-destructive/40 px-4 py-3 text-sm"
          >
            {problem}
          </p>
        ) : null}
        <div className="space-y-3">
          <Button asChild size="lg" className="w-full">
            <a href={GOOGLE_SIGN_IN_URL}>{t('auth.signInWithGoogle')}</a>
          </Button>
          <p className="text-xs text-muted-foreground">
            <Trans
              i18nKey="auth.consent"
              components={{
                policy: (
                  <Link
                    to="/privacy"
                    className="underline underline-offset-2"
                  />
                ),
              }}
            />
          </p>
        </div>
        <LanguageSwitcher />
        <p className="text-sm">
          <Link to="/privacy" className="underline underline-offset-2">
            {t('welcome.privacy')}
          </Link>
        </p>
      </div>
    </FullScreen>
  )
}
