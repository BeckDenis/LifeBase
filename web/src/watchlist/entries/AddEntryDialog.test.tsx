import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { MediaSearchResult, TitleResponse } from '@/api/generated'
import { demoUser, fakeApi, json, type ApiCall } from '@/test/fakeApi'
import { DEMO_GENRES, demoLabel, demoTitle } from '@/test/fakeTitles'
import { demoWatchlist, fakeWatchlists } from '@/test/fakeWatchlists'
import { renderRoute } from '@/test/render'

afterEach(() => {
  vi.useRealTimers()
})

const [drama, comedy] = DEMO_GENRES
const watchlist = demoWatchlist('Movie night', {
  title_counts: { total: 1, want: 1, now: 0, pause: 0, done: 0 },
})
const label = demoLabel(watchlist.id, 'cinema')

function demoResult(
  title: string,
  changes: Partial<MediaSearchResult> = {},
): MediaSearchResult {
  return {
    tmdb_type: 'movie',
    tmdb_id: 1,
    title,
    original_title: null,
    year: null,
    poster_path: null,
    overview: null,
    suggested_kind: 'movie',
    genre_ids: [],
    title_id: null,
    ...changes,
  }
}

const found = demoResult('Demo Space Film', {
  tmdb_id: 101,
  original_title: 'Demo Original',
  year: 2014,
  poster_path: '/space.jpg',
  overview: 'A made-up story.',
  genre_ids: [drama.id],
})
const present = demoResult('Demo Sequel', { tmdb_id: 102 })
const existing = demoTitle(watchlist.id, 'Demo Sequel', {
  tmdb_type: 'movie',
  tmdb_id: 102,
})

async function openAdd(
  titles: TitleResponse[] = [existing],
  failSearch = false,
) {
  const routes = fakeWatchlists([watchlist], {
    titles,
    labels: [label],
    media: [found, present],
  })
  const calls = fakeApi(demoUser(), (call) =>
    failSearch && call.path.startsWith('/api/v1/media/search')
      ? json(503, { error: { code: 'media_search_unavailable' } })
      : routes(call),
  )
  const events = userEvent.setup()
  renderRoute(`/watchlist/${watchlist.id}`)
  await events.click(await screen.findByRole('button', { name: 'Add' }))
  const dialog = await screen.findByRole('dialog')
  return { calls, events, dialog }
}

function searches(calls: ApiCall[]): string[] {
  return calls
    .filter((call) => call.path.startsWith('/api/v1/media/search'))
    .map(
      (call) => new URL(call.path, 'http://site').searchParams.get('q') ?? '',
    )
}

function created(calls: ApiCall[]): unknown[] {
  return calls
    .filter((call) => call.method === 'POST' && call.path === '/api/v1/titles')
    .map((call) => call.body)
}

