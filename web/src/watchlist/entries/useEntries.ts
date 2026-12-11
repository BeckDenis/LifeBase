import { useInfiniteQuery } from '@tanstack/react-query'
import {
  getListTitlesQueryKey,
  listTitles,
  type ListTitlesParams,
} from '@/api/generated'

/** Entries per request; "Show more" loads the next page. */
export const ENTRIES_PAGE_SIZE = 50

/** A watchlist's entries page by page, for a list with a "Show more" button. */
export function useEntries(params: ListTitlesParams) {
  return useInfiniteQuery({
    // Its own key: the pages are cached apart from single-page queries of the same filters.
    queryKey: [...getListTitlesQueryKey(params), 'pages'],
    queryFn: ({ pageParam, signal }) =>
      listTitles(
        { ...params, limit: ENTRIES_PAGE_SIZE, offset: pageParam },
        { signal },
      ),
    initialPageParam: 0,
    getNextPageParam: (last) => {
      const next = last.offset + last.items.length
      return next < last.total ? next : undefined
    },
  })
}
