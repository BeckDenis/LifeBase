import { ChevronLeft, Film, Search } from 'lucide-react'
import { useEffect, useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import {
  TitleKind,
  TitleStatus,
  useCreateTitle,
  useListGenres,
  useListWatchlistLabels,
  useSearchMedia,
  type MediaSearchResult,
  type TitleCreate,
} from '@/api/generated'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { NativeSelect, NativeSelectOption } from '@/components/ui/native-select'
import { errorMessage } from '@/i18n/errors'
import { useRefreshEntries } from '../cache'
import { TITLE_MAX_LENGTH } from '../limits'
import { genreClasses, LABEL_CLASSES } from './colors'
import { localToday, toggle } from './draft'
import { Field, Group, ToggleChip } from './formParts'
import { posterUrl } from './posters'

/** TMDB is asked once typing pauses, and only for two letters or more. */
export const SEARCH_DELAY_MS = 400
const MIN_QUERY_LENGTH = 2

/** What the add form starts from: a TMDB result, or a name typed by hand. */
interface Pick {
  result: MediaSearchResult | null
  title: string
}

interface Props {
  watchlistId: string
  open: boolean
  onOpenChange: (open: boolean) => void
}

/** Adding an entry: TMDB search first; a result or "Add by hand" opens the form. */
export function AddEntryDialog({ watchlistId, open, onOpenChange }: Props) {
  const [pick, setPick] = useState<Pick | null>(null)
  const [query, setQuery] = useState('')
  const change = (next: boolean) => {
    if (!next) {
      setPick(null)
      setQuery('')
    }
    onOpenChange(next)
  }
  return (
    <Dialog open={open} onOpenChange={change}>
      <DialogContent className="max-h-[92svh] gap-0 overflow-y-auto p-0 sm:max-w-lg max-sm:top-auto max-sm:bottom-0 max-sm:max-w-none max-sm:translate-y-0 max-sm:rounded-b-none">
        {pick ? (
          <AddForm
            watchlistId={watchlistId}
            pick={pick}
            onBack={() => setPick(null)}
            onDone={() => change(false)}
          />
        ) : (
          <SearchStep
            watchlistId={watchlistId}
            query={query}
            onQuery={setQuery}
            onPick={setPick}
          />
        )}
      </DialogContent>
    </Dialog>
  )
}

function useDebounced(value: string, delay: number): string {
  const [debounced, setDebounced] = useState(value)
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), delay)
    return () => clearTimeout(timer)
  }, [value, delay])
  return debounced
}

function SearchStep({
  watchlistId,
  query,
  onQuery,
  onPick,
}: {
  watchlistId: string
  query: string
  onQuery: (query: string) => void
  onPick: (pick: Pick) => void
}) {
  const { t } = useTranslation()
  const q = useDebounced(query.trim(), SEARCH_DELAY_MS)
  const ready = q.length >= MIN_QUERY_LENGTH
  const search = useSearchMedia(
    { q, watchlist_id: watchlistId },
    { query: { enabled: ready, staleTime: 5 * 60 * 1000, retry: false } },
  )

  return (
    <>
      <div className="space-y-4 p-4">
        <div className="space-y-1 pr-8">
          <DialogTitle className="text-lg">
            {t('entries.add.title')}
          </DialogTitle>
          <DialogDescription>{t('entries.add.credit')}</DialogDescription>
        </div>
        <div className="relative">
          <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            type="search"
            autoFocus
            value={query}
            maxLength={100}
            aria-label={t('entries.add.search')}
            placeholder={t('entries.add.search')}
            className="pl-9"
            onChange={(event) => onQuery(event.target.value)}
          />
        </div>

        {!ready ? (
          <p className="text-sm text-muted-foreground">
            {t('entries.add.hint')}
          </p>
        ) : search.isError ? (
          <p role="alert" className="text-sm text-destructive">
            {errorMessage(t, search.error)}
          </p>
        ) : search.isPending ? (
          <p className="text-sm text-muted-foreground">
            {t('entries.add.searching')}
          </p>
        ) : search.data.items.length === 0 ? (
          <p className="text-sm text-muted-foreground">
            {t('entries.add.noResults')}
          </p>
        ) : (
          <ul className="-mx-2 space-y-1" aria-label={t('entries.add.title')}>
            {search.data.items.map((result) => (
              <li key={`${result.tmdb_type}-${result.tmdb_id}`}>
                <ResultRow
                  result={result}
                  onPick={() => onPick({ result, title: result.title })}
                />
              </li>
            ))}
          </ul>
        )}
      </div>

      {/* Always in reach, however long the results are. */}
      <div className="sticky bottom-0 border-t bg-popover p-4">
        <Button
          type="button"
          variant="outline"
          className="w-full"
          onClick={() => onPick({ result: null, title: query.trim() })}
        >
          {t('entries.add.manual')}
        </Button>
      </div>
    </>
  )
}

