import type {
  GenreResponse,
  LabelCreate,
  LabelResponse,
  LabelUpdate,
  MediaSearchResult,
  RatingResponse,
  TitleCreate,
  TitleResponse,
  TitleUpdate,
} from '@/api/generated'
import { json, type FakeRoutes } from './fakeApi'

/** A few genres of the fixed TMDB list, with made-up IDs. */
export const DEMO_GENRES: GenreResponse[] = [
  {
    id: 'genre-drama',
    tmdb_id: 18,
    name_en: 'Drama',
    name_ru: '\u0414\u0440\u0430\u043c\u0430',
  },
  {
    id: 'genre-comedy',
    tmdb_id: 35,
    name_en: 'Comedy',
    name_ru: '\u041a\u043e\u043c\u0435\u0434\u0438\u044f',
  },
  {
    id: 'genre-scifi',
    tmdb_id: 878,
    name_en: 'Science Fiction',
    name_ru: '\u0424\u0430\u043d\u0442\u0430\u0441\u0442\u0438\u043a\u0430',
  },
]

let nextId = 0

/** A made-up entry of a watchlist. */
export function demoTitle(
  watchlistId: string,
  title: string,
  changes: Partial<TitleResponse> = {},
): TitleResponse {
  nextId += 1
  return {
    id: `00000000-0000-4000-c000-${String(nextId).padStart(12, '0')}`,
    watchlist_id: watchlistId,
    title,
    title_edited: false,
    original_title: null,
    kind: 'movie',
    year: null,
    status: 'want',
    tmdb_type: null,
    tmdb_id: null,
    poster_path: null,
    note: null,
    watched_on: null,
    season: null,
    episode: null,
    genres: [],
    labels: [],
    my_rating: null,
    average_rating: null,
    rating_count: 0,
    ratings: [],
    created_at: '2026-01-01T00:00:00Z',
    updated_at: '2026-01-01T00:00:00Z',
    ...changes,
  }
}

export function demoLabel(
  watchlistId: string,
  name: string,
  changes: Partial<LabelResponse> = {},
): LabelResponse {
  nextId += 1
  return {
    id: `00000000-0000-4000-d000-${String(nextId).padStart(12, '0')}`,
    watchlist_id: watchlistId,
    name,
    color: 'blue',
    created_at: '2026-01-01T00:00:00Z',
    updated_at: '2026-01-01T00:00:00Z',
    ...changes,
  }
}

/**
 * Entries, genres and labels: filters as the API applies them (sorting aside: the
 * entries keep the order given).
 */
