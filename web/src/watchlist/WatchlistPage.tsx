import { ChevronLeft, MoreHorizontal, Users } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate, useParams } from 'react-router'
import {
  useDeleteWatchlist,
  useGetWatchlist,
  useListWatchlists,
  useRemoveWatchlistMember,
  type WatchlistResponse,
} from '@/api/generated'
import { useCurrentUser } from '@/auth/session'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { errorMessage } from '@/i18n/errors'
import { useWatchlistCache } from './cache'
import { EntryList } from './entries/EntryList'
import { ConfirmDialog } from './ConfirmDialog'
import { WATCHLISTS_PAGE } from './limits'
import { LabelsDialog } from './LabelsDialog'
import { MembersDialog } from './MembersDialog'
import { WatchlistNameDialog } from './WatchlistNameDialog'

type OpenDialog =
  'create' | 'rename' | 'delete' | 'leave' | 'people' | 'labels' | null

/** One watchlist: its name, summary, actions and entries. */
export function WatchlistPage() {
  const { t } = useTranslation()
  const { watchlistId = '' } = useParams()
  const query = useGetWatchlist(watchlistId)
  const all = useListWatchlists(WATCHLISTS_PAGE)
  const [dialog, setDialog] = useState<OpenDialog>(null)
  const several = (all.data?.total ?? 0) > 1

  if (query.isPending) {
    return <p className="text-muted-foreground">{t('common.loading')}</p>
  }
  if (query.isError) {
    return (
      <div className="space-y-3">
        <p role="alert" className="text-destructive">
          {errorMessage(t, query.error)}
        </p>
        <Button asChild variant="outline">
          <Link to="/watchlist">{t('watchlist.allWatchlists')}</Link>
        </Button>
      </div>
    )
  }
  const watchlist = query.data
  const counts = watchlist.title_counts
  const isOwner = watchlist.my_role === 'owner'
  const close = (open: boolean) => {
    if (!open) setDialog(null)
  }

  return (
    <div className="space-y-6">
      {several ? (
        <Link
          to="/watchlist"
          className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
        >
          <ChevronLeft className="size-4" />
          {t('watchlist.allWatchlists')}
        </Link>
      ) : null}
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 space-y-1">
          <h1 className="text-2xl font-semibold break-words">
            {watchlist.name}
          </h1>
          <p className="text-sm text-muted-foreground">
            {t('watchlist.summary', { total: counts.total, done: counts.done })}
          </p>
        </div>
        <div className="flex shrink-0 items-center gap-1">
          <Button
            variant="outline"
            size="sm"
            onClick={() => setDialog('people')}
          >
            <Users />
            {t('watchlist.members', { count: watchlist.member_count })}
          </Button>
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button
                variant="ghost"
                size="icon"
                aria-label={t('watchlist.actions')}
              >
                <MoreHorizontal className="size-5" />
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end">
              <DropdownMenuItem onSelect={() => setDialog('labels')}>
                {t('entries.labels.menu')}
              </DropdownMenuItem>
              <DropdownMenuSeparator />
              <DropdownMenuItem onSelect={() => setDialog('create')}>
                {t('watchlist.create')}
              </DropdownMenuItem>
              {isOwner ? (
                <DropdownMenuItem onSelect={() => setDialog('rename')}>
                  {t('watchlist.rename')}
                </DropdownMenuItem>
              ) : null}
              <DropdownMenuSeparator />
              <DropdownMenuItem onSelect={() => setDialog('leave')}>
                {t('watchlist.leave')}
              </DropdownMenuItem>
              {isOwner ? (
                <DropdownMenuItem
                  variant="destructive"
                  onSelect={() => setDialog('delete')}
                >
                  {t('watchlist.delete')}
                </DropdownMenuItem>
              ) : null}
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
      </div>
      <EntryList watchlist={watchlist} />
      <MembersDialog
        open={dialog === 'people'}
        onOpenChange={close}
        watchlist={watchlist}
      />
      <LabelsDialog
        watchlistId={watchlist.id}
        open={dialog === 'labels'}
        onOpenChange={close}
      />
      <WatchlistNameDialog open={dialog === 'create'} onOpenChange={close} />
      <WatchlistNameDialog
        open={dialog === 'rename'}
        onOpenChange={close}
        watchlist={watchlist}
      />
      <DeleteDialog
        open={dialog === 'delete'}
        onOpenChange={close}
        watchlist={watchlist}
      />
      <LeaveDialog
        open={dialog === 'leave'}
        onOpenChange={close}
        watchlist={watchlist}
      />
    </div>
  )
}

interface DialogProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  watchlist: WatchlistResponse
}

/** After deleting or leaving: back to the section, which picks what to show. */
function useGoneHandler(watchlistId: string) {
  const cache = useWatchlistCache()
  const navigate = useNavigate()
  return async () => {
    await cache.forget(watchlistId)
    void navigate('/watchlist', { replace: true })
  }
}

function DeleteDialog({ open, onOpenChange, watchlist }: DialogProps) {
  const { t } = useTranslation()
  const gone = useGoneHandler(watchlist.id)
  const remove = useDeleteWatchlist({ mutation: { onSuccess: gone } })
  return (
    <ConfirmDialog
      open={open}
      onOpenChange={onOpenChange}
      title={t('watchlist.deleteTitle', { name: watchlist.name })}
      text={t('watchlist.deleteText')}
      confirm={t('watchlist.deleteConfirm')}
      pending={remove.isPending}
      error={remove.error}
      onConfirm={() => remove.mutate({ watchlistId: watchlist.id })}
    />
  )
}

function LeaveDialog({ open, onOpenChange, watchlist }: DialogProps) {
  const { t } = useTranslation()
  const user = useCurrentUser()
  const gone = useGoneHandler(watchlist.id)
  const leave = useRemoveWatchlistMember({ mutation: { onSuccess: gone } })
  const text =
    watchlist.my_role !== 'owner'
      ? t('watchlist.leaveMember')
      : watchlist.member_count > 1
        ? t('watchlist.leaveOwner')
        : t('watchlist.leaveLast')
  return (
    <ConfirmDialog
      open={open}
      onOpenChange={onOpenChange}
      title={t('watchlist.leaveTitle', { name: watchlist.name })}
      text={text}
      confirm={t('watchlist.leaveConfirm')}
      pending={leave.isPending}
      error={leave.error}
      onConfirm={() =>
        leave.mutate({ watchlistId: watchlist.id, userId: user.id })
      }
    />
  )
}
