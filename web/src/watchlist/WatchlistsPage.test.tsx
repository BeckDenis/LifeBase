import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { WatchlistResponse } from '@/api/generated'
import { demoUser, fakeApi } from '@/test/fakeApi'
import {
  demoWatchlist,
  fakeWatchlists,
  OVER_LIMIT_NAME,
} from '@/test/fakeWatchlists'
import { renderRoute } from '@/test/render'

afterEach(() => {
  vi.unstubAllGlobals()
})

function open(path: string, watchlists: WatchlistResponse[]) {
  const calls = fakeApi(demoUser(), fakeWatchlists(watchlists))
  const events = userEvent.setup()
  renderRoute(path)
  return { calls, events }
}

async function chooseAction(
  events: ReturnType<typeof userEvent.setup>,
  name: string,
) {
  await events.click(
    await screen.findByRole('button', { name: 'Watchlist actions' }),
  )
  await events.click(await screen.findByRole('menuitem', { name }))
}

describe('the watchlist section', () => {
  it('without watchlists offers to create one and opens it', async () => {
    const { events } = open('/watchlist', [])
    expect(await screen.findByText('No watchlists yet')).toBeInTheDocument()
    expect(screen.getByText(/ask them for an invite link/)).toBeInTheDocument()

    await events.click(screen.getByRole('button', { name: 'New watchlist' }))
    const dialog = await screen.findByRole('dialog')
    const create = within(dialog).getByRole('button', { name: 'Create' })
    expect(create).toBeDisabled()
    await events.type(within(dialog).getByLabelText('Name'), '  Movie night ')
    await events.click(create)

    expect(
      await screen.findByRole('heading', { name: 'Movie night' }),
    ).toBeInTheDocument()
    expect(screen.getByText(/Total: 0 · watched: 0/)).toBeInTheDocument()
  })

  it('shows an error the API returns when creating', async () => {
    const { events } = open('/watchlist', [])
    await events.click(
      await screen.findByRole('button', { name: 'New watchlist' }),
    )
    const dialog = await screen.findByRole('dialog')
    await events.type(within(dialog).getByLabelText('Name'), OVER_LIMIT_NAME)
    await events.click(within(dialog).getByRole('button', { name: 'Create' }))
    expect(await within(dialog).findByRole('alert')).toHaveTextContent(
      'maximum number of lists',
    )
  })

  it('opens the only watchlist at once', async () => {
    open('/watchlist', [
      demoWatchlist('Movie night', {
        member_count: 2,
        title_counts: { total: 3, want: 2, now: 0, pause: 0, done: 1 },
      }),
    ])
    expect(
      await screen.findByRole('heading', { name: 'Movie night' }),
    ).toBeInTheDocument()
    expect(
      screen.getByText('Total: 3 · watched: 1 · 2 people'),
    ).toBeInTheDocument()
    expect(screen.queryByText('All watchlists')).not.toBeInTheDocument()
  })

  it('with several watchlists lets the user pick one', async () => {
    const { events } = open('/watchlist', [
      demoWatchlist('Movie night', {
        title_counts: { total: 1, want: 1, now: 0, pause: 0, done: 0 },
      }),
      demoWatchlist('Anime club', { my_role: 'member', member_count: 3 }),
    ])
    const cards = await screen.findAllByRole('listitem')
    expect(cards).toHaveLength(2)
    expect(cards[0]).toHaveTextContent('Movie night')
    expect(cards[0]).toHaveTextContent('Owner')
    expect(cards[0]).toHaveTextContent('1 entry · 1 person')
    expect(cards[1]).not.toHaveTextContent('Owner')
    expect(cards[1]).toHaveTextContent('0 entries · 3 people')

    await events.click(screen.getByRole('link', { name: /Anime club/ }))
    expect(
      await screen.findByRole('heading', { name: 'Anime club' }),
    ).toBeInTheDocument()
    expect(
      await screen.findByRole('link', { name: 'All watchlists' }),
    ).toBeInTheDocument()
  })

  it('tells when a watchlist cannot be opened', async () => {
    open('/watchlist/00000000-0000-4000-8000-00000000dead', [])
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'does not exist or you are not in it',
    )
    expect(
      screen.getByRole('link', { name: 'All watchlists' }),
    ).toBeInTheDocument()
  })
})

