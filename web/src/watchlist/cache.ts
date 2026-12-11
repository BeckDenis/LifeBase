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
