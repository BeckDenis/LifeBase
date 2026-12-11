import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, onTestFinished, vi } from 'vitest'
import type { MemberResponse, WatchlistResponse } from '@/api/generated'
import { demoUser, fakeApi } from '@/test/fakeApi'
import {
  demoMember,
  demoWatchlist,
  fakeWatchlists,
} from '@/test/fakeWatchlists'
import { renderRoute } from '@/test/render'

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

const friend = demoMember({
  user_id: '00000000-0000-4000-8000-000000000002',
  display_name: 'Demo Friend',
  username: 'demo_friend',
  role: 'member',
  avatar_url: '/api/v1/avatars/friend',
})

async function openPeople(
  watchlist: WatchlistResponse,
  members: MemberResponse[],
) {
  const calls = fakeApi(demoUser(), fakeWatchlists([watchlist], { members }))
  const events = userEvent.setup()
  renderRoute(`/watchlist/${watchlist.id}`)
  await events.click(
    await screen.findByRole('button', {
      name: `${members.length} ${members.length === 1 ? 'person' : 'people'}`,
    }),
  )
  const dialog = await screen.findByRole('dialog', { name: 'People' })
  return { calls, events, dialog }
}

describe('the people of a watchlist', () => {
  it('lists members with nickname and role, never the email', async () => {
    const watchlist = demoWatchlist('Movie night', { member_count: 2 })
    const { dialog } = await openPeople(watchlist, [demoMember(), friend])
    const rows = await within(dialog).findAllByRole('listitem')
    expect(rows[0]).toHaveTextContent('Demo User (you)')
    expect(rows[0]).toHaveTextContent('@demo_user')
    expect(rows[0]).toHaveTextContent('Owner')
    expect(rows[1]).toHaveTextContent('Demo Friend')
    expect(rows[1]).toHaveTextContent('@demo_friend')
    expect(rows[1]).not.toHaveTextContent('Owner')
    expect(dialog).not.toHaveTextContent('@example')
  })

  it('a member sees the people but cannot manage or invite', async () => {
    const watchlist = demoWatchlist('Movie night', {
      my_role: 'member',
      member_count: 2,
    })
    const { dialog } = await openPeople(watchlist, [
      { ...friend, role: 'owner' },
      demoMember({ role: 'member' }),
    ])
    expect(await within(dialog).findAllByRole('listitem')).toHaveLength(2)
    expect(
      within(dialog).queryByRole('button', { name: /Actions for/ }),
    ).not.toBeInTheDocument()
    expect(within(dialog).queryByText('Invite someone')).not.toBeInTheDocument()
  })

  it('the owner removes a member after confirming', async () => {
    const watchlist = demoWatchlist('Movie night', { member_count: 2 })
    const { events, dialog, calls } = await openPeople(watchlist, [
      demoMember(),
      friend,
    ])
    await events.click(
      await within(dialog).findByRole('button', {
        name: 'Actions for Demo Friend',
      }),
    )
    await events.click(
      screen.getByRole('menuitem', { name: 'Remove from watchlist' }),
    )
    const confirm = await screen.findByRole('alertdialog')
    expect(confirm).toHaveTextContent('Remove Demo Friend?')
    await events.click(within(confirm).getByRole('button', { name: 'Remove' }))

    await waitFor(() =>
      expect(within(dialog).getAllByRole('listitem')).toHaveLength(1),
    )
    expect(calls).toContainEqual({
      method: 'DELETE',
      path: `/api/v1/watchlists/${watchlist.id}/members/${friend.user_id}`,
      body: null,
    })
    // Behind the open dialog, the header counts one person now.
    expect(
      await screen.findByRole('button', { name: '1 person', hidden: true }),
    ).toBeInTheDocument()
  })

  it('the owner hands over ownership', async () => {
    const watchlist = demoWatchlist('Movie night', { member_count: 2 })
    const { events, dialog, calls } = await openPeople(watchlist, [
      demoMember(),
      friend,
    ])
    await events.click(
      await within(dialog).findByRole('button', {
        name: 'Actions for Demo Friend',
      }),
    )
    await events.click(screen.getByRole('menuitem', { name: 'Make owner' }))
    const confirm = await screen.findByRole('alertdialog')
    expect(confirm).toHaveTextContent('You stay in it as a member')
    await events.click(
      within(confirm).getByRole('button', { name: 'Make owner' }),
    )

    // Now a member: the management controls are gone.
    await waitFor(() =>
      expect(
        within(dialog).queryByText('Invite someone'),
      ).not.toBeInTheDocument(),
    )
    expect(calls).toContainEqual({
      method: 'PUT',
      path: `/api/v1/watchlists/${watchlist.id}/owner`,
      body: { user_id: friend.user_id },
    })
  })
})

