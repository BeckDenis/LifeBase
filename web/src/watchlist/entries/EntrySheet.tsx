import { useState, type FormEvent, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import {
  removeTitleRating,
  rateTitle,
  TitleKind,
  TitleStatus,
  updateTitle,
  useDeleteTitle,
  useListGenres,
  useListTitleRatings,
  useListWatchlistLabels,
  type TitleResponse,
} from '@/api/generated'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { NativeSelect, NativeSelectOption } from '@/components/ui/native-select'
import { Textarea } from '@/components/ui/textarea'
import { errorMessage } from '@/i18n/errors'
import { cn } from '@/lib/utils'
import { UserAvatar } from '@/profile/UserAvatar'
import { useRefreshEntries } from '../cache'
import { ConfirmDialog } from '../ConfirmDialog'
import { NOTE_MAX_LENGTH, TITLE_MAX_LENGTH } from '../limits'
import { genreClasses, LABEL_CLASSES, STATUS_CLASSES } from './colors'
import {
  changesOf,
  draftOf,
  isEpisodic,
  localToday,
  type EntryDraft,
} from './draft'
import { Score } from './EntryCard'
import { RatingPicker } from './RatingPicker'

/** TMDB serves posters in fixed widths; this one is sharp on phones at 2x. */
const POSTER_URL = 'https://image.tmdb.org/t/p/w342'

interface Props {
  entry: TitleResponse | null
  onClose: () => void
}

/**
 * An entry opened from the list: a bottom sheet on phones, a centred dialog on wider
 * screens. Changes are kept in a draft and saved together.
 */
export function EntrySheet({ entry, onClose }: Props) {
  return (
    <Dialog open={entry !== null} onOpenChange={(open) => !open && onClose()}>
      <DialogContent
        className="max-h-[92svh] gap-0 overflow-y-auto p-0 sm:max-w-lg max-sm:top-auto max-sm:bottom-0 max-sm:max-w-none max-sm:translate-y-0 max-sm:rounded-b-none"
        showCloseButton
      >
        {entry ? (
          <EntryForm key={entry.id} entry={entry} onDone={onClose} />
        ) : null}
      </DialogContent>
    </Dialog>
  )
}

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="block space-y-1.5">
      <span className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">
        {label}
      </span>
      {children}
    </label>
  )
}

function Group({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div role="group" aria-label={label} className="space-y-1.5">
      <p className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">
        {label}
      </p>
      {children}
    </div>
  )
}

function ToggleChip({
  pressed,
  className,
  onClick,
  children,
}: {
  pressed: boolean
  className: string
  onClick: () => void
  children: ReactNode
}) {
  return (
    <button
      type="button"
      aria-pressed={pressed}
      onClick={onClick}
      className={cn(
        'min-h-8 rounded-full px-3 text-sm font-medium transition-colors focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none',
        pressed
          ? className
          : 'border border-border text-foreground hover:bg-muted',
      )}
    >
      {children}
    </button>
  )
}

function toggle(list: string[], id: string): string[] {
  return list.includes(id) ? list.filter((item) => item !== id) : [...list, id]
}

