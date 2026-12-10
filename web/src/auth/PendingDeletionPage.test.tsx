import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { demoUser, fakeApi } from '@/test/fakeApi'
import { renderRoute } from '@/test/render'

afterEach(() => {
  vi.unstubAllGlobals()
})

const pending = () =>
  demoUser({ deletion_scheduled_at: '2026-02-01T12:00:00Z' })

describe('PendingDeletionPage', () => {
  it('shows the date and cancels the deletion', async () => {
    const calls = fakeApi(pending())
    const user = userEvent.setup()
    renderRoute('/')

    expect(await screen.findByText(/February 1, 2026/)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Cancel deletion' }))

    expect(
      await screen.findByRole('heading', { name: 'Today' }),
    ).toBeInTheDocument()
    expect(calls).toContainEqual(
      expect.objectContaining({
        method: 'DELETE',
        path: '/api/v1/auth/me/deletion',
      }),
    )
  })

  it('signs out to the welcome screen', async () => {
    fakeApi(pending())
    const user = userEvent.setup()
    renderRoute('/')
    await user.click(await screen.findByRole('button', { name: 'Sign out' }))
    expect(
      await screen.findByRole('link', { name: 'Sign in with Google' }),
    ).toBeInTheDocument()
  })

  it('reports a failed cancellation', async () => {
    fakeApi(pending())
    const original = globalThis.fetch
    vi.stubGlobal(
      'fetch',
      vi.fn<typeof fetch>((input, init) =>
        init?.method === 'DELETE'
          ? Promise.reject(new TypeError('offline'))
          : original(input, init),
      ),
    )
    const user = userEvent.setup()
    renderRoute('/')
    await user.click(
      await screen.findByRole('button', { name: 'Cancel deletion' }),
    )
    expect(await screen.findByRole('alert')).toBeInTheDocument()
  })
})
