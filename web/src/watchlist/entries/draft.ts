import type {
  TitleKind,
  TitleResponse,
  TitleStatus,
  TitleUpdate,
} from '@/api/generated'

/** What the entry sheet edits; number fields stay text until saved. */
export interface EntryDraft {
  title: string
  kind: TitleKind
  year: string
  status: TitleStatus
  watchedOn: string
  season: string
  episode: string
  note: string
  genreIds: string[]
  labelIds: string[]
  rating: number | null
}

/**
 * Whether an entry has seasons and episodes: series always; anime unless TMDB lists it
 * as a movie.
 */
export function isEpisodic(
  kind: TitleKind,
  tmdbType: TitleResponse['tmdb_type'],
): boolean {
  return (
    kind === 'series' ||
    kind === 'animated_series' ||
    (kind === 'anime' && tmdbType !== 'movie')
  )
}

/** Today in the user's time zone, as the API's date (YYYY-MM-DD). */
export function localToday(now = new Date()): string {
  const pad = (value: number) => String(value).padStart(2, '0')
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`
}

export function draftOf(entry: TitleResponse): EntryDraft {
  return {
    title: entry.title,
    kind: entry.kind,
    year: entry.year === null ? '' : String(entry.year),
    status: entry.status,
    watchedOn: entry.watched_on ?? '',
    season: entry.season === null ? '' : String(entry.season),
    episode: entry.episode === null ? '' : String(entry.episode),
    note: entry.note ?? '',
    genreIds: entry.genres.map((genre) => genre.id),
    labelIds: entry.labels.map((label) => label.id),
    rating: entry.my_rating,
  }
}

function numberOrNull(text: string): number | null {
  const trimmed = text.trim()
  return trimmed === '' ? null : Number(trimmed)
}

function sameSet(a: readonly string[], b: readonly string[]): boolean {
  return a.length === b.length && a.every((item) => b.includes(item))
}

/**
 * The shared fields that changed, as the API's partial update. A TMDB entry's year
 * comes from TMDB and is never sent.
 */
export function changesOf(
  entry: TitleResponse,
  draft: EntryDraft,
): TitleUpdate {
  const before = draftOf(entry)
  const changes: TitleUpdate = {}
  const title = draft.title.trim()
  if (title && title !== entry.title) changes.title = title
  if (draft.kind !== before.kind) changes.kind = draft.kind
  if (entry.tmdb_id === null && draft.year.trim() !== before.year) {
    changes.year = numberOrNull(draft.year)
  }
  if (draft.status !== before.status) changes.status = draft.status
  if (draft.watchedOn !== before.watchedOn) {
    changes.watched_on = draft.watchedOn || null
  }
  if (draft.season.trim() !== before.season) {
    changes.season = numberOrNull(draft.season)
  }
  if (draft.episode.trim() !== before.episode) {
    changes.episode = numberOrNull(draft.episode)
  }
  if (draft.note.trim() !== before.note.trim()) {
    changes.note = draft.note.trim() || null
  }
  if (!sameSet(draft.genreIds, before.genreIds)) {
    changes.genre_ids = draft.genreIds
  }
  if (!sameSet(draft.labelIds, before.labelIds)) {
    changes.label_ids = draft.labelIds
  }
  return changes
}

/** Adds the ID to the list, or removes it when it is there. */
export function toggle(list: string[], id: string): string[] {
  return list.includes(id) ? list.filter((item) => item !== id) : [...list, id]
}
