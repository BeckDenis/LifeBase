import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, Navigate } from 'react-router'
import { useListWatchlists, type WatchlistResponse } from '@/api/generated'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { errorMessage } from '@/i18n/errors'
import { WATCHLISTS_PAGE } from './limits'
import { WatchlistNameDialog } from './WatchlistNameDialog'

/**
 * The watchlist section's entry: with one watchlist it opens at once, with several the
 * user picks one, with none they create one or wait for an invite.
 */
export function WatchlistsPage() {
  const { t } = useTranslation()
  const query = useListWatchlists(WATCHLISTS_PAGE)
  const [creating, setCreating] = useState(false)

  if (query.isPending) {
    return <p className="text-muted-foreground">{t('common.loading')}</p>
  }
  if (query.isError) {
    return (
      <div className="space-y-3">
        <p role="alert" className="text-destructive">
          {errorMessage(t, query.error)}
        </p>
        <Button variant="outline" onClick={() => void query.refetch()}>
          {t('common.retry')}
        </Button>
      </div>
    )
  }
  const watchlists = query.data.items
  if (watchlists.length === 1) {
    return <Navigate to={`/watchlist/${watchlists[0].id}`} replace />
  }

  const createButton = (
    <Button onClick={() => setCreating(true)}>{t('watchlist.create')}</Button>
  )
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold">
          {t('sections.watchlist.title')}
        </h1>
        {watchlists.length > 0 ? createButton : null}
      </div>
      {watchlists.length === 0 ? (
        <Card>
          <CardHeader>
            <CardTitle>
              <h2>{t('watchlist.emptyTitle')}</h2>
            </CardTitle>
            <CardDescription>{t('watchlist.emptyText')}</CardDescription>
            <div className="pt-2">{createButton}</div>
          </CardHeader>
        </Card>
      ) : (
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {watchlists.map((watchlist) => (
            <li key={watchlist.id}>
              <WatchlistCard watchlist={watchlist} />
            </li>
          ))}
        </ul>
      )}
      <WatchlistNameDialog open={creating} onOpenChange={setCreating} />
    </div>
  )
}

function WatchlistCard({ watchlist }: { watchlist: WatchlistResponse }) {
  const { t } = useTranslation()
  return (
    <Link
      to={`/watchlist/${watchlist.id}`}
      className="block h-full rounded-xl focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
    >
      <Card className="h-full transition-colors hover:bg-accent/40">
        <CardHeader>
          <CardTitle className="flex items-start justify-between gap-2">
            <span className="break-words">{watchlist.name}</span>
            {watchlist.my_role === 'owner' ? (
              <Badge variant="secondary">{t('watchlist.owner')}</Badge>
            ) : null}
          </CardTitle>
          <CardDescription>
            {t('watchlist.entries', { count: watchlist.title_counts.total })}
            {' · '}
            {t('watchlist.members', { count: watchlist.member_count })}
          </CardDescription>
        </CardHeader>
      </Card>
    </Link>
  )
}
