import { screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { fakeApi } from '@/test/fakeApi'
import { renderRoute } from '@/test/render'

afterEach(() => {
  vi.unstubAllGlobals()
  vi.unstubAllEnvs()
})

describe('PrivacyPage', () => {
  it('is open to visitors and shows the configured contact', async () => {
    fakeApi(null)
    vi.stubEnv('VITE_PRIVACY_CONTACT_EMAIL', 'privacy@example.test')
    renderRoute('/privacy')

    expect(
      await screen.findByRole('heading', { name: 'Privacy policy' }),
    ).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Cookies' })).toBeInTheDocument()
    expect(
      screen.getByRole('link', { name: 'privacy@example.test' }),
    ).toHaveAttribute('href', 'mailto:privacy@example.test')
  })

  it('names TMDB and credits it with its logo', async () => {
    fakeApi(null)
    renderRoute('/privacy')

    expect(
      await screen.findByRole('heading', { name: 'Movie data' }),
    ).toBeInTheDocument()
    expect(screen.getByText(/TMDB sees your IP address/)).toBeInTheDocument()
    expect(
      screen.getByRole('img', { name: 'TMDB' }).closest('a'),
    ).toHaveAttribute('href', 'https://www.themoviedb.org/')
  })

  it('says when no contact is configured', async () => {
    fakeApi(null)
    vi.stubEnv('VITE_PRIVACY_CONTACT_EMAIL', '')
    renderRoute('/privacy')
    expect(
      await screen.findByText(
        'The contact for privacy questions is not set on this server yet.',
      ),
    ).toBeInTheDocument()
  })
})
