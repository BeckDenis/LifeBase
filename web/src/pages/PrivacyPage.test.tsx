import { screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import i18n from '@/i18n'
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

  it('covers what GDPR asks for, with the date of this version', async () => {
    fakeApi(null)
    renderRoute('/privacy')

    expect(
      await screen.findByText('Last updated: December 12, 2026'),
    ).toBeInTheDocument()
    for (const heading of [
      'Who is responsible',
      'What we store',
      'Why, and on what basis',
      'Who can see what',
      'How long we keep it',
      'Your rights',
      'Children',
      'Changes to this policy',
    ]) {
      expect(screen.getByRole('heading', { name: heading })).toBeInTheDocument()
    }
    expect(
      screen.getByText(/not meant for children under 16/),
    ).toBeInTheDocument()
  })

  it('is in Russian for Russian readers', async () => {
    fakeApi(null)
    await i18n.changeLanguage('ru')
    renderRoute('/privacy')
    expect(
      await screen.findByRole('heading', {
        name: i18n.t('privacy.rights.title'),
      }),
    ).toBeInTheDocument()
    expect(screen.getByText(/2026/)).toHaveTextContent(
      i18n.t('privacy.updated', { date: '' }).trim(),
    )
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
