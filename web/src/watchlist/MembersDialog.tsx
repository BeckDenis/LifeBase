import { MoreHorizontal } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import {
  useCreateWatchlistInvite,
  useListWatchlistInvites,
  useListWatchlistMembers,
  useRemoveWatchlistMember,
  useRevokeWatchlistInvite,
  useTransferWatchlistOwnership,
  type MemberResponse,
  type WatchlistResponse,
} from '@/api/generated'
import { formatLongDate, useCurrentUser } from '@/auth/session'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { errorMessage } from '@/i18n/errors'
import { UserAvatar } from '@/profile/UserAvatar'
import { useRefreshWatchlists } from './cache'
import { ConfirmDialog } from './ConfirmDialog'
import { InviteLink } from './InviteLink'

/** A watchlist has at most 50 members and 20 open invites: one page shows them all. */
const ALL = { limit: 100 } as const

interface Props {
  open: boolean
  onOpenChange: (open: boolean) => void
  watchlist: WatchlistResponse
}

/** The watchlist's people; the owner also invites, removes and hands over ownership. */
export function MembersDialog({ open, onOpenChange, watchlist }: Props) {
  const { t } = useTranslation()
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        aria-describedby={undefined}
        className="max-h-[90svh] overflow-y-auto"
      >
        <DialogHeader>
          <DialogTitle>{t('watchlist.people')}</DialogTitle>
        </DialogHeader>
        {open ? <MembersBody watchlist={watchlist} /> : null}
      </DialogContent>
    </Dialog>
  )
}

function MembersBody({ watchlist }: { watchlist: WatchlistResponse }) {
  const { t } = useTranslation()
  const members = useListWatchlistMembers(watchlist.id, ALL)
  const isOwner = watchlist.my_role === 'owner'
  return (
    <div className="space-y-6">
      {members.isError ? (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(t, members.error)}
        </p>
      ) : null}
      {members.isPending ? (
        <p className="text-sm text-muted-foreground">{t('common.loading')}</p>
      ) : (
        <ul className="space-y-3">
          {members.data?.items.map((member) => (
            <li key={member.user_id}>
              <MemberRow
                member={member}
                watchlist={watchlist}
                manage={isOwner}
              />
            </li>
          ))}
        </ul>
      )}
      {isOwner ? <Invites watchlistId={watchlist.id} /> : null}
    </div>
  )
}

function MemberRow({
  member,
  watchlist,
  manage,
}: {
  member: MemberResponse
  watchlist: WatchlistResponse
  manage: boolean
}) {
  const { t } = useTranslation()
  const me = useCurrentUser()
  const refresh = useRefreshWatchlists()
  const [confirm, setConfirm] = useState<'remove' | 'transfer' | null>(null)
  const done = async () => {
    await refresh()
    setConfirm(null)
  }
  const remove = useRemoveWatchlistMember({ mutation: { onSuccess: done } })
  const transfer = useTransferWatchlistOwnership({
    mutation: { onSuccess: done },
  })
  const isMe = member.user_id === me.id
  const name = member.display_name
  const close = (open: boolean) => {
    if (!open) setConfirm(null)
  }

  return (
    <div className="flex items-center gap-3">
      <UserAvatar user={member} />
      <div className="min-w-0 flex-1">
        <p className="truncate font-medium">
          {name}
          {isMe ? (
            <span className="font-normal text-muted-foreground">
              {' '}
              ({t('watchlist.you')})
            </span>
          ) : null}
        </p>
        <p className="truncate text-sm text-muted-foreground">
          @{member.username}
        </p>
      </div>
      {member.role === 'owner' ? (
        <Badge variant="secondary">{t('watchlist.owner')}</Badge>
      ) : null}
      {manage && !isMe ? (
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button
              variant="ghost"
              size="icon"
              aria-label={t('watchlist.memberActions', { name })}
            >
              <MoreHorizontal />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuItem onSelect={() => setConfirm('transfer')}>
              {t('watchlist.makeOwner')}
            </DropdownMenuItem>
            <DropdownMenuItem
              variant="destructive"
              onSelect={() => setConfirm('remove')}
            >
              {t('watchlist.remove')}
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      ) : null}
      <ConfirmDialog
        open={confirm === 'remove'}
        onOpenChange={close}
        title={t('watchlist.removeTitle', { name })}
        text={t('watchlist.removeText')}
        confirm={t('watchlist.removeConfirm')}
        pending={remove.isPending}
        error={remove.error}
        onConfirm={() =>
          remove.mutate({ watchlistId: watchlist.id, userId: member.user_id })
        }
      />
      <ConfirmDialog
        open={confirm === 'transfer'}
        onOpenChange={close}
        title={t('watchlist.transferTitle', { name })}
        text={t('watchlist.transferText')}
        confirm={t('watchlist.transferConfirm')}
        pending={transfer.isPending}
        error={transfer.error}
        onConfirm={() =>
          transfer.mutate({
            watchlistId: watchlist.id,
            data: { user_id: member.user_id },
          })
        }
      />
    </div>
  )
}

function Invites({ watchlistId }: { watchlistId: string }) {
  const { t, i18n } = useTranslation()
  const refresh = useRefreshWatchlists()
  const invites = useListWatchlistInvites(watchlistId, ALL)
  const create = useCreateWatchlistInvite({
    mutation: { onSuccess: () => void refresh() },
  })
  const revoke = useRevokeWatchlistInvite({
    mutation: {
      onSuccess: (_, { inviteId }) => {
        // The link shown above stops working: hide it.
        if (inviteId === create.data?.id) create.reset()
        void refresh()
      },
    },
  })
  const date = (iso: string) => formatLongDate(i18n.language, iso)
  const open = invites.data?.items ?? []

  return (
    <section className="space-y-3 border-t pt-4">
      <h3 className="font-medium">{t('watchlist.inviteTitle')}</h3>
      <p className="text-sm text-muted-foreground">
        {t('watchlist.inviteText')}
      </p>
      {create.data ? (
        <InviteLink invite={create.data} />
      ) : (
        <Button
          disabled={create.isPending}
          onClick={() => create.mutate({ watchlistId })}
        >
          {t('watchlist.createInvite')}
        </Button>
      )}
      {create.error || revoke.error ? (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(t, create.error ?? revoke.error)}
        </p>
      ) : null}
      {open.length > 0 ? (
        <div className="space-y-2">
          <p className="text-sm font-medium">
            {t('watchlist.openInvites', { count: open.length })}
          </p>
          <p className="text-xs text-muted-foreground">
            {t('watchlist.openInvitesHint')}
          </p>
          <ul className="space-y-2">
            {open.map((invite) => (
              <li
                key={invite.id}
                className="flex items-center justify-between gap-2 text-sm"
              >
                <span className="text-muted-foreground">
                  {t('watchlist.inviteExpires', {
                    created: date(invite.created_at),
                    expires: date(invite.expires_at),
                  })}
                </span>
                <Button
                  variant="ghost"
                  size="sm"
                  disabled={revoke.isPending}
                  onClick={() =>
                    revoke.mutate({ watchlistId, inviteId: invite.id })
                  }
                >
                  {t('watchlist.revoke')}
                </Button>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </section>
  )
}
