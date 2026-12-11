import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { TitleResponse } from '@/api/generated'
import { demoUser, fakeApi, type ApiCall } from '@/test/fakeApi'
import { DEMO_GENRES, demoLabel, demoTitle } from '@/test/fakeTitles'
import { demoWatchlist, fakeWatchlists } from '@/test/fakeWatchlists'
import { renderRoute } from '@/test/render'
import { changesOf, draftOf, isEpisodic, localToday } from './draft'

afterEach(() => {
  vi.unstubAllGlobals()
  vi.useRealTimers()
})

const [drama, comedy] = DEMO_GENRES
const watchlist = demoWatchlist('Movie night', {
  title_counts: { total: 1, want: 1, now: 0, pause: 0, done: 0 },
})
const label = demoLabel(watchlist.id, 'cinema')

async function openEntry(entry: TitleResponse, ratings = {}) {
  const calls = fakeApi(
    demoUser(),
    fakeWatchlists([watchlist], {
      titles: [entry],
      labels: [label],
      ratings,
    }),
  )
  const events = userEvent.setup()
  renderRoute(`/watchlist/${watchlist.id}`)
  await events.click(await screen.findByRole('article'))
  const sheet = await screen.findByRole('dialog')
  return { calls, events, sheet }
}

function sent(calls: ApiCall[], method: string, suffix = ''): unknown[] {
  return calls
    .filter(
      (call) =>
        call.method === method &&
        /^\/api\/v1\/titles\/[^/?]+/.test(call.path) &&
        call.path.endsWith(suffix),
    )
    .map((call) => call.body)
}