function EntryForm({
  entry,
  onDone,
}: {
  entry: TitleResponse
  onDone: () => void
}) {
  const { t, i18n } = useTranslation()
  const russian = i18n.language === 'ru'
  const refresh = useRefreshEntries()
  const [draft, setDraft] = useState<EntryDraft>(() => draftOf(entry))
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const [confirmDelete, setConfirmDelete] = useState(false)
  const genres = useListGenres({ query: { staleTime: Infinity } })
  const labels = useListWatchlistLabels(entry.watchlist_id, { limit: 100 })
  const ratings = useListTitleRatings(
    entry.id,
    { limit: 100 },
    { query: { enabled: entry.rating_count > 0 } },
  )
  const remove = useDeleteTitle({
    mutation: {
      onSuccess: async () => {
        await refresh()
        onDone()
      },
    },
  })
  const set = (changes: Partial<EntryDraft>) =>
    setDraft((current) => ({ ...current, ...changes }))
  const setStatus = (status: TitleStatus) =>
    set({
      status,
      // Watching to the end: the date defaults to today, in the user's time zone.
      ...(status === 'done' && !draft.watchedOn
        ? { watchedOn: localToday() }
        : {}),
    })

  const save = async (event: FormEvent) => {
    event.preventDefault()
    setSaving(true)
    setError(null)
    try {
      const changes = changesOf(entry, draft)
      if (Object.keys(changes).length > 0) {
        await updateTitle(entry.id, changes)
      }
      if (draft.rating !== entry.my_rating) {
        if (draft.rating === null) await removeTitleRating(entry.id)
        else await rateTitle(entry.id, { rating: draft.rating })
      }
      await refresh()
      onDone()
    } catch (problem) {
      setError(problem)
    } finally {
      setSaving(false)
    }
  }

  const sortedGenres = [...(genres.data ?? [])].sort((a, b) =>
    (russian ? a.name_ru : a.name_en).localeCompare(
      russian ? b.name_ru : b.name_en,
      i18n.language,
    ),
  )
  const meta = [
    t(`entries.kind.${entry.kind}`),
    entry.year === null ? null : String(entry.year),
  ].filter((part) => part !== null)

  return (
    <form onSubmit={(event) => void save(event)}>
      <div className="flex gap-4 p-4 pr-12">
        {entry.poster_path ? (
          <img
            src={`${POSTER_URL}${entry.poster_path}`}
            alt={t('entries.sheet.poster', { title: entry.title })}
            referrerPolicy="no-referrer"
            className="aspect-[2/3] w-24 shrink-0 rounded-lg bg-muted object-cover"
          />
        ) : null}
        <div className="min-w-0 space-y-1.5">
          <DialogTitle className="text-lg leading-snug break-words">
            {entry.title}
          </DialogTitle>
          {entry.original_title && entry.original_title !== entry.title ? (
            <p className="text-sm break-words text-muted-foreground">
              {entry.original_title}
            </p>
          ) : null}
          <DialogDescription>{meta.join(' · ')}</DialogDescription>
          <span
            className={cn(
              'inline-block rounded-full px-2 py-0.5 text-xs font-medium',
              STATUS_CLASSES[entry.status],
            )}
          >
            {t(`entries.status.${entry.status}`)}
          </span>
        </div>
      </div>

      <div className="space-y-5 px-4 pb-4">
        <Group label={t('entries.sheet.status')}>
          <div className="grid grid-cols-2 gap-1.5 sm:grid-cols-4">
            {Object.values(TitleStatus).map((status) => (
              <Button
                key={status}
                type="button"
                variant={draft.status === status ? 'default' : 'outline'}
                aria-pressed={draft.status === status}
                onClick={() => setStatus(status)}
              >
                {t(`entries.status.${status}`)}
              </Button>
            ))}
          </div>
        </Group>

        {draft.status === 'done' ? (
          <Field label={t('entries.sheet.watchedOn')}>
            <Input
              type="date"
              value={draft.watchedOn}
              max={localToday()}
              onChange={(event) => set({ watchedOn: event.target.value })}
            />
          </Field>
        ) : null}

        {isEpisodic(draft.kind, entry.tmdb_type) ? (
          <div className="grid grid-cols-2 gap-3">
            <Field label={t('entries.sheet.season')}>
              <Input
                type="number"
                inputMode="numeric"
                min={1}
                value={draft.season}
                onChange={(event) => set({ season: event.target.value })}
              />
            </Field>
            <Field label={t('entries.sheet.episode')}>
              <Input
                type="number"
                inputMode="numeric"
                min={1}
                value={draft.episode}
                onChange={(event) => set({ episode: event.target.value })}
              />
            </Field>
          </div>
        ) : null}

        <div className="space-y-1.5">
          <div className="flex items-center justify-between">
            <p className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">
              {t('entries.sheet.myRating')}
            </p>
            {draft.rating !== null ? (
              <Button
                type="button"
                variant="link"
                size="sm"
                className="h-auto p-0"
                onClick={() => set({ rating: null })}
              >
                {t('entries.sheet.clearRating')}
              </Button>
            ) : null}
          </div>
          <RatingPicker
            label={t('entries.sheet.myRating')}
            value={draft.rating}
            onChange={(rating) => set({ rating })}
          />
        </div>

        {ratings.data && ratings.data.items.length > 0 ? (
          <Group label={t('entries.sheet.everyone')}>
            <ul className="space-y-2">
              {ratings.data.items.map((rating) => (
                <li key={rating.user_id} className="flex items-center gap-3">
                  <UserAvatar user={rating} className="size-8 text-sm" />
                  <span className="min-w-0 flex-1 truncate">
                    {rating.display_name}
                  </span>
                  <Score rating={rating.rating} />
                </li>
              ))}
            </ul>
          </Group>
        ) : null}

        {labels.data && labels.data.items.length > 0 ? (
          <Group label={t('entries.sheet.labels')}>
            <div className="flex flex-wrap gap-1.5">
              {labels.data.items.map((label) => (
                <ToggleChip
                  key={label.id}
                  pressed={draft.labelIds.includes(label.id)}
                  className={LABEL_CLASSES[label.color]}
                  onClick={() =>
                    set({ labelIds: toggle(draft.labelIds, label.id) })
                  }
                >
                  # {label.name}
                </ToggleChip>
              ))}
            </div>
          </Group>
        ) : null}

        <Field label={t('entries.sheet.note')}>
          <Textarea
            value={draft.note}
            rows={3}
            maxLength={NOTE_MAX_LENGTH}
            onChange={(event) => set({ note: event.target.value })}
          />
        </Field>

        <details className="group rounded-xl border p-3">
          <summary className="cursor-pointer text-sm font-medium">
            {t('entries.sheet.details')}
          </summary>
          <div className="mt-4 space-y-4">
            <Field label={t('entries.sheet.name')}>
              <Input
                value={draft.title}
                maxLength={TITLE_MAX_LENGTH}
                onChange={(event) => set({ title: event.target.value })}
              />
            </Field>
            <div className="grid grid-cols-[minmax(0,1fr)_7rem] gap-3">
              <Field label={t('entries.sheet.kind')}>
                <NativeSelect
                  className="w-full"
                  value={draft.kind}
                  onChange={(event) =>
                    set({
                      kind:
                        Object.values(TitleKind).find(
                          (kind) => kind === event.target.value,
                        ) ?? draft.kind,
                    })
                  }
                >
                  {Object.values(TitleKind).map((kind) => (
                    <NativeSelectOption key={kind} value={kind}>
                      {t(`entries.kind.${kind}`)}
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
                  value={draft.year}
                  disabled={entry.tmdb_id !== null}
                  title={
                    entry.tmdb_id !== null
                      ? t('entries.sheet.tmdbYear')
                      : undefined
                  }
                  onChange={(event) => set({ year: event.target.value })}
                />
              </Field>
            </div>
            <Group label={t('entries.sheet.genres')}>
              <div className="flex flex-wrap gap-1.5">
                {sortedGenres.map((genre) => (
                  <ToggleChip
                    key={genre.id}
                    pressed={draft.genreIds.includes(genre.id)}
                    className={genreClasses(genre.tmdb_id)}
                    onClick={() =>
                      set({ genreIds: toggle(draft.genreIds, genre.id) })
                    }
                  >
                    {russian ? genre.name_ru : genre.name_en}
                  </ToggleChip>
                ))}
              </div>
            </Group>
          </div>
        </details>

        {error ? (
          <p role="alert" className="text-sm text-destructive">
            {errorMessage(t, error)}
          </p>
        ) : null}
      </div>

      <div className="sticky bottom-0 flex gap-2 border-t bg-popover p-4">
        <Button
          type="button"
          variant="destructive"
          onClick={() => setConfirmDelete(true)}
        >
          {t('entries.sheet.delete')}
        </Button>
        <Button type="submit" className="flex-1" disabled={saving}>
          {t('common.save')}
        </Button>
      </div>
      <ConfirmDialog
        open={confirmDelete}
        onOpenChange={setConfirmDelete}
        title={t('entries.sheet.deleteTitle', { title: entry.title })}
        text={t('entries.sheet.deleteText')}
        confirm={t('entries.sheet.deleteConfirm')}
        pending={remove.isPending}
        error={remove.error}
        onConfirm={() => remove.mutate({ titleId: entry.id })}
      />
    </form>
  )
}
