import { useTranslation } from 'react-i18next'
import { Navigate, Outlet, useSearchParams } from 'react-router'
import { Button } from '@/components/ui/button'
import { errorMessage } from '@/i18n/errors'
import { ThemeSync } from '@/theme/ThemeSync'
import { FullScreen } from './FullScreen'
import { PendingDeletionPage } from './PendingDeletionPage'
import {
  CurrentUserContext,
  isNotSignedIn,
  SIGN_IN_ERROR_PARAM,
  useCurrentUserQuery,
} from './session'

/**
 * Pages of the portal are for signed-in users who finished the first-visit setup.
 * Visitors go to the welcome screen, new users to onboarding, and a user whose
 * account is scheduled for deletion sees only the page that lets them cancel it.
 */
export function SessionGate() {
  const { t } = useTranslation()
  const { data: user, error, isPending, refetch } = useCurrentUserQuery()
  const [searchParams] = useSearchParams()

  if (isPending) {
    return (
      <FullScreen>
        <p className="text-center text-muted-foreground">
          {t('common.loading')}
        </p>
      </FullScreen>
    )
  }
  if (!user) {
    if (isNotSignedIn(error)) {
      // Keep the reason a failed Google sign-in sent back, so the welcome screen shows it.
      const signInError = searchParams.get(SIGN_IN_ERROR_PARAM)
      const search = signInError
        ? `?${new URLSearchParams({ [SIGN_IN_ERROR_PARAM]: signInError }).toString()}`
        : ''
      return <Navigate to={`/welcome${search}`} replace />
    }
    return (
      <FullScreen>
        <div className="space-y-4 text-center">
          <p role="alert">{errorMessage(t, error)}</p>
          <Button onClick={() => void refetch()}>{t('common.retry')}</Button>
        </div>
      </FullScreen>
    )
  }
  if (user.deletion_scheduled_at) {
    return <PendingDeletionPage scheduledAt={user.deletion_scheduled_at} />
  }
  if (!user.onboarding_completed_at) {
    return <Navigate to="/onboarding" replace />
  }
  return (
    <>
      <ThemeSync theme={user.theme} />
      <CurrentUserContext value={user}>
        <Outlet />
      </CurrentUserContext>
    </>
  )
}