describe('the entry sheet', () => {
  it('shows the poster from TMDB and the entry details', async () => {
    const { sheet } = await openEntry(
      demoTitle(watchlist.id, 'Demo Film', {
        original_title: 'Demo Original',
        year: 1999,
        tmdb_id: 603,
        tmdb_type: 'movie',
        poster_path: '/demo.jpg',
      }),
    )
    const poster = within(sheet).getByRole('img', {
      name: 'Poster: Demo Film',
    })
    expect(poster).toHaveAttribute(
      'src',
      'https://image.tmdb.org/t/p/w342/demo.jpg',
    )
    expect(poster).toHaveAttribute('referrerpolicy', 'no-referrer')
    expect(sheet).toHaveTextContent('Demo Original')
    expect(sheet).toHaveTextContent('Movie · 1999')
    // A TMDB entry's year comes from TMDB.
    expect(within(sheet).getByLabelText('Year')).toBeDisabled()
  })

  it('saves status, date, rating, labels, note and genres together', async () => {
    vi.useFakeTimers({
      shouldAdvanceTime: true,
      now: new Date(2026, 4, 9, 23, 30),
    })
    const entry = demoTitle(watchlist.id, 'Demo Film', { genres: [drama] })
    const { events, sheet, calls } = await openEntry(entry)

    await events.click(within(sheet).getByRole('button', { name: 'Watched' }))
    // The watch date defaults to today in the user's time zone.
    expect(within(sheet).getByLabelText('Watched on')).toHaveValue('2026-05-09')
    await events.click(within(sheet).getByRole('button', { name: 'Rating 8' }))
    await events.click(within(sheet).getByRole('button', { name: '# cinema' }))
    await events.type(within(sheet).getByLabelText('Note'), 'With popcorn')
    await events.click(within(sheet).getByText('Name, type and genres'))
    await events.click(within(sheet).getByRole('button', { name: 'Drama' }))
    await events.click(within(sheet).getByRole('button', { name: 'Comedy' }))
    await events.click(within(sheet).getByRole('button', { name: 'Save' }))

    await waitFor(() =>
      expect(screen.queryByRole('dialog')).not.toBeInTheDocument(),
    )
    expect(sent(calls, 'PATCH')).toEqual([
      {
        status: 'done',
        watched_on: '2026-05-09',
        note: 'With popcorn',
        genre_ids: [comedy.id],
        label_ids: [label.id],
      },
    ])
    expect(sent(calls, 'PUT', '/rating')).toEqual([{ rating: 8 }])
    const card = await screen.findByRole('article')
    await waitFor(() => expect(card).toHaveTextContent('Watched'))
  })

  it('clears my rating and sends nothing else when nothing else changed', async () => {
    const { events, sheet, calls } = await openEntry(
      demoTitle(watchlist.id, 'Demo Film', { my_rating: 7 }),
    )
    expect(
      within(sheet).getByRole('button', { name: 'Rating 7' }),
    ).toHaveAttribute('aria-pressed', 'true')
    await events.click(within(sheet).getByRole('button', { name: 'Clear' }))
    await events.click(within(sheet).getByRole('button', { name: 'Save' }))
    await waitFor(() =>
      expect(screen.queryByRole('dialog')).not.toBeInTheDocument(),
    )
    expect(sent(calls, 'DELETE', '/rating')).toHaveLength(1)
    expect(sent(calls, 'PATCH')).toEqual([])
  })

  it('edits season and episode of a series', async () => {
    const { events, sheet, calls } = await openEntry(
      demoTitle(watchlist.id, 'Demo Series', {
        kind: 'series',
        status: 'now',
        season: 1,
        episode: 3,
      }),
    )
    const episode = within(sheet).getByLabelText('Episode')
    await events.clear(episode)
    await events.type(episode, '4')
    await events.click(within(sheet).getByRole('button', { name: 'Save' }))
    await waitFor(() => expect(sent(calls, 'PATCH')).toEqual([{ episode: 4 }]))
  })

  it("lists everyone's ratings", async () => {
    const entry = demoTitle(watchlist.id, 'Demo Film', {
      rating_count: 1,
      average_rating: 9,
    })
    const { sheet } = await openEntry(entry, {
      [entry.id]: [
        {
          user_id: '00000000-0000-4000-8000-000000000002',
          display_name: 'Demo Friend',
          username: 'demo_friend',
          default_avatar: null,
          avatar_url: null,
          rating: 9,
          updated_at: '2026-01-01T00:00:00Z',
        },
      ],
    })
    const everyone = await within(sheet).findByRole('group', {
      name: "Everyone's ratings",
    })
    expect(everyone).toHaveTextContent('Demo Friend')
    expect(everyone).toHaveTextContent('9')
  })

  it('deletes the entry after confirming', async () => {
    const { events, sheet, calls } = await openEntry(
      demoTitle(watchlist.id, 'Demo Film'),
    )
    await events.click(within(sheet).getByRole('button', { name: 'Delete' }))
    const confirm = await screen.findByRole('alertdialog')
    expect(confirm).toHaveTextContent('Delete “Demo Film”?')
    await events.click(within(confirm).getByRole('button', { name: 'Delete' }))
    await waitFor(() =>
      expect(screen.queryByRole('article')).not.toBeInTheDocument(),
    )
    expect(sent(calls, 'DELETE')).toHaveLength(1)
  })

  it('opens from the keyboard and shows a save error', async () => {
    const entry = demoTitle(watchlist.id, 'Demo Film')
    fakeApi(demoUser(), fakeWatchlists([watchlist], { titles: [entry] }))
    const events = userEvent.setup()
    renderRoute(`/watchlist/${watchlist.id}`)
    ;(await screen.findByRole('article')).focus()
    await events.keyboard('{Enter}')
    const sheet = await screen.findByRole('dialog')
    // Make the save fail as an unreachable server would.
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => {
        throw new TypeError('offline')
      }),
    )
    await events.click(within(sheet).getByRole('button', { name: 'Rating 5' }))
    await events.click(within(sheet).getByRole('button', { name: 'Save' }))
    expect(await within(sheet).findByRole('alert')).toBeInTheDocument()
  })
})

describe('the entry draft', () => {
  it('sends only what changed and never a TMDB year', () => {
    const entry = demoTitle(watchlist.id, 'Demo', {
      tmdb_id: 1,
      year: 2000,
      note: 'old',
    })
    const draft = { ...draftOf(entry), year: '1990', note: '  ', title: ' ' }
    expect(changesOf(entry, draft)).toEqual({ note: null })
    expect(changesOf(entry, draftOf(entry))).toEqual({})
  })

  it('offers seasons for series and anime shows, not anime films', () => {
    expect(isEpisodic('series', null)).toBe(true)
    expect(isEpisodic('anime', 'tv')).toBe(true)
    expect(isEpisodic('anime', null)).toBe(true)
    expect(isEpisodic('anime', 'movie')).toBe(false)
    expect(isEpisodic('movie', null)).toBe(false)
  })

  it('writes the local date with zero padding', () => {
    expect(localToday(new Date(2026, 0, 5, 12))).toBe('2026-01-05')
  })
})
