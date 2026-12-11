import type { WatchlistResponse, WatchlistRole } from '@/api/generated'
import { json, type FakeRoutes } from './fakeApi'

let nextId = 0

/** A made-up watchlist; counts and members can be adjusted per test. */
export function demoWatchlist(
  name: string,
  changes: Partial<WatchlistResponse> = {},
): WatchlistResponse {
  nextId += 1
  return {
    id: `00000000-0000-4000-9000-${String(nextId).padStart(12, '0')}`,
    name,
    my_role: 'owner' satisfies WatchlistRole,
    member_count: 1,
    title_counts: { total: 0, want: 0, now: 0, pause: 0, done: 0 },
    created_at: '2026-01-01T00:00:00Z',
    updated_at: '2026-01-01T00:00:00Z',
    ...changes,
  }
}

/** A name the fake refuses as over the owner's limit. */
export const OVER_LIMIT_NAME = 'One too many'

/** An in-memory backend for the watchlist endpoints. */
export function fakeWatchlists(initial: WatchlistResponse[]): FakeRoutes {
  const watchlists = [...initial]
  return ({ method, path, body }) => {
    const url = new URL(path, 'http://site')
    const [, id, sub] =
      /^\/api\/v1\/watchlists(?:\/([^/]+))?(\/members\/[^/]+)?$/.exec(
        url.pathname,
      ) ?? []
    if (!url.pathname.startsWith('/api/v1/watchlists')) {
      return undefined
    }
    if (!id) {
      if (method === 'POST') {
        // oxlint-disable-next-line typescript/no-unsafe-type-assertion -- test double: the page sends a WatchlistCreate
        const { name } = body as { name: string }
        if (name === OVER_LIMIT_NAME) {
          return json(409, { error: { code: 'watchlist_limit_reached' } })
        }
        const watchlist = demoWatchlist(name)
        watchlists.push(watchlist)
        return json(201, watchlist)
      }
      return json(200, {
        total: watchlists.length,
        limit: 100,
        offset: 0,
        items: watchlists,
      })
    }
    const index = watchlists.findIndex((watchlist) => watchlist.id === id)
    if (index < 0) {
      return json(404, { error: { code: 'watchlist_not_found' } })
    }
    if (sub && method === 'DELETE') {
      watchlists.splice(index, 1)
      return new Response(null, { status: 204 })
    }
    if (method === 'PATCH') {
      // oxlint-disable-next-line typescript/no-unsafe-type-assertion -- test double: the page sends a WatchlistUpdate
      const { name } = body as { name: string }
      watchlists[index] = { ...watchlists[index], name }
      return json(200, watchlists[index])
    }
    if (method === 'DELETE') {
      watchlists.splice(index, 1)
      return new Response(null, { status: 204 })
    }
    return json(200, watchlists[index])
  }
}