describe('watchlist actions', () => {
  it('the owner renames the watchlist', async () => {
    const watchlist = demoWatchlist('Movie night')
    const { events, calls } = open(`/watchlist/${watchlist.id}`, [watchlist])
    await chooseAction(events, 'Rename')
    const dialog = await screen.findByRole('dialog')
    const field = within(dialog).getByLabelText('Name')
    expect(field).toHaveValue('Movie night')
    await events.clear(field)
    await events.type(field, 'Film club')
    await events.click(within(dialog).getByRole('button', { name: 'Save' }))

    expect(
      await screen.findByRole('heading', { name: 'Film club' }),
    ).toBeInTheDocument()
    expect(calls).toContainEqual({
      method: 'PATCH',
      path: `/api/v1/watchlists/${watchlist.id}`,
      body: { name: 'Film club' },
    })
  })

  it('the owner deletes the watchlist after confirming', async () => {
    const doomed = demoWatchlist('Movie night')
    const kept = demoWatchlist('Anime club')
    const { events } = open(`/watchlist/${doomed.id}`, [doomed, kept])
    await chooseAction(events, 'Delete watchlist')
    const dialog = await screen.findByRole('alertdialog')
    expect(dialog).toHaveTextContent('Delete “Movie night”?')
    expect(dialog).toHaveTextContent('cannot be undone')
    await events.click(within(dialog).getByRole('button', { name: 'Delete' }))

    // The section opens the only watchlist left.
    expect(
      await screen.findByRole('heading', { name: 'Anime club' }),
    ).toBeInTheDocument()
  })

  it('a member leaves and cannot rename or delete', async () => {
    const watchlist = demoWatchlist('Movie night', {
      my_role: 'member',
      member_count: 2,
    })
    const { events, calls } = open(`/watchlist/${watchlist.id}`, [watchlist])
    await events.click(
      await screen.findByRole('button', { name: 'Watchlist actions' }),
    )
    expect(
      screen.queryByRole('menuitem', { name: 'Rename' }),
    ).not.toBeInTheDocument()
    expect(
      screen.queryByRole('menuitem', { name: 'Delete watchlist' }),
    ).not.toBeInTheDocument()
    await events.click(
      screen.getByRole('menuitem', { name: 'Leave watchlist' }),
    )
    const dialog = await screen.findByRole('alertdialog')
    expect(dialog).toHaveTextContent('your ratings in it are removed')
    await events.click(within(dialog).getByRole('button', { name: 'Leave' }))

    expect(await screen.findByText('No watchlists yet')).toBeInTheDocument()
    expect(calls).toContainEqual({
      method: 'DELETE',
      path: `/api/v1/watchlists/${watchlist.id}/members/${demoUser().id}`,
      body: null,
    })
  })

  it('warns an owner what leaving does', async () => {
    const shared = demoWatchlist('Shared', { member_count: 2 })
    const alone = demoWatchlist('Alone')
    const { events } = open(`/watchlist/${shared.id}`, [shared, alone])
    await chooseAction(events, 'Leave watchlist')
    expect(await screen.findByRole('alertdialog')).toHaveTextContent(
      'passes to its longest-standing member',
    )
    await events.click(screen.getByRole('button', { name: 'Cancel' }))
    await waitFor(() =>
      expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument(),
    )

    await events.click(screen.getByRole('link', { name: 'All watchlists' }))
    await events.click(await screen.findByRole('link', { name: /Alone/ }))
    await screen.findByRole('heading', { name: 'Alone' })
    await chooseAction(events, 'Leave watchlist')
    expect(await screen.findByRole('alertdialog')).toHaveTextContent(
      'only member, so leaving deletes the watchlist',
    )
  })

  it('creates another watchlist from the menu', async () => {
    const watchlist = demoWatchlist('Movie night')
    const { events } = open(`/watchlist/${watchlist.id}`, [watchlist])
    await chooseAction(events, 'New watchlist')
    const dialog = await screen.findByRole('dialog')
    expect(within(dialog).getByLabelText('Name')).toHaveValue('')
    await events.type(within(dialog).getByLabelText('Name'), 'Anime club')
    await events.click(within(dialog).getByRole('button', { name: 'Create' }))
    expect(
      await screen.findByRole('heading', { name: 'Anime club' }),
    ).toBeInTheDocument()
    expect(
      await screen.findByRole('link', { name: 'All watchlists' }),
    ).toBeInTheDocument()
  })
})
