import { useQueryClient } from '@tanstack/react-query'
import {
  getGetWatchlistQueryKey,
  getListWatchlistsQueryKey,
  type WatchlistResponse,
} from '@/api/generated'

/** Keeps the cached watchlists in step after a change. */
export function useWatchlistCache() {
  const queryClient = useQueryClient()
  return {
    /** A watchlist was created or renamed. */
    store(watchlist: WatchlistResponse) {
      queryClient.setQueryData(getGetWatchlistQueryKey(watchlist.id), watchlist)
      void queryClient.invalidateQueries({
        queryKey: getListWatchlistsQueryKey(),
      })
    },
    /** The user no longer sees a watchlist (deleted or left). */
    forget(watchlistId: string) {
      queryClient.removeQueries({
        queryKey: getGetWatchlistQueryKey(watchlistId),
      })
      return queryClient.invalidateQueries({
        queryKey: getListWatchlistsQueryKey(),
      })
    },
  }
}

/** Refetches everything cached about watchlists: details, members, invites. */
export function useRefreshWatchlists() {
  const queryClient = useQueryClient()
  return () =>
    queryClient.invalidateQueries({
      predicate: ({ queryKey }) =>
        typeof queryKey[0] === 'string' &&
        queryKey[0].startsWith('/api/v1/watchlists'),
    })
}

/** Refetches entries and watchlists (their status counts) after an entry changed. */
export function useRefreshEntries() {
  const queryClient = useQueryClient()
  return () =>
    queryClient.invalidateQueries({
      predicate: ({ queryKey }) =>
        typeof queryKey[0] === 'string' &&
        (queryKey[0].startsWith('/api/v1/titles') ||
          queryKey[0].startsWith('/api/v1/watchlists')),
    })
}
