import { Plus } from 'lucide-react'
import { useCallback, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useSearchParams } from 'react-router'
import {
  useListWatchlistMembers,
  type TitleResponse,
  type WatchlistResponse,
} from '@/api/generated'
import { Button } from '@/components/ui/button'
import { errorMessage } from '@/i18n/errors'
import { EntryCard } from './EntryCard'
import { EntryFiltersBar } from './EntryFiltersBar'
import { AddEntryDialog } from './AddEntryDialog'
import { EntrySheet } from './EntrySheet'
import {
  listParams,
  readFilters,
  writeFilters,
  type EntryFilters,
} from './filters'
import { useEntries } from './useEntries'

/** Cards show each member's rating in watchlists of up to this many people. */
export const MAX_MEMBERS_ON_CARD = 4

/** A watchlist's entries with filters; the filters live in the address. */
export function EntryList({ watchlist }: { watchlist: WatchlistResponse }) {
  const { t } = useTranslation()
  const [params, setParams] = useSearchParams()
  const filters = readFilters(params)
  const onChange = useCallback(
    (next: EntryFilters) => setParams(writeFilters(next), { replace: true }),
    [setParams],
  )
  const entries = useEntries(listParams(watchlist.id, filters))
  const [opened, setOpened] = useState<TitleResponse | null>(null)
  const [adding, setAdding] = useState(false)
  const small = watchlist.member_count <= MAX_MEMBERS_ON_CARD
  const members = useListWatchlistMembers(
    watchlist.id,
    { limit: MAX_MEMBERS_ON_CARD },
    { query: { enabled: small } },
  )
  const cardMembers = small ? members.data?.items : undefined

  const items = entries.data?.pages.flatMap((page) => page.items) ?? []
  const total = entries.data?.pages.at(-1)?.total ?? 0

  return (
    <div className="space-y-4 pb-16 md:pb-20">
      <EntryFiltersBar
        watchlist={watchlist}
        filters={filters}
        onChange={onChange}
      />
      {entries.isPending ? (
        <p className="text-muted-foreground">{t('common.loading')}</p>
      ) : entries.isError ? (
        <div className="space-y-3">
          <p role="alert" className="text-destructive">
            {errorMessage(t, entries.error)}
          </p>
          <Button variant="outline" onClick={() => void entries.refetch()}>
            {t('common.retry')}
          </Button>
        </div>
      ) : items.length === 0 ? (
        <p className="py-8 text-center text-muted-foreground">
          {watchlist.title_counts.total === 0
            ? t('entries.list.empty')
            : t('entries.list.nothingFound')}
        </p>
      ) : (
        <>
          <ul className="grid gap-3 lg:grid-cols-2">
            {items.map((entry) => (
              <li key={entry.id}>
                <EntryCard
                  entry={entry}
                  members={cardMembers}
                  onOpen={() => setOpened(entry)}
                />
              </li>
            ))}
          </ul>
          {entries.hasNextPage ? (
            <div className="flex flex-col items-center gap-2">
              <p className="text-sm text-muted-foreground">
                {t('entries.list.shown', { shown: items.length, total })}
              </p>
              <Button
                variant="outline"
                disabled={entries.isFetchingNextPage}
                onClick={() => void entries.fetchNextPage()}
              >
                {t('entries.list.showMore')}
              </Button>
            </div>
          ) : null}
        </>
      )}
      <EntrySheet entry={opened} onClose={() => setOpened(null)} />
      {/* Above the bottom tabs on phones, in the corner on wider screens. */}
      <Button
        type="button"
        size="lg"
        onClick={() => setAdding(true)}
        className="fixed right-4 bottom-[calc(5rem+env(safe-area-inset-bottom))] z-20 h-12 rounded-full px-5 shadow-lg md:right-8 md:bottom-8"
      >
        <Plus className="size-5" />
        {t('entries.add.button')}
      </Button>
      <AddEntryDialog
        watchlistId={watchlist.id}
        open={adding}
        onOpenChange={setAdding}
      />
    </div>
  )
}