function ResultRow({
  result,
  onPick,
}: {
  result: MediaSearchResult
  onPick: () => void
}) {
  const { t } = useTranslation()
  const inList = result.title_id !== null
  const meta = [
    t(`entries.kind.${result.suggested_kind}`),
    result.year === null ? null : String(result.year),
  ].filter((part) => part !== null)
  return (
    <button
      type="button"
      disabled={inList}
      onClick={onPick}
      className="flex w-full items-center gap-3 rounded-lg p-2 text-left transition-colors hover:bg-muted focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none disabled:cursor-default disabled:opacity-60 disabled:hover:bg-transparent"
    >
      {result.poster_path ? (
        <img
          src={posterUrl(result.poster_path, 'w92')}
          alt=""
          referrerPolicy="no-referrer"
          loading="lazy"
          className="aspect-[2/3] w-12 shrink-0 rounded bg-muted object-cover"
        />
      ) : (
        <span className="flex aspect-[2/3] w-12 shrink-0 items-center justify-center rounded bg-muted text-muted-foreground">
          <Film className="size-5" />
        </span>
      )}
      <span className="min-w-0 flex-1">
        <span className="block font-medium break-words">{result.title}</span>
        {result.original_title && result.original_title !== result.title ? (
          <span className="block truncate text-sm text-muted-foreground">
            {result.original_title}
          </span>
        ) : null}
        <span className="block text-sm text-muted-foreground">
          {meta.join(' · ')}
        </span>
      </span>
      {inList ? (
        <Badge variant="secondary">{t('entries.add.inList')}</Badge>
      ) : null}
    </button>
  )
}

