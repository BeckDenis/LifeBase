import { Trans, useTranslation } from 'react-i18next'
import { Link, Navigate, useSearchParams } from 'react-router'
import { ErrorCode } from '@/api/generated'
import { Button } from '@/components/ui/button'
import { FullScreen } from './FullScreen'
import { LanguageSwitcher } from './LanguageSwitcher'
import {
  GOOGLE_SIGN_IN_URL,
  SIGN_IN_ERROR_PARAM,
  useCurrentUserQuery,
} from './session'

function isErrorCode(value: string): value is ErrorCode {
  return (Object.values(ErrorCode) as string[]).includes(value)
}

/** The first screen for visitors: sign in with Google. */
export function WelcomePage() {
  const { t } = useTranslation()
  const [params] = useSearchParams()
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
          <p className="text-muted-foreground">{t('app.tagline')}</p>
        </div>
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
      </div>
    </FullScreen>
  )
}
