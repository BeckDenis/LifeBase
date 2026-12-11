import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { TitleResponse, WatchlistResponse } from '@/api/generated'
import i18n from '@/i18n'
import { demoUser, fakeApi, type ApiCall } from '@/test/fakeApi'
import { DEMO_GENRES, demoLabel, demoTitle } from '@/test/fakeTitles'
import {
  demoMember,
  demoWatchlist,
  fakeWatchlists,
} from '@/test/fakeWatchlists'
import { renderRoute } from '@/test/render'
import { ENTRIES_PAGE_SIZE } from './useEntries'

afterEach(() => {
  vi.unstubAllGlobals()
})

const [drama, comedy] = DEMO_GENRES
const friend = demoMember({
  user_id: '00000000-0000-4000-8000-000000000002',
  display_name: 'Demo Friend',
  username: 'demo_friend',
  role: 'member',
})

function setUp(
  watchlist: WatchlistResponse,
  titles: TitleResponse[],
  options: { path?: string; labels?: ReturnType<typeof demoLabel>[] } = {},
) {
  const calls = fakeApi(
    demoUser(),
    fakeWatchlists([watchlist], {
      members: [demoMember(), friend],
      titles,
      labels: options.labels ?? [],
    }),
  )
  const events = userEvent.setup()
  renderRoute(options.path ?? `/watchlist/${watchlist.id}`)
  return { calls, events }
}

function titleRequests(calls: ApiCall[]): URLSearchParams[] {
  return calls
    .filter((call) => call.path.startsWith('/api/v1/titles?'))
    .map((call) => new URL(call.path, 'http://site').searchParams)
}

async function cards(): Promise<HTMLElement[]> {
  return screen.findAllByRole('article')
}