function AddForm({
  watchlistId,
  pick,
  onBack,
  onDone,
}: {
  watchlistId: string
  pick: Pick
  onBack: () => void
  onDone: () => void
}) {
  const { t, i18n } = useTranslation()
  const russian = i18n.language === 'ru'
  const { result } = pick
  const refresh = useRefreshEntries()
  const [title, setTitle] = useState(pick.title)
  const [kind, setKind] = useState<TitleKind>(result?.suggested_kind ?? 'movie')
  const [year, setYear] = useState(
    result?.year === null || result?.year === undefined
      ? ''
      : String(result.year),
  )
  const [status, setStatus] = useState<TitleStatus>('want')
  const [genreIds, setGenreIds] = useState<string[]>(result?.genre_ids ?? [])
  const [labelIds, setLabelIds] = useState<string[]>([])
  const genres = useListGenres({ query: { staleTime: Infinity } })
  const labels = useListWatchlistLabels(watchlistId, { limit: 100 })
  const create = useCreateTitle({
    mutation: {
      onSuccess: async () => {
        await refresh()
        onDone()
      },
    },
  })

  const submit = (event: FormEvent) => {
    event.preventDefault()
    const name = title.trim()
    if (!name) return
    const data: TitleCreate = {
      watchlist_id: watchlistId,
      title: name,
      kind,
      status,
      genre_ids: genreIds,
      label_ids: labelIds,
      // A finished one counts from today, in the user's time zone.
      ...(status === 'done' ? { watched_on: localToday() } : {}),
      // The server fetches TMDB's own data; these stay if TMDB cannot be reached.
      ...(result
        ? {
            tmdb_type: result.tmdb_type,
            tmdb_id: result.tmdb_id,
            original_title: result.original_title,
            year: result.year,
            poster_path: result.poster_path,
          }
        : year.trim()
          ? { year: Number(year) }
          : {}),
    }
    create.mutate({ data })
  }

  const sortedGenres = [...(genres.data ?? [])].sort((a, b) =>
    (russian ? a.name_ru : a.name_en).localeCompare(
      russian ? b.name_ru : b.name_en,
      i18n.language,
    ),
  )

  return (
    <form onSubmit={submit}>
      <div className="flex items-start gap-4 p-4 pr-12">
        {result?.poster_path ? (
          <img
            src={posterUrl(result.poster_path, 'w342')}
            alt=""
            referrerPolicy="no-referrer"
            className="aspect-[2/3] w-20 shrink-0 rounded-lg bg-muted object-cover"
          />
        ) : null}
        <div className="min-w-0 space-y-1">
          <Button
            type="button"
            variant="link"
            size="sm"
            className="h-auto p-0"
            onClick={onBack}
          >
            <ChevronLeft className="size-4" />
            {t('entries.add.back')}
          </Button>
          <DialogTitle className="text-lg leading-snug break-words">
            {result ? result.title : t('entries.add.newTitle')}
          </DialogTitle>
          <DialogDescription className="line-clamp-4">
            {result?.overview ?? t('entries.add.credit')}
          </DialogDescription>
        </div>
      </div>

      <div className="space-y-5 px-4 pb-4">
        <Field label={t('entries.sheet.name')}>
          <Input
            value={title}
            required
            autoFocus={!result}
            maxLength={TITLE_MAX_LENGTH}
            onChange={(event) => setTitle(event.target.value)}
          />
        </Field>
        <div className="grid grid-cols-[minmax(0,1fr)_7rem] gap-3">
          <Field label={t('entries.sheet.kind')}>
            <NativeSelect
              className="w-full"
              value={kind}
              onChange={(event) =>
                setKind(
                  Object.values(TitleKind).find(
                    (value) => value === event.target.value,
                  ) ?? kind,
                )
              }
            >
              {Object.values(TitleKind).map((value) => (
                <NativeSelectOption key={value} value={value}>
                  {t(`entries.kind.${value}`)}
                </NativeSelectOption>
              ))}
            </NativeSelect>
          </Field>
          <Field label={t('entries.sheet.year')}>
            <Input
              type="number"
              inputMode="numeric"
              min={1870}
              max={2200}
              value={year}
              disabled={result !== null}
              title={result ? t('entries.sheet.tmdbYear') : undefined}
              onChange={(event) => setYear(event.target.value)}
            />
          </Field>
        </div>

        <Group label={t('entries.sheet.status')}>
          <div className="grid grid-cols-2 gap-1.5 sm:grid-cols-4">
            {Object.values(TitleStatus).map((value) => (
              <Button
                key={value}
                type="button"
                variant={status === value ? 'default' : 'outline'}
                aria-pressed={status === value}
                onClick={() => setStatus(value)}
              >
                {t(`entries.status.${value}`)}
              </Button>
            ))}
          </div>
        </Group>

        {labels.data && labels.data.items.length > 0 ? (
          <Group label={t('entries.sheet.labels')}>
            <div className="flex flex-wrap gap-1.5">
              {labels.data.items.map((label) => (
                <ToggleChip
                  key={label.id}
                  pressed={labelIds.includes(label.id)}
                  className={LABEL_CLASSES[label.color]}
                  onClick={() => setLabelIds(toggle(labelIds, label.id))}
                >
                  # {label.name}
                </ToggleChip>
              ))}
            </div>
          </Group>
        ) : null}

        <Group label={t('entries.sheet.genres')}>
          <div className="flex flex-wrap gap-1.5">
            {sortedGenres.map((genre) => (
              <ToggleChip
                key={genre.id}
                pressed={genreIds.includes(genre.id)}
                className={genreClasses(genre.tmdb_id)}
                onClick={() => setGenreIds(toggle(genreIds, genre.id))}
              >
                {russian ? genre.name_ru : genre.name_en}
              </ToggleChip>
            ))}
          </div>
        </Group>

        {create.error ? (
          <p role="alert" className="text-sm text-destructive">
            {errorMessage(t, create.error)}
          </p>
        ) : null}
      </div>

      <div className="sticky bottom-0 border-t bg-popover p-4">
        <Button
          type="submit"
          className="w-full"
          disabled={create.isPending || !title.trim()}
        >
          {t('entries.add.submit')}
        </Button>
      </div>
    </form>
  )
}
