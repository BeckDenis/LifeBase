import {
  TitleKind,
  TitleSort,
  TitleStatus,
  type ListTitlesParams,
} from '@/api/generated'

/**
 * The entry filters, kept in the address (`?status=want&q=...`), so the back button,
 * a reload and a shared link keep them.
 */
export interface EntryFilters {
  status?: TitleStatus
  q: string
  genre?: string
  kind?: TitleKind
  label?: string
  sort: TitleSort
  notRatedByMe: boolean
}

function oneOf<T extends string>(
  values: Record<string, T>,
  value: string | null,
): T | undefined {
  return Object.values(values).find((item) => item === value)
}

export function readFilters(params: URLSearchParams): EntryFilters {
  return {
    status: oneOf(TitleStatus, params.get('status')),
    q: params.get('q') ?? '',
    genre: params.get('genre') ?? undefined,
    kind: oneOf(TitleKind, params.get('kind')),
    label: params.get('label') ?? undefined,
    sort: oneOf(TitleSort, params.get('sort')) ?? TitleSort.newest,
    notRatedByMe: params.get('unrated') === '1',
  }
}

/** The address parameters for some filters; defaults are left out. */
export function writeFilters(filters: EntryFilters): URLSearchParams {
  const params = new URLSearchParams()
  if (filters.status) params.set('status', filters.status)
  if (filters.q.trim()) params.set('q', filters.q.trim())
  if (filters.genre) params.set('genre', filters.genre)
  if (filters.kind) params.set('kind', filters.kind)
  if (filters.label) params.set('label', filters.label)
  if (filters.sort !== TitleSort.newest) params.set('sort', filters.sort)
  if (filters.notRatedByMe) params.set('unrated', '1')
  return params
}

/** How many of the filters behind the "Filters" button are in use. */
export function extraFilterCount(filters: EntryFilters): number {
  return [
    filters.kind,
    filters.label,
    filters.sort !== TitleSort.newest,
    filters.notRatedByMe,
  ].filter(Boolean).length
}

/** The API request for a watchlist's entries; unset filters are left out. */
export function listParams(
  watchlistId: string,
  filters: EntryFilters,
): ListTitlesParams {
  const q = filters.q.trim()
  return {
    watchlist_id: watchlistId,
    sort: filters.sort,
    ...(filters.status ? { status: [filters.status] } : {}),
    ...(filters.kind ? { kind: [filters.kind] } : {}),
    ...(filters.genre ? { genre_id: filters.genre } : {}),
    ...(filters.label ? { label_id: filters.label } : {}),
    ...(q ? { q } : {}),
    ...(filters.notRatedByMe ? { not_rated_by_me: true } : {}),
  }
}
