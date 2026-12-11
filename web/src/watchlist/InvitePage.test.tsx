import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { InvitePreview } from '@/api/generated'
import { demoUser, fakeApi } from '@/test/fakeApi'
import { fakeWatchlists } from '@/test/fakeWatchlists'
import { renderRoute } from '@/test/render'

afterEach(() => {
  vi.unstubAllGlobals()
})

function preview(changes: Partial<InvitePreview> = {}): InvitePreview {
  return {
    watchlist_id: '00000000-0000-4000-9000-0000000000aa',
    watchlist_name: 'Movie night',
    member_count: 2,
    inviter: {
      display_name: 'Demo Friend',
      username: 'demo_friend',
      default_avatar: null,
      avatar_url: null,
    },
    expires_at: '2026-01-08T00:00:00Z',
    already_member: false,
    ...changes,
  }
}

describe('the invite page', () => {
  it('asks a visitor to sign in and keeps the invite through sign-in', async () => {
    fakeApi(null)
    renderRoute('/invite/abc123')
    expect(
      await screen.findByRole('heading', {
        name: 'You are invited to a watchlist',
      }),
    ).toBeInTheDocument()
    expect(
      screen.getByRole('link', { name: 'Sign in with Google' }),
    ).toHaveAttribute('href', '/api/v1/auth/google/start?invite=abc123')
    expect(
      screen.getByRole('link', { name: 'privacy policy' }),
    ).toBeInTheDocument()
  })

  it('shows who invites where, and joining opens the watchlist', async () => {
    const calls = fakeApi(
      demoUser(),
      fakeWatchlists([], { previews: { abc123: preview() } }),
    )
    const events = userEvent.setup()
    renderRoute('/invite/abc123')

    expect(
      await screen.findByRole('heading', { name: 'Movie night' }),
    ).toBeInTheDocument()
    expect(screen.getByText(/invites you to a watchlist/)).toHaveTextContent(
      'Demo Friend (@demo_friend) invites you to a watchlist',
    )
    expect(screen.getByText('2 people')).toBeInTheDocument()

    await events.click(
      screen.getByRole('button', { name: 'Join the watchlist' }),
    )
    // The watchlist's own page, with the new member counted.
    expect(
      await screen.findByRole('button', { name: '3 people' }),
    ).toBeInTheDocument()
    expect(calls).toContainEqual({
      method: 'POST',
      path: '/api/v1/invites/abc123/accept',
      body: null,
    })
    // The profile is read again: joining enabled the watchlist section.
    expect(
      calls.filter((call) => call.path === '/api/v1/auth/me').length,
    ).toBeGreaterThan(1)
  })

  it('says when the user is already in the watchlist', async () => {
    fakeApi(
      demoUser(),
      fakeWatchlists([], {
        previews: { abc123: preview({ already_member: true, inviter: null }) },
      }),
    )
    renderRoute('/invite/abc123')
    expect(await screen.findByRole('status')).toHaveTextContent(
      'You are already in this watchlist.',
    )
    expect(
      screen.getByText('You are invited to a watchlist'),
    ).toBeInTheDocument()
    expect(
      screen.getByRole('button', { name: 'Open the watchlist' }),
    ).toBeInTheDocument()
    expect(
      screen.queryByRole('button', { name: 'Join the watchlist' }),
    ).not.toBeInTheDocument()
  })

  it('explains a link that does not work', async () => {
    fakeApi(demoUser(), fakeWatchlists([]))
    renderRoute('/invite/expired')
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'already used, revoked or has expired',
    )
    expect(
      screen.getByRole('link', { name: 'Go to the home page' }),
    ).toHaveAttribute('href', '/')
  })

  it('lets the person decline for now', async () => {
    fakeApi(demoUser(), fakeWatchlists([], { previews: { abc123: preview() } }))
    renderRoute('/invite/abc123')
    const notNow = await screen.findByRole('link', { name: 'Not now' })
    expect(notNow).toHaveAttribute('href', '/')
    expect(within(document.body).queryByRole('alert')).not.toBeInTheDocument()
  })
})