describe('invites', () => {
  it('the owner creates a link with a QR code, copies it and revokes it', async () => {
    const writeText = vi.fn<(text: string) => Promise<void>>(async () => {})
    const watchlist = demoWatchlist('Movie night')
    const { events, dialog } = await openPeople(watchlist, [demoMember()])
    // user-event installs its own clipboard; replace it after setup.
    Object.defineProperty(navigator, 'clipboard', {
      value: { writeText },
      configurable: true,
    })
    await events.click(
      within(dialog).getByRole('button', { name: 'Create an invite link' }),
    )

    const link = await within(dialog).findByLabelText('Invite link')
    expect(link).toHaveValue('http://localhost:3000/invite/token1')
    expect(dialog).toHaveTextContent('Works once, until January 8, 2026.')
    expect(
      within(dialog).getByRole('img', { name: 'QR code of the invite link' }),
    ).toBeInTheDocument()
    expect(within(dialog).getByText('1 open invite')).toBeInTheDocument()

    await events.click(within(dialog).getByRole('button', { name: 'Copy' }))
    expect(writeText).toHaveBeenCalledWith(
      'http://localhost:3000/invite/token1',
    )
    expect(
      within(dialog).getByRole('button', { name: 'Copied' }),
    ).toBeInTheDocument()

    await events.click(within(dialog).getByRole('button', { name: 'Revoke' }))
    await waitFor(() =>
      expect(
        within(dialog).queryByText('1 open invite'),
      ).not.toBeInTheDocument(),
    )
    // The revoked link is no longer offered.
    expect(
      within(dialog).queryByLabelText('Invite link'),
    ).not.toBeInTheDocument()
  })

  it('shares the link and saves the QR code as a picture', async () => {
    const share = vi.fn<typeof navigator.share>(async () => {})
    Object.defineProperty(navigator, 'share', {
      value: share,
      configurable: true,
    })
    onTestFinished(() => {
      Reflect.deleteProperty(navigator, 'share')
    })
    const fill = vi.fn()
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(
      // oxlint-disable-next-line typescript/no-unsafe-type-assertion -- test double: only the drawing calls the page uses
      { fillRect: fill, fillStyle: '' } as unknown as CanvasRenderingContext2D,
    )
    vi.spyOn(HTMLCanvasElement.prototype, 'toBlob').mockImplementation((done) =>
      done(new Blob(['png'], { type: 'image/png' })),
    )
    const download = vi
      .spyOn(HTMLAnchorElement.prototype, 'click')
      .mockImplementation(() => {})
    URL.createObjectURL = vi.fn(() => 'blob:picture')
    const revoke = vi.fn<(address: string) => void>()
    URL.revokeObjectURL = revoke

    const watchlist = demoWatchlist('Movie night')
    const { events, dialog } = await openPeople(watchlist, [demoMember()])
    await events.click(
      within(dialog).getByRole('button', { name: 'Create an invite link' }),
    )
    await events.click(
      await within(dialog).findByRole('button', { name: 'Share' }),
    )
    expect(share).toHaveBeenCalledWith({
      title: 'You are invited to a watchlist',
      url: 'http://localhost:3000/invite/token1',
    })

    await events.click(
      within(dialog).getByRole('button', { name: 'Save QR code' }),
    )
    await waitFor(() => expect(download).toHaveBeenCalled())
    expect(fill).toHaveBeenCalled()
    expect(revoke).toHaveBeenCalledWith('blob:picture')
  })
})
