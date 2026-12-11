import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import i18n, { resources } from '@/i18n'
import { demoUser, fakeApi } from '@/test/fakeApi'
import { renderRoute } from '@/test/render'

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('WelcomePage', () => {
  it('offers Google sign-in and links the privacy policy', async () => {
    fakeApi(null)
    const user = userEvent.setup()
    renderRoute('/welcome')

    expect(
      await screen.findByRole('link', { name: 'Sign in with Google' }),
    ).toHaveAttribute('href', '/api/v1/auth/google/start')
    await user.click(screen.getByRole('link', { name: 'privacy policy' }))
    expect(
      screen.getByRole('heading', { name: 'Privacy policy' }),
    ).toBeInTheDocument()
  })

  it('describes the portal, as its public homepage', async () => {
    fakeApi(null)
    const user = userEvent.setup()
    renderRoute('/welcome')

    expect(
      await screen.findByText(
        'A private portal for friends and family, open by invitation.',
      ),
    ).toBeInTheDocument()
    expect(screen.getByText(/Shared watchlists/)).toBeInTheDocument()
    await user.click(screen.getByRole('link', { name: 'Privacy policy' }))
    expect(
      screen.getByRole('heading', { name: 'Privacy policy' }),
    ).toBeInTheDocument()
  })

  it('explains why sign-in failed', async () => {
    fakeApi(null)
    renderRoute('/welcome?sign_in_error=registration_closed')
    expect(await screen.findByRole('alert')).toHaveTextContent(
      i18n.t('errors.registration_closed'),
    )
  })

  it('shows a general message for an unknown code', async () => {
    fakeApi(null)
    renderRoute('/welcome?sign_in_error=something_new')
    expect(await screen.findByRole('alert')).toHaveTextContent(
      i18n.t('errors.sign_in_failed'),
    )
  })

  it('switches the language before sign-in', async () => {
    fakeApi(null)
    const user = userEvent.setup()
    renderRoute('/welcome')
    await user.click(
      await screen.findByRole('button', {
        name: resources.ru.translation.language.native,
      }),
    )
    expect(i18n.language).toBe('ru')
    expect(
      screen.getByRole('link', {
        name: resources.ru.translation.auth.signInWithGoogle,
      }),
    ).toBeInTheDocument()
  })

  it('sends a signed-in user to the portal', async () => {
    fakeApi(demoUser())
    renderRoute('/welcome')
    expect(
      await screen.findByRole('heading', { name: 'Today' }),
    ).toBeInTheDocument()
  })
})
