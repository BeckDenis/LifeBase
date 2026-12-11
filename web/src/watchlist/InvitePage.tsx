import { useQueryClient } from '@tanstack/react-query'
import { Trans, useTranslation } from 'react-i18next'
import { Link, Navigate, useNavigate, useParams } from 'react-router'
import {
  getGetCurrentUserQueryKey,
  useAcceptInvite,
  usePreviewInvite,
  type InvitePreview,
} from '@/api/generated'
import { FullScreen } from '@/auth/FullScreen'
import { LanguageSwitcher } from '@/auth/LanguageSwitcher'
import {
  GOOGLE_SIGN_IN_URL,
  isNotSignedIn,
  useCurrentUserQuery,
} from '@/auth/session'
import { Button } from '@/components/ui/button'
import { errorMessage } from '@/i18n/errors'
import { UserAvatar } from '@/profile/UserAvatar'
import { useRefreshWatchlists } from './cache'

/**
 * The page an invite link opens (`/invite/<token>`). A visitor signs in first: Google
 * sign-in keeps the token and brings them back here (a new person in the invite
 * registration mode has joined by then and lands on the home page). A signed-in user
 * sees who invites them where, and joins.
 */
export function InvitePage() {
  const { t } = useTranslation()
  const { token = '' } = useParams()
  const { data: user, error, isPending } = useCurrentUserQuery()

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
    return isNotSignedIn(error) ? (
      <SignInFirst token={token} />
    ) : (
      <FullScreen>
        <p role="alert" className="text-center">
          {errorMessage(t, error)}
        </p>
      </FullScreen>
    )
  }
  // Deletion or unfinished onboarding: the portal's gate shows what is due first.
  if (user.deletion_scheduled_at || !user.onboarding_completed_at) {
    return <Navigate to="/" replace />
  }
  return <Preview token={token} />
}

function SignInFirst({ token }: { token: string }) {
  const { t } = useTranslation()
  const signIn = `${GOOGLE_SIGN_IN_URL}?${new URLSearchParams({ invite: token }).toString()}`
  return (
    <FullScreen>
      <div className="space-y-8 text-center">
        <div className="space-y-3">
          <img src="/favicon.svg" alt="" className="mx-auto size-16" />
          <h1 className="text-2xl font-semibold">{t('invite.title')}</h1>
          <p className="text-muted-foreground">{t('invite.signInText')}</p>
        </div>
        <div className="space-y-3">
          <Button asChild size="lg" className="w-full">
            <a href={signIn}>{t('auth.signInWithGoogle')}</a>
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

function Preview({ token }: { token: string }) {
  const { t } = useTranslation()
  const preview = usePreviewInvite(token, { query: { retry: false } })

  if (preview.isPending) {
    return (
      <FullScreen>
        <p className="text-center text-muted-foreground">
          {t('common.loading')}
        </p>
      </FullScreen>
    )
  }
  if (preview.isError) {
    return (
      <FullScreen>
        <div className="space-y-6 text-center">
          <p role="alert">{errorMessage(t, preview.error)}</p>
          <Button asChild variant="outline">
            <Link to="/">{t('invite.home')}</Link>
          </Button>
        </div>
      </FullScreen>
    )
  }
  return <Invitation token={token} invite={preview.data} />
}

function Invitation({
  token,
  invite,
}: {
  token: string
  invite: InvitePreview
}) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const refresh = useRefreshWatchlists()
  const open = () => void navigate(`/watchlist/${invite.watchlist_id}`)
  const accept = useAcceptInvite({
    mutation: {
      onSuccess: async () => {
        // Joining enables the watchlist section in the profile.
        await Promise.all([
          queryClient.invalidateQueries({
            queryKey: getGetCurrentUserQueryKey(),
          }),
          refresh(),
        ])
        open()
      },
    },
  })
  const inviter = invite.inviter

  return (
    <FullScreen>
      <div className="space-y-8 text-center">
        <div className="space-y-4">
          {inviter ? (
            <UserAvatar user={inviter} className="mx-auto size-16 text-xl" />
          ) : null}
          <p className="text-muted-foreground">
            {inviter ? (
              <Trans
                i18nKey="invite.invites"
                values={{
                  name: inviter.display_name,
                  username: inviter.username,
                }}
                components={{ strong: <strong className="text-foreground" /> }}
              />
            ) : (
              t('invite.invitesUnknown')
            )}
          </p>
          <h1 className="text-2xl font-semibold break-words">
            {invite.watchlist_name}
          </h1>
          <p className="text-sm text-muted-foreground">
            {t('watchlist.members', { count: invite.member_count })}
          </p>
        </div>
        {invite.already_member ? (
          <div className="space-y-3">
            <p role="status">{t('invite.alreadyMember')}</p>
            <Button size="lg" className="w-full" onClick={open}>
              {t('invite.open')}
            </Button>
          </div>
        ) : (
          <div className="space-y-3">
            {accept.error ? (
              <p role="alert" className="text-sm text-destructive">
                {errorMessage(t, accept.error)}
              </p>
            ) : null}
            <Button
              size="lg"
              className="w-full"
              disabled={accept.isPending}
              onClick={() => accept.mutate({ token })}
            >
              {t('invite.accept')}
            </Button>
            <Button asChild variant="ghost" className="w-full">
              <Link to="/">{t('invite.notNow')}</Link>
            </Button>
          </div>
        )}
      </div>
    </FullScreen>
  )
}