describe('the entries of a watchlist', () => {
  it('shows each entry with kind, year, status, genres, labels and ratings', async () => {
    const watchlist = demoWatchlist('Movie night', { member_count: 2 })
    const label = demoLabel(watchlist.id, 'cinema', { color: 'purple' })
    setUp(watchlist, [
      demoTitle(watchlist.id, 'Demo Series', {
        kind: 'series',
        year: 2021,
        status: 'now',
        season: 2,
        episode: 5,
        genres: [drama, comedy],
        labels: [label],
        my_rating: 8,
        ratings: [
          { user_id: demoUser().id, rating: 8 },
          { user_id: friend.user_id, rating: 6 },
        ],
      }),
    ])
    const [card] = await cards()
    expect(within(card).getByRole('heading')).toHaveTextContent('Demo Series')
    expect(card).toHaveTextContent('Series · 2021 · S2 · E5')
    expect(card).toHaveTextContent('Watching')
    expect(card).toHaveTextContent('Drama')
    expect(card).toHaveTextContent('Comedy')
    expect(card).toHaveTextContent('# cinema')
    // Small watchlist: every member's rating by name.
    await waitFor(() => expect(card).toHaveTextContent('Demo Friend'))
    const ratings = within(card).getAllByRole('definition')
    expect(ratings.map((cell) => cell.textContent)).toEqual(['8', '6'])
  })

  it('in a big watchlist shows my rating and the average', async () => {
    const watchlist = demoWatchlist('Film club', { member_count: 7 })
    setUp(watchlist, [
      demoTitle(watchlist.id, 'Demo Film', {
        my_rating: null,
        average_rating: 7.25,
        rating_count: 4,
      }),
    ])
    const [card] = await cards()
    expect(card).toHaveTextContent('Me')
    expect(card).toHaveTextContent('Average')
    expect(within(card).getByLabelText('no rating')).toBeInTheDocument()
    expect(card).toHaveTextContent('7.3')
    expect(card).not.toHaveTextContent('Demo Friend')
  })

  it('names genres and kinds in the user language', async () => {
    await i18n.changeLanguage('ru')
    const watchlist = demoWatchlist('Movie night')
    fakeApi(
      demoUser({ locale: 'ru' }),
      fakeWatchlists([watchlist], {
        titles: [demoTitle(watchlist.id, 'Demo', { genres: [drama] })],
      }),
    )
    renderRoute(`/watchlist/${watchlist.id}`)
    const [card] = await cards()
    expect(card).toHaveTextContent(drama.name_ru)
    expect(card).toHaveTextContent(i18n.t('entries.kind.movie'))
    expect(i18n.t('entries.kind.movie')).not.toBe('Movie')
  })

  it('filters by status with counts on the pills', async () => {
    const watchlist = demoWatchlist('Movie night', {
      title_counts: { total: 3, want: 2, now: 0, pause: 0, done: 1 },
    })
    const { events, calls } = setUp(watchlist, [
      demoTitle(watchlist.id, 'First', { status: 'want' }),
      demoTitle(watchlist.id, 'Second', { status: 'want' }),
      demoTitle(watchlist.id, 'Seen', { status: 'done' }),
    ])
    expect(await cards()).toHaveLength(3)
    const pills = screen.getByRole('group', { name: 'Status' })
    expect(
      within(pills).getByRole('button', { name: 'All 3' }),
    ).toHaveAttribute('aria-pressed', 'true')
    await events.click(within(pills).getByRole('button', { name: 'Watched 1' }))
    await waitFor(async () => expect(await cards()).toHaveLength(1))
    expect(screen.getByRole('article')).toHaveTextContent('Seen')
    expect(titleRequests(calls).at(-1)?.getAll('status')).toEqual(['done'])
  })

  it('searches by title after typing stops', async () => {
    const watchlist = demoWatchlist('Movie night', {
      title_counts: { total: 2, want: 2, now: 0, pause: 0, done: 0 },
    })
    const { events, calls } = setUp(watchlist, [
      demoTitle(watchlist.id, 'Alpha'),
      demoTitle(watchlist.id, 'Beta'),
    ])
    await cards()
    await events.type(screen.getByLabelText('Search by title'), 'alp')
    await waitFor(async () => expect(await cards()).toHaveLength(1))
    expect(screen.getByRole('article')).toHaveTextContent('Alpha')
    // One request for the finished word, not one per letter.
    expect(
      titleRequests(calls).filter((params) => params.has('q')),
    ).toHaveLength(1)
  })

  it('filters by genre, type, label and my rating, and resets', async () => {
    const watchlist = demoWatchlist('Movie night', {
      title_counts: { total: 3, want: 3, now: 0, pause: 0, done: 0 },
    })
    const label = demoLabel(watchlist.id, 'cinema')
    const { events, calls } = setUp(
      watchlist,
      [
        demoTitle(watchlist.id, 'Drama film', { genres: [drama] }),
        demoTitle(watchlist.id, 'Anime', {
          kind: 'anime',
          labels: [label],
        }),
        demoTitle(watchlist.id, 'Rated', { my_rating: 9 }),
      ],
      { labels: [label] },
    )
    await cards()
    await events.selectOptions(screen.getByLabelText('Genre'), 'Drama')
    await waitFor(async () => expect(await cards()).toHaveLength(1))
    await events.selectOptions(screen.getByLabelText('Genre'), 'All genres')

    await events.click(screen.getByRole('button', { name: 'Filters' }))
    await events.selectOptions(screen.getByLabelText('Type'), 'Anime')
    await waitFor(async () => expect(await cards()).toHaveLength(1))
    expect(screen.getByRole('article')).toHaveTextContent('Anime')
    await events.selectOptions(screen.getByLabelText('Label'), 'cinema')
    await events.selectOptions(screen.getByLabelText('Sort'), 'By title')
    expect(screen.getByRole('button', { name: /Filters/ })).toHaveTextContent(
      '3',
    )
    expect(titleRequests(calls).at(-1)?.get('sort')).toBe('title')

    await events.click(screen.getByRole('button', { name: 'Reset filters' }))
    await waitFor(async () => expect(await cards()).toHaveLength(3))
    await events.click(screen.getByLabelText('Not rated by me'))
    await waitFor(async () => expect(await cards()).toHaveLength(2))
    expect(titleRequests(calls).at(-1)?.get('not_rated_by_me')).toBe('true')
  })

  it('keeps the filters in the address', async () => {
    const watchlist = demoWatchlist('Movie night', {
      title_counts: { total: 2, want: 1, now: 0, pause: 0, done: 1 },
    })
    setUp(
      watchlist,
      [
        demoTitle(watchlist.id, 'Waiting', { status: 'want' }),
        demoTitle(watchlist.id, 'Seen', { status: 'done' }),
      ],
      { path: `/watchlist/${watchlist.id}?status=done&sort=title` },
    )
    expect(await cards()).toHaveLength(1)
    expect(screen.getByRole('button', { name: 'Watched 1' })).toHaveAttribute(
      'aria-pressed',
      'true',
    )
    // A filter behind the button is in use, so the panel starts open.
    expect(screen.getByLabelText('Sort')).toHaveValue('title')
  })

  it('tells an empty watchlist from an empty result', async () => {
    const empty = demoWatchlist('Empty')
    setUp(empty, [])
    expect(
      await screen.findByText(
        'The watchlist is empty. Add the first movie or show.',
      ),
    ).toBeInTheDocument()
  })

  it('says when nothing matches', async () => {
    const watchlist = demoWatchlist('Movie night', {
      title_counts: { total: 1, want: 1, now: 0, pause: 0, done: 0 },
    })
    setUp(watchlist, [demoTitle(watchlist.id, 'Waiting')], {
      path: `/watchlist/${watchlist.id}?status=done`,
    })
    expect(
      await screen.findByText('Nothing found. Try other filters.'),
    ).toBeInTheDocument()
  })

  it('loads more entries page by page', async () => {
    const count = ENTRIES_PAGE_SIZE + 3
    const watchlist = demoWatchlist('Big list', {
      title_counts: { total: count, want: count, now: 0, pause: 0, done: 0 },
    })
    const { events } = setUp(
      watchlist,
      Array.from({ length: count }, (_, index) =>
        demoTitle(watchlist.id, `Film ${index + 1}`),
      ),
    )
    expect(await cards()).toHaveLength(ENTRIES_PAGE_SIZE)
    expect(
      screen.getByText(`Shown ${ENTRIES_PAGE_SIZE} of ${count}`),
    ).toBeInTheDocument()
    await events.click(screen.getByRole('button', { name: 'Show more' }))
    await waitFor(async () => expect(await cards()).toHaveLength(count))
    expect(
      screen.queryByRole('button', { name: 'Show more' }),
    ).not.toBeInTheDocument()
  })
})
