import { SlidersHorizontal } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import {
  TitleKind,
  TitleSort,
  TitleStatus,
  useListGenres,
  useListWatchlistLabels,
  type WatchlistResponse,
} from '@/api/generated'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { NativeSelect, NativeSelectOption } from '@/components/ui/native-select'
import { cn } from '@/lib/utils'
import { extraFilterCount, type EntryFilters } from './filters'

/** Typing waits this long before the list is requested again. */
const SEARCH_DELAY_MS = 300

interface Props {
  watchlist: WatchlistResponse
  filters: EntryFilters
  onChange: (filters: EntryFilters) => void
}

/** Status pills with counts, search, genre, and more filters behind a button. */
export function EntryFiltersBar({ watchlist, filters, onChange }: Props) {
  const { t, i18n } = useTranslation()
  const extra = extraFilterCount(filters)
  const [showMore, setShowMore] = useState(extra > 0)
  const [query, setQuery] = useState(filters.q)
  const genres = useListGenres({ query: { staleTime: Infinity } })
  const labels = useListWatchlistLabels(watchlist.id, { limit: 100 })
  const counts = watchlist.title_counts
  const russian = i18n.language === 'ru'
  const set = (changes: Partial<EntryFilters>) =>
    onChange({ ...filters, ...changes })

  useEffect(() => {
    const timer = setTimeout(() => {
      if (query !== filters.q) onChange({ ...filters, q: query })
    }, SEARCH_DELAY_MS)
    return () => clearTimeout(timer)
  }, [query, filters, onChange])

  const statuses = [
    { value: undefined, count: counts.total, key: 'all' },
    ...Object.values(TitleStatus).map((status) => ({
      value: status,
      count: counts[status],
      key: status,
    })),
  ] as const
  const sortedGenres = [...(genres.data ?? [])].sort((a, b) =>
    (russian ? a.name_ru : a.name_en).localeCompare(
      russian ? b.name_ru : b.name_en,
      i18n.language,
    ),
  )

  return (
    <div className="space-y-3">
      <div
        role="group"
        aria-label={t('entries.filters.status')}
        className="flex flex-wrap gap-2"
      >
        {statuses.map(({ value, count, key }) => {
          const pressed = filters.status === value
          return (
            <Button
              key={key}
              variant={pressed ? 'default' : 'outline'}
              size="sm"
              className="rounded-full"
              aria-pressed={pressed}
              onClick={() => set({ status: value })}
            >
              {t(`entries.statusFilter.${key}`)}{' '}
              <span
                className={cn(
                  'tabular-nums',
                  pressed ? 'opacity-80' : 'text-muted-foreground',
                )}
              >
                {count}
              </span>
            </Button>
          )
        })}
      </div>
      <div className="grid grid-cols-[minmax(0,1fr)_minmax(0,0.7fr)_auto] gap-2">
        <Input
          type="search"
          value={query}
          placeholder={t('entries.filters.search')}
          aria-label={t('entries.filters.search')}
          autoComplete="off"
          onChange={(event) => setQuery(event.target.value)}
        />
        <NativeSelect
          className="w-full"
          aria-label={t('entries.filters.genre')}
          value={filters.genre ?? ''}
          onChange={(event) => set({ genre: event.target.value || undefined })}
        >
          <NativeSelectOption value="">
            {t('entries.filters.allGenres')}
          </NativeSelectOption>
          {sortedGenres.map((genre) => (
            <NativeSelectOption key={genre.id} value={genre.id}>
              {russian ? genre.name_ru : genre.name_en}
            </NativeSelectOption>
          ))}
        </NativeSelect>
        <Button
          variant="outline"
          aria-expanded={showMore}
          onClick={() => setShowMore(!showMore)}
        >
          <SlidersHorizontal />
          <span className="max-sm:sr-only">{t('entries.filters.more')}</span>
          {extra > 0 ? <Badge>{extra}</Badge> : null}
        </Button>
      </div>
      {showMore ? (
        <div className="grid gap-3 rounded-xl border p-3 sm:grid-cols-3">
          <label className="block space-y-1.5">
            <span className="text-sm font-medium">
              {t('entries.filters.kind')}
            </span>
            <NativeSelect
              className="w-full"
              value={filters.kind ?? ''}
              onChange={(event) =>
                set({
                  kind: Object.values(TitleKind).find(
                    (kind) => kind === event.target.value,
                  ),
                })
              }
            >
              <NativeSelectOption value="">
                {t('entries.filters.allKinds')}
              </NativeSelectOption>
              {Object.values(TitleKind).map((kind) => (
                <NativeSelectOption key={kind} value={kind}>
                  {t(`entries.kind.${kind}`)}
                </NativeSelectOption>
              ))}
            </NativeSelect>
          </label>
          <label className="block space-y-1.5">
            <span className="text-sm font-medium">
              {t('entries.filters.label')}
            </span>
            <NativeSelect
              className="w-full"
              value={filters.label ?? ''}
              onChange={(event) =>
                set({ label: event.target.value || undefined })
              }
            >
              <NativeSelectOption value="">
                {t('entries.filters.allLabels')}
              </NativeSelectOption>
              {labels.data?.items.map((label) => (
                <NativeSelectOption key={label.id} value={label.id}>
                  {label.name}
                </NativeSelectOption>
              ))}
            </NativeSelect>
          </label>
          <label className="block space-y-1.5">
            <span className="text-sm font-medium">
              {t('entries.filters.sort')}
            </span>
            <NativeSelect
              className="w-full"
              value={filters.sort}
              onChange={(event) =>
                set({
                  sort:
                    Object.values(TitleSort).find(
                      (sort) => sort === event.target.value,
                    ) ?? TitleSort.newest,
                })
              }
            >
              {Object.values(TitleSort).map((sort) => (
                <NativeSelectOption key={sort} value={sort}>
                  {t(`entries.sort.${sort}`)}
                </NativeSelectOption>
              ))}
            </NativeSelect>
          </label>
          <div className="flex flex-wrap items-center justify-between gap-3 sm:col-span-3">
            <div className="flex items-center gap-2">
              <Checkbox
                id="not-rated-by-me"
                checked={filters.notRatedByMe}
                onCheckedChange={(checked) =>
                  set({ notRatedByMe: checked === true })
                }
              />
              <Label htmlFor="not-rated-by-me">
                {t('entries.filters.notRatedByMe')}
              </Label>
            </div>
            {extra > 0 ? (
              <Button
                variant="link"
                size="sm"
                onClick={() =>
                  set({
                    kind: undefined,
                    label: undefined,
                    sort: TitleSort.newest,
                    notRatedByMe: false,
                  })
                }
              >
                {t('entries.filters.reset')}
              </Button>
            ) : null}
          </div>
        </div>
      ) : null}
    </div>
  )
}
