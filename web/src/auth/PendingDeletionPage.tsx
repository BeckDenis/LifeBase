import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router'
import { useCancelAccountDeletion, useSignOut } from '@/api/generated'
import { Button } from '@/components/ui/button'
import { errorMessage } from '@/i18n/errors'
import { FullScreen } from './FullScreen'
import { useStoreProfile } from './session'

/** The only page for an account scheduled for deletion: cancel it or sign out. */
export function PendingDeletionPage({ scheduledAt }: { scheduledAt: string }) {
  const { t, i18n } = useTranslation()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const store = useStoreProfile()
  const [error, setError] = useState<unknown>(null)
  const cancel = useCancelAccountDeletion({
    mutation: { onSuccess: store, onError: setError },
  })
  const signOut = useSignOut({
    mutation: {
      onSettled: () => {
        queryClient.clear()
        void navigate('/welcome', { replace: true })
      },
    },
  })
  const date = new Intl.DateTimeFormat(i18n.language, {
    dateStyle: 'long',
  }).format(new Date(scheduledAt))

  return (
    <FullScreen>
      <div className="space-y-4">
        <h1 className="text-2xl font-semibold">{t('deletion.pendingTitle')}</h1>
        <p className="text-muted-foreground">
          {t('deletion.pendingText', { date })}
        </p>
        {error ? <p role="alert">{errorMessage(t, error)}</p> : null}
        <div className="flex flex-col gap-2 sm:flex-row">
          <Button disabled={cancel.isPending} onClick={() => cancel.mutate()}>
            {t('deletion.cancel')}
          </Button>
          <Button
            variant="outline"
            disabled={signOut.isPending}
            onClick={() => signOut.mutate({ data: null })}
          >
            {t('auth.signOut')}
          </Button>
        </div>
      </div>
    </FullScreen>
  )
}