export function fakeTitles(
  titles: TitleResponse[],
  labels: LabelResponse[],
  ratings: Record<string, RatingResponse[]> = {},
  media: MediaSearchResult[] = [],
): FakeRoutes {
  const replaceLabel = (id: string, next: LabelResponse | null) => {
    titles.forEach((title, index) => {
      titles[index] = {
        ...title,
        labels: title.labels.flatMap((label) =>
          label.id !== id ? [label] : next ? [next] : [],
        ),
      }
    })
  }
  const oneLabelRoute = (
    id: string,
    method: string,
    body: unknown,
  ): Response => {
    const index = labels.findIndex((item) => item.id === id)
    if (index < 0) {
      return json(404, { error: { code: 'label_not_found' } })
    }
    if (method === 'DELETE') {
      labels.splice(index, 1)
      replaceLabel(id, null)
      return new Response(null, { status: 204 })
    }
    // oxlint-disable-next-line typescript/no-unsafe-type-assertion -- test double: the page sends a LabelUpdate
    const changes = body as LabelUpdate
    const next = {
      ...labels[index],
      ...(changes.name ? { name: changes.name } : {}),
      ...(changes.color ? { color: changes.color } : {}),
    }
    if (
      labels.some(
        (item) =>
          item.id !== id &&
          item.watchlist_id === next.watchlist_id &&
          item.name === next.name,
      )
    ) {
      return json(409, { error: { code: 'label_already_exists' } })
    }
    labels[index] = next
    replaceLabel(id, next)
    return json(200, next)
  }
  const createTitle = (body: unknown): Response => {
    // oxlint-disable-next-line typescript/no-unsafe-type-assertion -- test double: the page sends a TitleCreate
    const data = body as TitleCreate
    if (
      data.tmdb_id &&
      titles.some(
        (title) =>
          title.watchlist_id === data.watchlist_id &&
          title.tmdb_id === data.tmdb_id &&
          title.tmdb_type === data.tmdb_type,
      )
    ) {
      return json(409, { error: { code: 'title_already_in_watchlist' } })
    }
    const created = demoTitle(data.watchlist_id, data.title, {
      kind: data.kind,
      status: data.status ?? 'want',
      year: data.year ?? null,
      tmdb_type: data.tmdb_type ?? null,
      tmdb_id: data.tmdb_id ?? null,
      poster_path: data.poster_path ?? null,
      original_title: data.original_title ?? null,
      watched_on: data.watched_on ?? null,
      genres: DEMO_GENRES.filter((genre) =>
        (data.genre_ids ?? []).includes(genre.id),
      ),
      labels: labels.filter((item) => (data.label_ids ?? []).includes(item.id)),
    })
    titles.unshift(created)
    return json(201, created)
  }
  const entry = (
    id: string,
    part: string | undefined,
    method: string,
    body: unknown,
  ): Response => {
    const index = titles.findIndex((title) => title.id === id)
    if (index < 0) {
      return json(404, { error: { code: 'title_not_found' } })
    }
    const title = titles[index]
    if (part === 'ratings') {
      const items = ratings[id] ?? []
      return json(200, { total: items.length, limit: 100, offset: 0, items })
    }
    if (part === 'rating') {
      const rating =
        method === 'PUT'
          ? // oxlint-disable-next-line typescript/no-unsafe-type-assertion -- test double: the page sends a RatingSet
            (body as { rating: number }).rating
          : null
      titles[index] = { ...title, my_rating: rating }
      return method === 'PUT'
        ? json(200, titles[index])
        : new Response(null, { status: 204 })
    }
    if (method === 'DELETE') {
      titles.splice(index, 1)
      return new Response(null, { status: 204 })
    }
    if (method === 'PATCH') {
      // oxlint-disable-next-line typescript/no-unsafe-type-assertion -- test double: the page sends a TitleUpdate
      const { genre_ids, label_ids, ...changes } = body as TitleUpdate
      titles[index] = {
        ...title,
        ...Object.fromEntries(
          Object.entries(changes).filter(([, value]) => value !== undefined),
        ),
        ...(genre_ids
          ? {
              genres: DEMO_GENRES.filter((genre) =>
                genre_ids.includes(genre.id),
              ),
            }
          : {}),
        ...(label_ids
          ? {
              labels: labels.filter((label) => label_ids.includes(label.id)),
            }
          : {}),
      }
      return json(200, titles[index])
    }
    return json(200, title)
  }
  return ({ method, path, body }) => {
    const url = new URL(path, 'http://site')
    const one = /^\/api\/v1\/titles\/([^/]+)(?:\/(rating|ratings))?$/.exec(
      url.pathname,
    )
    if (one) {
      return entry(one[1], one[2], method, body)
    }
    if (url.pathname === '/api/v1/media/search') {
      const q = url.searchParams.get('q')?.toLowerCase() ?? ''
      const watchlistId = url.searchParams.get('watchlist_id')
      const items = media
        .filter((result) => result.title.toLowerCase().includes(q))
        .map((result) => ({
          ...result,
          title_id:
            titles.find(
              (title) =>
                title.watchlist_id === watchlistId &&
                title.tmdb_id === result.tmdb_id &&
                title.tmdb_type === result.tmdb_type,
            )?.id ?? null,
        }))
      return json(200, { items })
    }
    const oneLabel = /^\/api\/v1\/labels\/([^/]+)$/.exec(url.pathname)
    if (oneLabel) {
      return oneLabelRoute(oneLabel[1], method, body)
    }
    if (url.pathname === '/api/v1/genres') {
      return json(200, DEMO_GENRES)
    }
    const labelsOf = /^\/api\/v1\/watchlists\/([^/]+)\/labels$/.exec(
      url.pathname,
    )
    if (labelsOf && method === 'POST') {
      // oxlint-disable-next-line typescript/no-unsafe-type-assertion -- test double: the page sends a LabelCreate
      const data = body as LabelCreate
      if (
        labels.some(
          (item) =>
            item.watchlist_id === labelsOf[1] && item.name === data.name,
        )
      ) {
        return json(409, { error: { code: 'label_already_exists' } })
      }
      const created = demoLabel(labelsOf[1], data.name, {
        color: data.color ?? 'gray',
      })
      labels.push(created)
      return json(201, created)
    }
    if (labelsOf) {
      const items = labels.filter((label) => label.watchlist_id === labelsOf[1])
      return json(200, { total: items.length, limit: 100, offset: 0, items })
    }
    if (url.pathname !== '/api/v1/titles') {
      return undefined
    }
    if (method === 'POST') {
      return createTitle(body)
    }
    const get = (name: string) => url.searchParams.get(name)
    const statuses = url.searchParams.getAll('status')
    const kinds = url.searchParams.getAll('kind')
    const q = get('q')?.toLowerCase()
    const matching = titles.filter(
      (title) =>
        title.watchlist_id === get('watchlist_id') &&
        (statuses.length === 0 || statuses.includes(title.status)) &&
        (kinds.length === 0 || kinds.includes(title.kind)) &&
        (!get('genre_id') ||
          title.genres.some((genre) => genre.id === get('genre_id'))) &&
        (!get('label_id') ||
          title.labels.some((label) => label.id === get('label_id'))) &&
        (get('not_rated_by_me') !== 'true' || title.my_rating === null) &&
        (!q || title.title.toLowerCase().includes(q)),
    )
    const limit = Number(get('limit') ?? 50)
    const offset = Number(get('offset') ?? 0)
    return json(200, {
      total: matching.length,
      limit,
      offset,
      items: matching.slice(offset, offset + limit),
    })
  }
}