describe('adding an entry', () => {
  it('finds a title on TMDB and adds it with the details picked', async () => {
    vi.useFakeTimers({
      shouldAdvanceTime: true,
      now: new Date(2026, 4, 9, 23, 30),
    })
    const { calls, events, dialog } = await openAdd()
    await events.type(
      within(dialog).getByLabelText('Search movies and series'),
      'demo',
    )

    const results = await within(dialog).findByRole('list')
    // One request once typing pauses, marking titles already in the list.
    expect(searches(calls)).toEqual(['demo'])
    const first = within(results).getByRole('button', {
      name: /Demo Space Film/,
    })
    expect(first).toHaveTextContent('Demo Original')
    expect(first).toHaveTextContent('Movie · 2014')
    expect(within(first).getByRole('presentation')).toHaveAttribute(
      'src',
      'https://image.tmdb.org/t/p/w92/space.jpg',
    )
    const already = within(results).getByRole('button', { name: /Demo Sequel/ })
    expect(already).toBeDisabled()
    expect(already).toHaveTextContent('In the list')

    await events.click(first)
    expect(within(dialog).getByText('A made-up story.')).toBeInTheDocument()
    expect(within(dialog).getByLabelText('Name')).toHaveValue('Demo Space Film')
    expect(within(dialog).getByLabelText('Year')).toBeDisabled()
    expect(
      within(dialog).getByRole('button', { name: 'Drama' }),
    ).toHaveAttribute('aria-pressed', 'true')
    await events.click(within(dialog).getByRole('button', { name: 'Comedy' }))
    await events.click(within(dialog).getByRole('button', { name: '# cinema' }))
    await events.click(within(dialog).getByRole('button', { name: 'Watched' }))
    await events.click(within(dialog).getByRole('button', { name: 'Add' }))

    await waitFor(() =>
      expect(screen.queryByRole('dialog')).not.toBeInTheDocument(),
    )
    expect(created(calls)).toEqual([
      {
        watchlist_id: watchlist.id,
        title: 'Demo Space Film',
        kind: 'movie',
        status: 'done',
        watched_on: '2026-05-09',
        genre_ids: [drama.id, comedy.id],
        label_ids: [label.id],
        tmdb_type: 'movie',
        tmdb_id: 101,
        original_title: 'Demo Original',
        year: 2014,
        poster_path: '/space.jpg',
      },
    ])
    expect(
      await screen.findByRole('heading', { name: 'Demo Space Film' }),
    ).toBeInTheDocument()
  })

  it('waits for two letters before searching', async () => {
    const { calls, events, dialog } = await openAdd()
    await events.type(
      within(dialog).getByLabelText('Search movies and series'),
      'd',
    )
    await new Promise((resolve) => setTimeout(resolve, 500))
    expect(
      within(dialog).getByText('Type at least two letters to search TMDB.'),
    ).toBeInTheDocument()
    expect(searches(calls)).toEqual([])
  })

  it('adds a title by hand, starting from what was typed', async () => {
    const { calls, events, dialog } = await openAdd([])
    await events.type(
      within(dialog).getByLabelText('Search movies and series'),
      'Home video',
    )
    expect(await within(dialog).findByText(/Nothing found/)).toBeInTheDocument()
    await events.click(
      within(dialog).getByRole('button', { name: 'Add by hand' }),
    )

    expect(within(dialog).getByLabelText('Name')).toHaveValue('Home video')
    await events.selectOptions(within(dialog).getByLabelText('Type'), 'Series')
    await events.type(within(dialog).getByLabelText('Year'), '2001')
    await events.click(within(dialog).getByRole('button', { name: 'Add' }))

    await waitFor(() =>
      expect(created(calls)).toEqual([
        {
          watchlist_id: watchlist.id,
          title: 'Home video',
          kind: 'series',
          status: 'want',
          genre_ids: [],
          label_ids: [],
          year: 2001,
        },
      ]),
    )
  })

  it('goes back to the search with what was typed', async () => {
    const { events, dialog } = await openAdd()
    const search = within(dialog).getByLabelText('Search movies and series')
    await events.type(search, 'demo')
    await events.click(
      await within(dialog).findByRole('button', { name: /Demo Space Film/ }),
    )
    await events.click(
      within(dialog).getByRole('button', { name: 'Back to search' }),
    )
    expect(
      within(dialog).getByLabelText('Search movies and series'),
    ).toHaveValue('demo')
  })

  it('explains when the search is unavailable', async () => {
    const { events, dialog } = await openAdd([], true)
    await events.type(
      within(dialog).getByLabelText('Search movies and series'),
      'demo',
    )
    expect(await within(dialog).findByRole('alert')).toHaveTextContent(
      'Search is unavailable right now.',
    )
  })

  it('shows why the title could not be added', async () => {
    const { events, dialog } = await openAdd([])
    await events.type(
      within(dialog).getByLabelText('Search movies and series'),
      'Sequel',
    )
    await events.click(
      await within(dialog).findByRole('button', { name: /Demo Sequel/ }),
    )
    // Someone else added it meanwhile.
    const routes = fakeWatchlists([watchlist], { titles: [existing] })
    fakeApi(demoUser(), routes)
    await events.click(within(dialog).getByRole('button', { name: 'Add' }))
    expect(await within(dialog).findByRole('alert')).toHaveTextContent(
      'already',
    )
  })
})
